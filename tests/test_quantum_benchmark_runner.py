"""Contract tests for the public Q03 runner, not an independent evaluation."""

import json

from evaluation.quantum_benchmark import investigation_demo, run_benchmarks


def test_demo_executes_all_available_authorized_checks_with_separate_claims():
    demo = investigation_demo()
    assert demo["llm_used"] is False
    assert demo["approved"] == demo["selected"]
    assert {name: result["status"] for name, result in demo["results"].items()} == {
        "quantum.normalization": "PASS",
        "quantum.energy": "PASS",
        "quantum.schrodinger_residual": "FAIL",
        "quantum.reference_comparison": "FAIL",
    }


def test_public_scores_match_claim_specific_expectations_and_serialize():
    report = run_benchmarks()
    json.dumps(report, allow_nan=False)
    assert len(report["cases"]) >= 12
    assert all(
        group["expectation_mismatches"] == 0 for group in report["metrics"].values()
    )
    assert report["wrong_refinement"]["status"] == "PASS"
    sparse = next(row for row in report["cases"] if row["case"] == "sparse_alias")
    assert sparse["results"]["reference"]["status"] == "PASS"
    assert sparse["results"]["residual"]["status"] == "UNKNOWN"
    assert report["runtime_seconds"] > 0
