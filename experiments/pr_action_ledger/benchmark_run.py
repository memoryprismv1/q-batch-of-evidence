"""Run the deterministic PR action-ledger benchmark fixture."""
from __future__ import annotations

import argparse
import json
from pathlib import Path

from .benchmark import evaluate_case


def run(output: Path) -> dict:
    if output.exists() and any(output.iterdir()):
        raise FileExistsError(f"output directory must be new or empty: {output}")
    output.mkdir(parents=True, exist_ok=True)
    fixture = json.loads(Path(__file__).with_name("fixtures.json").read_text(encoding="utf-8"))
    results = []
    for case in fixture["cases"]:
        observed = evaluate_case(case)
        expected = case["expected"]
        actual_obligations = {item["obligation_id"]: item["status"] for item in observed["obligations"]}
        actual_reviews = {item["event_id"]: item["status"] for item in observed["review_freshness"]}
        passed = actual_obligations == expected["obligation_status"] and actual_reviews == expected["review_freshness"]
        results.append({"case_id": case["case_id"], "passed": passed, "observed": observed, "expected": expected})
    report = {
        "benchmark_id": fixture["benchmark_id"],
        "schema_version": fixture["schema_version"],
        "passed": all(item["passed"] for item in results),
        "case_count": len(results),
        "pass_count": sum(item["passed"] for item in results),
        "results": results,
    }
    (output / "benchmark-report.json").write_text(json.dumps(report, indent=2) + "\n", encoding="utf-8")
    return report


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--output", type=Path, required=True)
    args = parser.parse_args()
    report = run(args.output)
    print(json.dumps({key: report[key] for key in ("benchmark_id", "passed", "case_count", "pass_count")}, indent=2))
    return 0 if report["passed"] else 1


if __name__ == "__main__":
    raise SystemExit(main())
