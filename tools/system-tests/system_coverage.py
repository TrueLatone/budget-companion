"""Instrument Python system requests and export Cypress-driven measurements."""

import argparse
import ast
import json
from pathlib import Path

import coverage

ROOT = Path(__file__).resolve().parents[2]


def start(output, mode):
    cov = coverage.Coverage(source=[str(ROOT / "app")], branch=True, config_file=False,
                            data_file=str(output / ("python-" + mode + ".coverage")))
    cov.start()
    cov.switch_context("startup")
    return cov


def instrument_requests(application, cov):
    # Both test servers process requests serially. Keep the system context
    # across ordinary requests and switch only around fixture operations.
    cov.switch_context("system")

    def dispatch(environ, start_response):
        if not environ.get("PATH_INFO", "").startswith("/__test__/"):
            return application(environ, start_response)
        cov.switch_context("fixture")
        try:
            return application(environ, start_response)
        finally:
            cov.switch_context("system")
    return dispatch


def method_entries(source, covered):
    for node in ast.walk(ast.parse(source.read_text(encoding="utf-8"))):
        if isinstance(node, (ast.FunctionDef, ast.AsyncFunctionDef)):
            body = node.body
            if ast.get_docstring(node, clean=False) is not None:
                body = body[1:]
            if body:
                yield {"function": node.name, "line": node.lineno, "entry": body[0].lineno,
                       "covered": body[0].lineno in covered}


def report(output):
    cov = coverage.Coverage(source=[str(ROOT / "app")], branch=True, config_file=False,
                            data_file=str(output / "python-system.coverage"))
    for mode in ("core", "recommendations"):
        if not (output / ("python-" + mode + ".coverage")).is_file():
            raise RuntimeError(f"Missing system measurements for {mode}")
        data = coverage.CoverageData(basename=str(output / ("python-" + mode + ".coverage")))
        data.read()
        cov.get_data().update(data)
    cov.save()

    contexts = ["startup", "system"]
    for name, selected in (("coverage", contexts), ("requests-only", ["system"])):
        cov.json_report(outfile=str(output / f"python-{name}.json"), contexts=selected, pretty_print=True)
    cov.xml_report(outfile=str(output / "python-coverage.xml"), contexts=contexts)
    data = json.loads((output / "python-coverage.json").read_text(encoding="utf-8"))
    methods = []
    for filename, measures in data["files"].items():
        entries = method_entries(ROOT / filename, set(measures["executed_lines"]))
        methods.extend(dict(file=filename, **entry) for entry in entries)
    totals = data["totals"]
    result = {
        "scope": "All application Python in app/. Only application startup and actual HTTP requests.",
        "excluded_context": "Fixture seeding, test fixture routes, and pytest.",
        "statements": {"covered": totals["covered_lines"], "total": totals["num_statements"]},
        "methods": {"covered": sum(item["covered"] for item in methods), "total": len(methods)},
        "branches": {"covered": totals["covered_branches"], "total": totals["num_branches"]},
        "method_definition": "First executable body line of a Python function or method, via AST.",
        "method_details": methods,
    }
    (output / "python-summary.json").write_text(json.dumps(result, indent=2) + "\n", encoding="utf-8")
    for key in ("statements", "methods", "branches"):
        count = result[key]
        print(f"Python {key}: {count['covered']}/{count['total']} ({count['covered']/count['total']:.2%})")


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("output", type=Path)
    report(parser.parse_args().output)
