"""Exercise browser selection without installing or starting any browser."""
from __future__ import annotations

import os
from unittest.mock import Mock

import pytest
from playwright.sync_api import Error

from browser_channels import select_channel
from decision_recheck import browser as browser_module


@pytest.fixture
def launches(monkeypatch):
    monkeypatch.delenv("DRC_BROWSER_CHANNEL", raising=False)
    calls = []
    outcomes = {}

    def launch(playwright, *, timeout_ms, permissions):
        channel = os.environ["DRC_BROWSER_CHANNEL"]
        calls.append((channel, timeout_ms))
        outcome = outcomes[channel]
        if isinstance(outcome, Error):
            raise outcome
        return outcome

    monkeypatch.setattr(browser_module, "_launch", launch)
    return calls, outcomes


def test_fallback_uses_first_working_page_and_restores_environment(launches):
    calls, outcomes = launches
    closed = Mock()
    closed.new_context.return_value.new_page.return_value.set_content.side_effect = Error("closed")
    working = Mock()
    outcomes.update(chromium=closed, chrome=working)
    with pytest.warns(UserWarning, match="DRC_BROWSER_CHANNEL=chrome.*chromium: page probe"):
        assert select_channel(Mock()) == "chrome"
    assert [channel for channel, _ in calls] == ["chromium", "chrome"]
    closed.close.assert_called_once()
    working.close.assert_called_once()
    assert "DRC_BROWSER_CHANNEL" not in os.environ


@pytest.mark.parametrize("reason", ["Executable doesn't exist at /missing", "closed"])
def test_explicit_channel_must_work_even_for_tests_expecting_a_block(launches, monkeypatch, reason):
    calls, outcomes = launches
    monkeypatch.setenv("DRC_BROWSER_CHANNEL", "chrome")
    outcomes["chrome"] = Error(reason)
    with pytest.raises(pytest.fail.Exception, match="chrome:"):
        select_channel(Mock())
    assert [channel for channel, _ in calls] == ["chrome"]
    assert os.environ["DRC_BROWSER_CHANNEL"] == "chrome"


def test_invalid_channel_cannot_trigger_automatic_selection(launches, monkeypatch):
    calls, _ = launches
    monkeypatch.setenv("DRC_BROWSER_CHANNEL", "unknown")
    with pytest.raises(pytest.fail.Exception, match="DRC_BROWSER_CHANNEL"):
        select_channel(Mock())
    assert not calls


@pytest.mark.parametrize("crash", [False, True])
def test_only_all_missing_browsers_may_skip(launches, crash):
    calls, outcomes = launches
    outcomes.update(
        chromium=Error("closed" if crash else "Executable doesn't exist at /missing"),
        chrome=Error("Chromium distribution 'chrome' is not found"),
        msedge=Error("Chromium distribution 'msedge' is not found"),
    )
    expected = pytest.fail.Exception if crash else pytest.skip.Exception
    with pytest.raises(expected, match="chromium: .*chrome: not installed.*msedge: not installed"):
        select_channel(Mock())
    assert sum(timeout for _, timeout in calls) <= 15000
    assert "DRC_BROWSER_CHANNEL" not in os.environ
