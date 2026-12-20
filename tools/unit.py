"""PA5 isolated unit agent. Run python -m tools.unit from the repository root."""
import argparse
import ast
import csv
from datetime import datetime, timezone
from hashlib import sha256
import json
from pathlib import Path
import platform
import subprocess
import sys
from unittest.mock import patch
from uuid import uuid4

import coverage
import pytest
from sqlalchemy.engine import Engine

from tools.recommendations.coverage import UNIT_NAMES

ROOT = Path(__file__).resolve().parents[1]


def source_snapshot():
    files = [Path("tools/unit.py"), Path("tools/recommendations/coverage.py"),
             Path("tests/conftest.py"), Path("tests/test_budget_rules.py"),
             Path("tests/test_recommendations.py")]
    for root in ("app", "tests/unit"):
        files.extend(sorted(Path(root).rglob("*.py")))
    return {p.as_posix(): sha256(p.read_bytes()).hexdigest() for p in files}


class UnitSelection:
    """Keep KAN-102's isolated subset when collecting the mixed Recommendation file."""

    def pytest_collection_modifyitems(self, config, items):
        excluded = [
            item for item in items
            if item.path.name == "test_recommendations.py"
            and not item.name.startswith(tuple(UNIT_NAMES))
        ]
        config.hook.pytest_deselected(items=excluded)
        items[:] = [item for item in items if item not in excluded]
        for item in items:
            if {"app", "client", "test_app_factory"}.intersection(item.fixturenames):
                raise pytest.UsageError(f"Integration fixture in unit suite: {item.nodeid}")


def entries(files):
    for filename, detail in files.items():
        tree = ast.parse(Path(filename).read_text(encoding="utf-8-sig"))
        methods = {child for cls in ast.walk(tree) if isinstance(cls, ast.ClassDef)
                   for child in cls.body}
        for node in ast.walk(tree):
            if not isinstance(node, (ast.FunctionDef, ast.AsyncFunctionDef)):
                continue
            body = node.body[1:] if ast.get_docstring(node) is not None else node.body
            line = body[0].lineno if body else None
            yield dict(file=filename, name=node.name, line=node.lineno, entry=line,
                       method=node in methods, hit=line in detail["executed_lines"])


def component(filename):
    parts = Path(filename).parts
    if parts[1] == "modules":
        return Path(parts[2]).stem
    if parts[1] == "mail.py":
        return "payment_reminders"
    return "models" if parts[1] == "models" else "shared"


def component_report(files, functions, out):
    with (out / "components.csv").open("w", newline="", encoding="utf-8") as stream:
        writer = csv.writer(stream)
        writer.writerow(["component", "statements_hit", "statements", "branches_hit",
                         "branches", "methods_hit", "methods", "functions_hit", "functions"])
        for name in sorted(set(map(component, files))):
            rows = [v["summary"] for f, v in files.items() if component(f) == name]
            funcs = [f for f in functions if component(f["file"]) == name]
            methods = [f for f in funcs if f["method"]]
            counts = [sum(row[key] for row in rows) for key in
                      ("covered_lines", "num_statements", "covered_branches", "num_branches")]
            writer.writerow([name, *counts, sum(f["hit"] for f in methods), len(methods),
                             sum(f["hit"] for f in funcs), len(funcs)])


def export(cov, out):
    cov.save()
    cov.json_report(outfile=str(out / "coverage.json"), pretty_print=True)
    cov.xml_report(outfile=str(out / "coverage.xml"))
    cov.html_report(directory=str(out / "html"))
    data = json.loads((out / "coverage.json").read_text(encoding="utf-8"))
    totals = data["totals"]
    missing = set(Path("app").rglob("*.py")) - set(map(Path, data["files"]))
    if missing:
        raise RuntimeError(f"Missing application files in coverage report: {missing}")
    functions = list(entries(data["files"]))
    component_report(data["files"], functions, out)
    methods = [f for f in functions if f["method"]]
    counts = {
        "statements": (totals["covered_lines"], totals["num_statements"]),
        "branches": (totals["covered_branches"], totals["num_branches"]),
        "class_methods": (sum(f["hit"] for f in methods), len(methods)),
        "functions_including_methods": (sum(f["hit"] for f in functions), len(functions)),
    }
    for metric, (hit, total) in counts.items():
        print(f"{metric}: {hit}/{total} ({100 * hit / total:.2f}%)")
    (out / "entries.json").write_text(json.dumps(functions, indent=2), encoding="utf-8")
    return counts


def git(*args):
    return subprocess.check_output(["git", *args], text=True).strip()


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--output", type=Path, default=ROOT / ".tmp" / f"unit-{uuid4().hex}")
    args = parser.parse_args()
    if Path.cwd() != ROOT:
        parser.error("Run from the repository root.")
    out = args.output.resolve()
    out.mkdir(parents=True, exist_ok=False)
    print(f"Unit evidence: {out}", flush=True)
    snapshot = source_snapshot()
    info = dict(commit=git("rev-parse", "HEAD"), branch=git("branch", "--show-current") or "detached",
                changes=git("status", "--short", "--", "app", "tests", "tools"),
                started=datetime.now(timezone.utc).isoformat(), python=platform.python_version(),
                os=platform.platform(), pytest=pytest.__version__, coverage=coverage.__version__)
    cov = coverage.Coverage(source=["app"], branch=True, config_file=False,
                            data_file=str(out / "data.coverage"))
    with patch.object(Engine, "connect", side_effect=AssertionError("Unit test attempted database I/O")):
        with cov.collect():
            status = pytest.main([
                "-q", "-p", "no:cacheprovider", "--basetemp", str(out / "temp"),
                "--junitxml", str(out / "results.xml"), "tests/unit",
                "tests/test_budget_rules.py", "tests/test_recommendations.py",
            ], plugins=[UnitSelection()])
    if source_snapshot() != snapshot or git("rev-parse", "HEAD") != info["commit"]:
        raise RuntimeError("Source changed during the run. Repeat in a new output directory.")
    (out / "sources.json").write_text(json.dumps(snapshot, indent=2), encoding="utf-8")
    info["pytest_exit"] = int(status)
    info["counts"] = export(cov, out)
    hit, total = info["counts"]["statements"]
    info["statement_gate_passed"] = hit * 100 >= total * 80
    (out / "summary.json").write_text(json.dumps(info, indent=2), encoding="utf-8")
    return status or int(not info["statement_gate_passed"])


if __name__ == "__main__":
    sys.exit(main())
