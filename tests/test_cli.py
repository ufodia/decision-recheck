"""Public CLI recovery and portable-report contracts."""
from __future__ import annotations
import json
import os
from pathlib import Path
import socket
import subprocess
import sys
import pytest

from decision_recheck.cli import main
from decision_recheck.demo import example_brief


def cli(*args: str, cwd: Path | None = None) -> subprocess.CompletedProcess[str]:
    env = dict(os.environ, PYTHONIOENCODING="utf-8", PYTHONUTF8="1")
    return subprocess.run([sys.executable, "-m", "decision_recheck", *map(str, args)], cwd=cwd, env=env, text=True, encoding="utf-8", capture_output=True, timeout=35)


def test_cli_help_exposes_actual_workflows():
    result = cli("--help")
    assert result.returncode == 0, result.stderr
    for command in ("demo", "init", "check-brief", "run", "recheck", "report", "validate"):
        assert command in result.stdout


def test_model_free_demo_and_every_report_view_work_from_cli(tmp_path):
    output = tmp_path / "demo"
    result = cli("demo", "--output", output)
    assert result.returncode == 0, result.stderr
    bundles = sorted(output.rglob("bundle.json"))
    assert len(bundles) >= 4, "A, B, repaired C and cosmetic control must be reproducible"
    for bundle in bundles:
        checked = cli("validate", "--bundle", bundle)
        assert checked.returncode == 0, f"{bundle}: {checked.stdout}\n{checked.stderr}"
    for view in ("owner", "buyer", "marketing"):
        report = bundles[0].parent / f"qa-{view}.html"
        rendered = cli("report", "--bundle", bundles[0], "--view", view, "--output", report)
        assert rendered.returncode == 0, rendered.stderr
        html = report.read_text(encoding="utf-8")
        assert "<html" in html.lower()
        assert len(html) > 1500
        assert "evidence" in html.lower()
        assert "HISTORICAL" in html, "Stored report rendering must not imply a current-source check"


@pytest.mark.parametrize("command", ["run", "recheck"])
def test_malformed_brief_is_a_clean_cli_error(tmp_path, command):
    brief = tmp_path / "malformed.json"
    brief.write_text('{"sources":', encoding="utf-8")
    args = [command, "--brief", str(brief), "--output", str(tmp_path / "out")]
    if command == "recheck": args.extend(["--baseline", str(tmp_path / "absent")])
    result = cli(*args)
    assert result.returncode != 0
    assert "Traceback" not in result.stderr


def test_missing_bundle_is_a_clean_cli_error(tmp_path):
    result = cli("validate", "--bundle", tmp_path / "missing.json")
    assert result.returncode != 0
    assert "Traceback" not in result.stderr


def test_init_produces_parseable_brief(tmp_path):
    brief = tmp_path / "brief.json"
    result = cli("init", "--output", brief)
    assert result.returncode == 0, result.stderr
    data = json.loads(brief.read_text(encoding="utf-8"))
    assert isinstance(data, dict)
    assert data.get("sources")
    assert data.get("requirements")

    checked = cli("check-brief", "--brief", brief)
    assert checked.returncode == 0, checked.stderr
    assert json.loads(checked.stdout) == {"valid": True, "errors": [], "warnings": []}


def test_check_brief_identifies_configuration_errors_before_capture(tmp_path):
    brief = example_brief()
    brief["requirements"][0]["field"] = "invoice_prcie"
    brief["claims"][0]["actual_field"] = "entitlement_typo"
    brief["tasks"][0] = {
        "id": "check-help", "url": "https://unapproved.example.test/help/export",
        "steps": [{"action": "assert_text", "selector": "main h1", "value": "Export guidance"}],
    }
    brief["permissions"]["allowed_actions"] = ["read"]
    path = tmp_path / "case.json"
    before = json.dumps(brief).encode()
    path.write_bytes(before)

    checked = cli("check-brief", "--brief", "case.json", cwd=tmp_path)

    assert checked.returncode == 1, checked.stderr
    result = json.loads(checked.stdout)
    assert result["valid"] is False
    assert {error.partition(":")[0] for error in result["errors"]} == {
        "requirements[0].field", "claims[0].actual_field", "tasks[0].url", "tasks[0].steps[0].action",
    }
    assert path.read_bytes() == before
    assert list(tmp_path.iterdir()) == [path]


