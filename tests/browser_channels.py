"""Select the test browser without changing the runner's channel policy."""
from __future__ import annotations

import os
import warnings
from contextlib import closing

import pytest
from playwright.sync_api import Error, Playwright

from decision_recheck import browser as browser_module

_CHANNELS = ("chromium", "chrome", "msedge")
_PERMISSIONS = {"allowed_hosts": ["127.0.0.1"], "allow_private_network": True}


def select_channel(playwright: Playwright) -> str:
    """Check the runner's launch flags and an in-memory page before testing."""
    requested = os.environ.get("DRC_BROWSER_CHANNEL")
    if requested is not None and requested not in _CHANNELS:
        pytest.fail("DRC_BROWSER_CHANNEL must be chromium, chrome or msedge.")
    channels = (requested,) if requested else _CHANNELS
    failures = []
    all_missing = True
    with pytest.MonkeyPatch.context() as env:
        for channel in channels:
            env.setenv("DRC_BROWSER_CHANNEL", channel)
            # Keep the three launches plus page checks below half of pytest's
            # 45-second timeout. An explicit channel has the whole launch budget.
            try:
                browser = browser_module._launch(
                    playwright, timeout_ms=15000 // len(channels), permissions=_PERMISSIONS
                )
            except Error as error:
                message = str(error)
                missing = (
                    "Executable doesn't exist at" in message
                    or f"Chromium distribution '{channel}' is not found" in message
                )
                all_missing = all_missing and missing
                failures.append(f"{channel}: {'not installed' if missing else type(error).__name__}")
                continue
            try:
                with closing(browser):
                    browser.new_context().new_page().set_content("<p>probe</p>", timeout=1500)
            except Error as error:
                all_missing = False
                failures.append(f"{channel}: page probe {type(error).__name__}")
                continue
            if failures:
                warnings.warn(
                    f"Browser tests use DRC_BROWSER_CHANNEL={channel} because " + "; ".join(failures),
                    stacklevel=2,
                )
            return channel

    reasons = "No browser channel could start and load a page (" + "; ".join(failures) + ")."
    if requested or not all_missing:
        pytest.fail(reasons)
    pytest.skip(reasons + " Run `playwright install --no-shell chromium` or select an installed browser.")
