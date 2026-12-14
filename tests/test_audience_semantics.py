"""Three audience conclusions must remain distinct after copy is repaired."""
import json

import pytest

from decision_recheck.demo import build_demo, example_brief
from decision_recheck.engine import run_case
from decision_recheck.preflight import check_brief


def test_copy_repair_resolves_marketing_alignment_but_preserves_buyer_failures(tmp_path):
    catalog = build_demo(tmp_path / "demo")
    snapshots = {snapshot["id"]: snapshot["bundle"] for snapshot in catalog["snapshots"]}
    expected = {"A": "meets", "B": "fails", "C": "meets", "footer": "meets"}
    for snapshot, fit in expected.items():
        marketing = [d for d in snapshots[snapshot]["decisions"] if d["audience"] == "marketing"]
        assert len(marketing) == 1
        assert marketing[0]["fit"] == fit, (snapshot, marketing[0])
    buyer = {d["requirement_id"]: d for d in snapshots["C"]["decisions"] if d["audience"] == "buyer"}
    assert buyer["budget"]["fit"] == "fails"
    assert buyer["export"]["fit"] == "fails"
    claims = [f for f in snapshots["C"]["findings"] if f["id"].startswith("finding-claim-")]
    assert len(claims) == 2
    assert all(f["support"] == "supported" for f in claims)
    assert any(task["execution"] == "failed" for task in snapshots["C"]["tasks"])

    changed = (tmp_path / "demo" / "B" / "report-marketing.html").read_text(encoding="utf-8")
    assert "If confirmed, correct offer.csv_export for the selected plan and compare it again." in changed
    buyer_report = (tmp_path / "demo" / "C" / "report-buyer.html").read_text(encoding="utf-8")
    assert "fails · proposed · Required" in buyer_report
    assert "meets · proposed · Optional" in buyer_report
    assert "Review a different plan" in buyer_report
    owner_report = (tmp_path / "demo" / "C" / "report-owner.html").read_text(encoding="utf-8")
    assert "Reproduce the material discrepancy on the selected plan" in owner_report


def test_unresolved_fields_name_what_buyer_and_marketing_need(tmp_path):
    brief = example_brief("A")
    price = brief["requirements"][0]
    price["field"] = "invoice_price"
    brief["claims"][0]["actual_field"] = "export_terms"
    root = tmp_path / "unresolved"
    bundle = run_case(brief, root)
    buyer = next(d for d in bundle["decisions"] if d.get("requirement_id") == "budget")
    assert buyer["fit"] == "inconclusive"
    assert "Obtain the selected value for pricing.invoice_price" in buyer["next_step"]
    assert "pricing.invoice_price" in (root / "report-buyer.html").read_text(encoding="utf-8")
    claim = next(f for f in bundle["findings"] if f["id"] == "finding-claim-offer-export")
    assert claim["support"] == "insufficient"
    assert claim["evidence_ids"] == ["source-offer", "source-pricing"]
    assert "Obtain pricing.export_terms" in (root / "report-marketing.html").read_text(encoding="utf-8")


def test_price_condition_and_type_mismatch_have_distinct_follow_ups(tmp_path):
    brief = example_brief("A")
    del brief["scope"]["billing_period"]
    conditional = run_case(brief, tmp_path / "conditional")
    decision = next(d for d in conditional["decisions"] if d.get("requirement_id") == "budget")
    assert decision["fit"] == "conditional"
    assert "Confirm the currency and billing period" in decision["next_step"]

    brief["sources"][0]["inline"]["price"] = "$9 per month"
    unresolved = run_case(brief, tmp_path / "unresolved")
    decision = next(d for d in unresolved["decisions"] if d.get("requirement_id") == "budget")
    assert decision["fit"] == "inconclusive"
    assert "Select a compatible value for pricing.price" in decision["next_step"]


@pytest.mark.parametrize("fields, reference", [
    ({}, "promise"),
    ({"promise": "csv", "copy": "csv"}, "copy"),
    ({"promise": ".", "copy": "$"}, "copy"),
    ({"promise": "$", "copy": ""}, "copy"),
])
def test_one_extraction_cannot_verify_itself(tmp_path, fields, reference):
    brief = {
        "sources": [{"id": "offer", "inline": {"promise": True, "csv": True}, "fields": fields}],
        "claims": [{"id": "export", "source_id": "offer", "field": "promise",
                    "actual_source_id": "offer", "actual_field": reference}],
    }
    path = tmp_path / "brief.json"
    path.write_text(json.dumps(brief), encoding="utf-8")
    errors, warnings = check_brief(path)
    assert not errors
    assert len(warnings) == 1 and "claims[0]" in warnings[0] and "actual_field" in warnings[0]
    root = tmp_path / "result"
    bundle = run_case(path, root)
    finding, = bundle["findings"]
    assert finding["support"] == "insufficient"
    assert finding["evidence_ids"] == ["source-offer"]
    assert "offer.promise" in finding["summary"] and f"offer.{reference}" in finding["summary"]
    assert "distinct product reference" in (root / "report-marketing.html").read_text(encoding="utf-8")
    assert {d["audience"]: d["fit"] for d in bundle["decisions"]} == {
        "marketing": "inconclusive", "owner": "inconclusive",
    }
    assert bundle["freshness"]["state"] == "CURRENT"


def test_missing_self_reference_still_requires_both_observations(tmp_path):
    brief = example_brief()
    brief["claims"][0].update(field="absent", actual_source_id="offer", actual_field="absent")
    bundle = run_case(brief, tmp_path / "missing")
    finding = next(f for f in bundle["findings"] if f["id"] == "finding-claim-offer-export")
    assert finding["support"] == "insufficient"
    assert "No value was established for offer.absent" in finding["summary"]
    assert "distinct product reference" in finding["suggestion"]


@pytest.mark.parametrize("entitlement, support, fit", [
    (True, "supported", "meets"),
    (False, "conflicting", "fails"),
])
def test_separate_fields_in_one_document_remain_comparable(tmp_path, entitlement, support, fit):
    brief = {
        "sources": [{"id": "terms", "inline": {"promise": True, "plan": {"allowed": entitlement}},
                     "fields": {"offer": "promise", "actual": "plan.allowed"}}],
        "claims": [{"id": "export", "source_id": "terms", "field": "offer",
                    "actual_source_id": "terms", "actual_field": "actual"}],
    }
    path = tmp_path / "brief.json"
    path.write_text(json.dumps(brief), encoding="utf-8")
    assert check_brief(path) == ([], [])
    bundle = run_case(path, tmp_path / "comparison")
    assert bundle["findings"][0]["support"] == support
    assert {d["fit"] for d in bundle["decisions"]} == {fit}
    assert bundle["freshness"]["state"] == "CURRENT"


def test_self_comparison_keeps_independent_conflicts_visible(tmp_path):
    brief = example_brief("B")
    brief["claims"][0]["actual_source_id"] = "offer"
    bundle = run_case(brief, tmp_path / "mixed")
    findings = {f["id"]: f["support"] for f in bundle["findings"]}
    assert findings["finding-claim-offer-export"] == "insufficient"
    assert findings["finding-claim-help-export"] == "conflicting"
    assert {d["fit"] for d in bundle["decisions"] if d["audience"] in ("owner", "marketing")} == {"fails"}