def test_check_brief_does_not_capture_or_resolve_dns(tmp_path, monkeypatch, capsys):
    def unexpected(*args, **kwargs):
        pytest.fail("Offline brief checking must not resolve DNS or start capture.")

    monkeypatch.setattr(socket, "getaddrinfo", unexpected)
    monkeypatch.setattr("decision_recheck.cli.run_case", unexpected)
    brief = {
        "sources": [{"id": "help", "url": "https://approved.example.test/help", "format": "html"}],
        "tasks": [{"id": "read-help", "url": "https://approved.example.test/help", "steps": [{"action": "read"}]}],
        "permissions": {"allowed_hosts": ["approved.example.test"]},
    }
    path = tmp_path / "case.json"
    path.write_text(json.dumps(brief), encoding="utf-8")

    assert main(["check-brief", "--brief", str(path)]) == 0
    result = json.loads(capsys.readouterr().out)
    assert result["valid"] is True
    assert result["errors"] == []
    assert result["warnings"] == ["tasks[0].steps: No text assertion was declared. This task cannot establish a pass."]


def test_check_brief_warns_when_two_labels_use_the_same_selector(tmp_path, capsys):
    brief = {
        "permissions": {"allowed_hosts": ["approved.example.test"]},
        "sources": [{"id": "terms", "url": "https://approved.example.test/terms", "format": "html",
                     "fields": {"offer": "#export", "plan": "#export"}}],
        "claims": [{"id": "export", "source_id": "terms", "field": "offer",
                    "actual_source_id": "terms", "actual_field": "plan"}],
    }
    path = tmp_path / "brief.json"
    path.write_text(json.dumps(brief), encoding="utf-8")
    assert main(["check-brief", "--brief", str(path)]) == 0
    result = json.loads(capsys.readouterr().out)
    assert result["valid"] is True and not result["errors"]
    warning, = result["warnings"]
    assert "claims[0].actual_field" in warning and "terms.offer" in warning


def test_check_brief_reports_malformed_json(tmp_path):
    brief = tmp_path / "broken.json"
    brief.write_text('{"sources":', encoding="utf-8")

    checked = cli("check-brief", "--brief", brief)

    assert checked.returncode == 1
    report = json.loads(checked.stdout)
    assert report["valid"] is False
    assert "line 1" in report["errors"][0]


@pytest.mark.parametrize("duplicate_key", ['"label"', r'"\u006cabel"'])
def test_check_brief_rejects_duplicate_nested_json_keys(tmp_path, duplicate_key):
    brief = tmp_path / "brief.json"
    brief.write_text(
        '{"sources":[{"id":"offer","inline":{"available":true}}],'
        '"requirements":[{"id":"availability","source_id":"offer",'
        '"field":"available","expected":true,"label":"Availability",'
        f'{duplicate_key}:"Alternate label"'
        '}]}',
        encoding="utf-8",
    )

    checked = cli("check-brief", "--brief", brief)

    assert checked.returncode == 1, checked.stdout
    assert json.loads(checked.stdout) == {
        "valid": False,
        "errors": ["Duplicate JSON object key 'label' in brief. Each object key must appear once."],
        "warnings": [],
    }


def test_check_brief_accepts_utf8_bom_and_same_key_in_distinct_objects(tmp_path):
    brief = tmp_path / "brief.json"
    brief.write_text(json.dumps(example_brief()), encoding="utf-8-sig")

    checked = cli("check-brief", "--brief", brief)

    assert checked.returncode == 0, checked.stderr
    assert json.loads(checked.stdout) == {"valid": True, "errors": [], "warnings": []}
