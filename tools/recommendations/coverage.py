"""Component-only test agents: isolated units, Cypress systems and coverage reports."""
from __future__ import annotations

import argparse
import ast
from datetime import datetime
import hashlib
import json
import os
from pathlib import Path
import secrets
import shutil
import subprocess
import sys
import time
import urllib.request
from uuid import uuid4

HERE = Path(__file__).resolve().parent
ROOT = HERE.parents[1]
# When launched as a script, keep the repository importable without shadowing coverage.py.
if __name__ == "__main__":
    sys.path[:] = [str(ROOT)] + [
        path for path in sys.path if path and Path(path).resolve() not in (HERE, ROOT)
    ]

SOURCE = ROOT / "app/modules/recommendations"
DEFAULT_OUTPUT = ROOT / ".tmp/recommendation-coverage"
UNIT_NAMES = [
    "test_f18_exact_thresholds_and_coverage_are_not_silently_lowered",
    "test_incomplete_transaction_is_reported_but_does_not_override_the_80_percent_gate",
    "test_completeness_denominator_does_not_count_contradictory_no_expense_as_zero",
    "test_pending_periods_are_missing_only_after_the_period_ends",
    "test_invalid_transaction_values_stay_incomplete",
    "test_category_signals_use_exact_money_and_protect_p0",
    "test_category_proposals_protect_p0_p1_minimum_and_savings",
    "test_kan102_unit",
]


def measured(directory):
    import coverage

    directory.mkdir(parents=True, exist_ok=True)
    return coverage.Coverage(branch=True, source=[str(SOURCE)], config_file=False,
        omit=["*/__init__.py"], data_file=str(directory / "data.coverage"))


def reports(cov, directory, *, context=None):
    contexts = [context] if context else None
    cov.json_report(outfile=str(directory / "coverage.json"), contexts=contexts, pretty_print=True)
    cov.xml_report(outfile=str(directory / "coverage.xml"), contexts=contexts)
    cov.html_report(directory=str(directory / "html"), contexts=contexts)
    data = json.loads((directory / "coverage.json").read_text(encoding="utf-8"))
    functions = []
    for filename, detail in data["files"].items():
        source_path = ROOT / filename
        executed = set(detail["executed_lines"])
        tree = ast.parse(source_path.read_text(encoding="utf-8"))
        for node in ast.walk(tree):
            if not isinstance(node, (ast.FunctionDef, ast.AsyncFunctionDef)):
                continue
            body = [x for x in node.body if not (
                isinstance(x, ast.Expr) and isinstance(x.value, ast.Constant) and isinstance(x.value.value, str))]
            # A definition/import alone is not a function invocation.
            entry = body[0].lineno if body else None
            functions.append(dict(file=filename.replace("\\", "/"), function=node.name,
                line=node.lineno, entry_line=entry, executed=entry in executed))
    summary = {
        "scope": "app/modules/recommendations/*.py; no other components",
        "coverage": data["totals"],
        "functions": {"total": len(functions), "executed": sum(f["executed"] for f in functions),
            "definition": "First executable body line hit; AST-derived, not native coverage.py function coverage.",
            "details": functions},
        "javascript": {"status": "N/A", "reason": "Recommendations owns no JavaScript source; shared scripts are outside this component."},
        "context": context or "unit/regression process",
    }
    (directory / "summary.json").write_text(json.dumps(summary, indent=2), encoding="utf-8")
    print(json.dumps({k: v for k, v in summary.items() if k in ["coverage", "context"]}))
    return summary


def pytest_agent(output, kind):
    import pytest
    directory = output / kind
    cov = measured(directory)
    args = ["tests/test_recommendations.py", "-p", "no:cacheprovider",
        "--basetemp=" + str(directory / ("pytest-" + uuid4().hex)),
        "--junitxml=" + str(directory / "results.xml"), "-q", "--tb=short"]
    if kind == "unit":
        args += ["-k", " or ".join(UNIT_NAMES)]
    cov.start()
    try:
        result = pytest.main(args)
    finally:
        cov.stop()
        cov.save()
        reports(cov, directory)
    return int(result)


def serve(output):
    directory = output / "system"
    cov = measured(directory)
    cov.start()
    cov.switch_context("startup")
    from tools.recommendations.server_fixture import create_server
    server = create_server(directory, cov, os.environ["REC_TEST_TOKEN"])
    try:
        cov.switch_context("system")
        server.serve_forever()
    finally:
        server.server_close()
        cov.stop()
        cov.save()
        # Fixture setup and imports are explicitly excluded from system coverage.
        reports(cov, directory, context="system")


def http(url, token, method="GET", payload=None):
    data = json.dumps(payload).encode() if payload is not None else None
    request = urllib.request.Request(url, data=data, method=method,
        headers={"X-Rec-Test-Token": token, "Content-Type": "application/json"})
    with urllib.request.urlopen(request, timeout=15) as response:
        return json.load(response)


