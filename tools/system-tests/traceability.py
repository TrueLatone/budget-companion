"""Join the feature and use-case inventories to observed Cypress outcomes."""

import argparse
import csv
import json
from pathlib import Path
import re

HERE = Path(__file__).resolve().parent
ROOT = HERE.parents[1]
ORIGINAL_USES = {
    **{f"E2E-{i:02}": (2,) for i in range(1, 4)},
    **{f"E2E-{i:02}": (5,) for i in range(4, 7)},
    **{f"E2E-{i:02}": (9,) for i in range(7, 10)},
    "E2E-10": (15, 16), "E2E-11": (15, 16), "E2E-12": (16,),
    "E2E-13": (22,), "E2E-14": (18, 22), "E2E-15": (6, 22),
    "E2E-16": (10, 11), "E2E-17": (22, 30), "E2E-18": (6, 22),
}


def use_cases(case):
    case_id = case["id"]
    if case_id.startswith("PA5-"):
        return (int(case_id.split("-")[1]),)
    if case_id.startswith("E2E-"):
        return ORIGINAL_USES[case_id]
    match = re.search(r"\bUC([0-9,]+)", case["title"])
    if not match:
        raise ValueError(f"Missing use-case ID on {case_id}")
    return tuple(int(code) for code in match[1].split(","))


def write_csv(path, rows):
    with path.open("w", encoding="utf-8", newline="") as file:
        writer = csv.DictWriter(file, fieldnames=list(rows[0]))
        writer.writeheader()
        writer.writerows(rows)


def report(output):
    results = {}
    for suite in ("core", "recommendations"):
        data = json.loads((output / suite / "cypress-results.json").read_text(encoding="utf-8"))
        for case in data["cases"]:
            if not case.get("id") or case["id"] in results:
                raise ValueError(f"Missing or duplicate scenario ID in {suite}: {case}")
            results[case["id"]] = {**case, "use_cases": use_cases(case), "suite": suite}
    write_csv(output / "scenario-results.csv", [
        {**case, "use_cases": " ".join(f"UC{uc:02}" for uc in case["use_cases"])}
        for case in results.values()
    ])

    index = (ROOT / "docs/requirements/use-case-index.md").read_text(encoding="utf-8")
    names = dict(re.findall(r"^\| UC(\d{2}) \| ([^|]+?) \|", index.split("## Build 4")[0], re.M))
    uses = []
    for uc in range(1, 32):
        cases = [case for case in results.values() if uc in case["use_cases"]]
        passes = [case["id"] for case in cases if case["status"] == "passed"]
        uses.append({"use_case": f"UC{uc:02}", "name": names[f"{uc:02}"], "executed": len(cases),
                     "passed": len(passes), "meets_five_passes": len(passes) >= 5,
                     "passing_cases": " ".join(passes)})
    write_csv(output / "use-case-coverage.csv", uses)

    with (HERE / "feature-traceability.csv").open(encoding="utf-8", newline="") as file:
        features = list(csv.DictReader(file))
    for feature in features:
        mapped = feature["cases"].split()
        missing = set(mapped) - results.keys()
        if missing:
            raise ValueError(f"Unknown/missing scenario IDs for {feature['feature']}: {sorted(missing)}")
        passed = [case_id for case_id in mapped if results[case_id]["status"] == "passed"]
        feature["passing_cases"] = " ".join(passed)
        feature["covered"] = bool(mapped and len(passed) == len(mapped))
    write_csv(output / "feature-results.csv", features)
    build = [feature for feature in features if feature["scope"] == "Build 4"]
    counts = {name: {"covered": sum(f["covered"] for f in rows), "total": len(rows)}
              for name, rows in (("build_4_vision_features", build), ("full_vision_inventory", features))}
    final = {"features": counts, "use_cases_with_five_passes": sum(row["meets_five_passes"] for row in uses),
             "use_cases_total": len(uses), "unique_passed_scenarios": sum(c["status"] == "passed" for c in results.values()),
             "unique_scenarios": len(results)}
    (output / "functional-coverage.json").write_text(json.dumps(final, indent=2) + "\n", encoding="utf-8")
    print(json.dumps(final))


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("output", type=Path)
    report(parser.parse_args().output)