def system_agent(output):
    directory = output / "system"
    directory.mkdir(parents=True, exist_ok=True)
    token = secrets.token_hex(24)
    env = os.environ.copy()
    env["REC_TEST_TOKEN"] = token
    env.pop("ELECTRON_RUN_AS_NODE", None)
    info_path = directory / "server.json"
    if info_path.exists():
        info_path.unlink()
    with (directory / "server.log").open("w", encoding="utf-8") as log:
        server = subprocess.Popen([sys.executable, str(__file__), "serve", "--output", str(output)],
            cwd=ROOT, env=env, stdout=log, stderr=subprocess.STDOUT)
        try:
            deadline = time.monotonic() + 60
            while not info_path.exists():
                if server.poll() is not None:
                    raise RuntimeError("Test server exited; inspect system/server.log")
                if time.monotonic() > deadline:
                    raise TimeoutError("Test server did not become ready")
                time.sleep(.1)
            info = json.loads(info_path.read_text(encoding="utf-8"))
            env["REC_BASE_URL"], env["REC_EVIDENCE_DIR"] = info["url"], str(directory)
            npm = shutil.which("npm.cmd") or shutil.which("npm")
            if not npm:
                raise RuntimeError("npm is required for Cypress system execution")
            with (directory / "cypress.log").open("w", encoding="utf-8") as log:
                result = subprocess.run([npm, "test"], cwd=HERE / "cypress", env=env,
                    stdout=log, stderr=subprocess.STDOUT)
            return result.returncode
        finally:
            shutdown_error = None
            if info_path.exists() and server.poll() is None:
                try:
                    info = json.loads(info_path.read_text(encoding="utf-8"))
                    http(info["url"] + "/__test__/stop", token, "POST", {})
                except Exception as error:
                    shutdown_error = error
                    server.terminate()
            try:
                server.wait(timeout=30)
            except subprocess.TimeoutExpired:
                server.terminate()
                server.wait(timeout=10)
                raise RuntimeError("Server could not stop cleanly; coverage is not accepted")
            if shutdown_error or server.returncode:
                raise RuntimeError("Server failed; inspect system/server.log")


def execution_provenance():
    import coverage

    paths = ["app/modules/recommendations", "app/templates/recommendations",
        "tests/test_recommendations.py", "tools/recommendations"]
    patch = subprocess.check_output(["git", "diff", "--binary", "HEAD", "--"] + paths, cwd=ROOT)
    files = [p for p in HERE.rglob("*") if p.is_file() and not any(
        x in p.parts for x in ["node_modules", "__pycache__", "screenshots", "videos"])]
    files += list(SOURCE.glob("*.py")) + list((ROOT / "app/templates/recommendations").glob("*.html"))
    files += [ROOT / "tests/test_recommendations.py"]
    details = {
        "executed_at": datetime.now().astimezone().isoformat(),
        "base_commit": subprocess.check_output(["git", "rev-parse", "HEAD"], cwd=ROOT, text=True).strip(),
        "source": "Base commit plus uncommitted component changes; no commit/push performed.",
        "python": sys.version, "coverage_version": coverage.__version__,
        "tracked_diff_sha256": hashlib.sha256(patch).hexdigest(),
        "source_file_sha256": {str(p.relative_to(ROOT)).replace("\\", "/"): hashlib.sha256(p.read_bytes()).hexdigest() for p in files},
    }
    return details, patch


def rebuild_reports(output):
    generated = [kind for kind in ["unit", "system", "regression"]
        if (output / kind / "data.coverage").exists()]
    if not generated:
        raise RuntimeError("No existing measurement data; execute a test agent first")
    # Coverage and AST reports read source files: never combine old measurements
    # with edited source, even when execution metadata itself is preserved.
    for kind in generated:
        directory = output / kind
        try:
            saved = json.loads((directory / "environment.json").read_text(encoding="utf-8"))
        except (OSError, ValueError) as error:
            raise RuntimeError("Missing or invalid execution source provenance: " + kind) from error
        hashes = saved.get("source_file_sha256")
        if saved.get("source_stable") is not True or not isinstance(hashes, dict) or not hashes:
            raise RuntimeError("Unverified execution source: " + kind)
        for filename, expected in hashes.items():
            source = (ROOT / filename).resolve()
            if (not source.is_relative_to(ROOT) or not source.is_file()
                    or hashlib.sha256(source.read_bytes()).hexdigest() != expected):
                raise RuntimeError("Execution source changed; rerun before rebuilding: " + filename)
    for kind in generated:
        directory = output / kind
        cov = measured(directory)
        cov.load()
        reports(cov, directory, context="system" if kind == "system" else None)
    (output / "report-generation.json").write_text(json.dumps({
        "generated_at": datetime.now().astimezone().isoformat(),
        "layers": generated,
        "execution_provenance": "Retained unchanged in each layer/environment.json; no tests were rerun.",
    }, indent=2), encoding="utf-8")
    return 0


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("agent", choices=["unit", "system", "regression", "report", "serve"])
    parser.add_argument("--output", type=Path, default=DEFAULT_OUTPUT)
    args = parser.parse_args()
    output = args.output.resolve()
    output.mkdir(parents=True, exist_ok=True)
    if args.agent == "serve":
        return serve(output)
    os.chdir(ROOT)
    if args.agent == "report":
        return rebuild_reports(output)
    directory = output / args.agent
    directory.mkdir(parents=True, exist_ok=True)
    before, patch = execution_provenance()
    (directory / "execution-start.json").write_text(json.dumps(before, indent=2), encoding="utf-8")
    (directory / "source-changes.patch").write_bytes(patch)
    try:
        result = pytest_agent(output, args.agent) if args.agent in {"unit", "regression"} else system_agent(output)
    finally:
        after, _ = execution_provenance()
        before["completed_at"] = after["executed_at"]
        before["source_stable"] = (before["base_commit"] == after["base_commit"] and
            before["source_file_sha256"] == after["source_file_sha256"])
        (directory / "environment.json").write_text(json.dumps(before, indent=2), encoding="utf-8")
        if not before["source_stable"]:
            raise RuntimeError("Source changed during execution; rerun this layer before accepting its evidence.")
    return result


if __name__ == "__main__":
    raise SystemExit(main())
