"""Optional live static-demo smoke checks. Set DRC_DEMO_URL to an owned preview."""
from __future__ import annotations
from copy import deepcopy
import json
import os
import re
from urllib.parse import urljoin
from xml.etree import ElementTree
import pytest
from playwright.sync_api import expect, sync_playwright


@pytest.fixture
def demo_target(request):
    base_url = os.environ.get("DRC_DEMO_URL")
    if not base_url: pytest.skip("Set DRC_DEMO_URL to test the served static demo")
    # An unconfigured optional demo must not launch a browser.
    return base_url, request.getfixturevalue("installed_browser")


@pytest.fixture
def demo_page(request, demo_target):
    base_url, channel = demo_target
    with sync_playwright() as p:
        browser = p.chromium.launch(channel=channel, headless=True)
        width = getattr(request, "param", None)
        options = {}
        if width is not None:
            options = {"viewport": {"width": width, "height": 800},
                       "is_mobile": width < 1000, "has_touch": width < 1000}
        context = browser.new_context(accept_downloads=True, **options)
        page = context.new_page()
        errors = []
        page.on("pageerror", lambda error: errors.append(str(error)))
        response = page.goto(base_url, wait_until="domcontentloaded")
        assert response and response.ok
        expect(page.locator("#download-bundle")).to_be_enabled()
        expect(page.locator("#report-content .finding").first).to_be_visible()
        yield page, base_url, errors
        browser.close()
        assert errors == [], errors


@pytest.mark.parametrize("demo_page", [360, 1280], indirect=True)
def test_plugin_setup_retains_runner_and_reveals_commands(demo_page):
    page, _, _ = demo_page
    card = page.locator("#get-started .terminal-card")
    expect(card.locator(":scope > pre")).to_contain_text("uv sync --locked")
    toggle = card.locator("summary")
    commands = card.locator("details pre")
    expect(commands).to_be_hidden()
    toggle.focus()
    toggle.press("Enter")
    expect(commands).to_be_visible()
    expect(commands).to_contain_text("/plugin marketplace add ufodia/decision-recheck")
    expect(commands).to_contain_text("/plugin install decision-recheck@decision-recheck")
    expect(card.locator("details")).to_contain_text("/decision-recheck:decision-recheck")
    assert commands.evaluate("el => el.scrollWidth <= el.clientWidth + 1")
    toggle.press("Space")
    expect(commands).to_be_hidden()


@pytest.mark.parametrize("demo_page", [390], indirect=True)
def test_print_studio_touch_playback_and_export_selected_frame(demo_page):
    page, _, _ = demo_page
    studio = page.locator("#print-studio")
    play = studio.locator("#print-play")
    phase = studio.locator("#print-phase")
    studio.locator('[data-edition="marketing"]').tap()
    expect(studio.locator("#print-title")).to_contain_text("Bloom")
    expect(play).to_have_accessible_name("Play animation")
    initial = phase.input_value()
    play.tap()
    expect(play).to_have_accessible_name("Pause animation")
    expect(phase).not_to_have_value(initial)
    play.tap()
    expect(play).to_have_accessible_name("Play animation")
    phase.press("End")
    phase.press("ArrowLeft")
    expect(phase).to_have_value("358")
    with page.expect_download() as saved:
        studio.locator("#print-save").tap()
    assert saved.value.suggested_filename.endswith(".svg")
    svg = ElementTree.parse(saved.value.path()).getroot()
    assert svg.tag == "{http://www.w3.org/2000/svg}svg"
    recipe = json.loads(svg.findtext("{*}metadata"))
    assert (recipe["study"], recipe["phase"]) == (2, 358)
    tags = {node.tag.split("}")[-1] for node in svg.iter()}
    assert tags & {"path", "ellipse", "polygon", "polyline"}
    assert tags.isdisjoint({"script", "animate", "animateTransform", "foreignObject"})


@pytest.mark.parametrize("demo_page", [320, 1440], indirect=True)
def test_print_studio_and_report_share_audience_with_reduced_motion(demo_page):
    page, _, _ = demo_page
    page.emulate_media(reduced_motion="reduce")
    page.reload()
    expect(page.locator("#download-bundle")).to_be_enabled()
    title = page.locator("#print-title")
    selected = page.locator('[data-edition][aria-pressed="true"]')
    expect(title).to_contain_text("Orbit")
    expect(selected).to_have_attribute("data-edition", "owner")
    expect(page.locator("#print-play")).to_have_accessible_name("Play animation")
    page.locator('[data-edition="buyer"]').click()
    expect(title).to_contain_text("Strata")
    page.locator("#explore-changed-offer").click()
    expect(page.locator("#role-buyer")).to_have_attribute("aria-selected", "true")
    expect(page.locator("#open-report")).to_have_attribute("href", "/data/B/report-buyer.html")
    page.locator("#role-buyer").press("ArrowRight")
    expect(page.locator("#role-marketing")).to_be_focused()
    expect(title).to_contain_text("Bloom")
    expect(selected).to_have_attribute("data-edition", "marketing")
    expect(page.locator("#print-play")).to_have_accessible_name("Play animation")
    assert page.evaluate("document.documentElement.scrollWidth") == page.viewport_size["width"]


@pytest.mark.parametrize("demo_page", [320, 820, 1366], indirect=True)
def test_print_controls_stay_in_place_and_settings_belong_to_the_reader(demo_page):
    page, _, _ = demo_page
    page.emulate_media(reduced_motion="reduce")
    controls = page.locator("#print-adjust, #print-play, #print-save, #explore-changed-offer")
    page.locator("#print-adjust").scroll_into_view_if_needed()
    before = _control_boxes(controls)
    page.locator("#print-adjust").click()
    assert _control_boxes(controls) == before
    page.locator("#print-ink").select_option(label="Ember")
    page.locator("#print-seed").fill("9999")
    lines = page.locator("#print-density")
    lines.fill("145")
    expect(page.locator("#print-error")).to_contain_text("144")
    lines.fill("144")
    expect(page.locator("#print-error")).to_be_empty()
    page.locator('[data-edition="buyer"]').click()
    expect(lines).to_have_value("64")
    page.locator('[data-edition="owner"]').click()
    expect(lines).to_have_value("144")
    expect(page.locator("#print-seed")).to_have_value("9999")
    expect(page.locator("#print-ink")).to_have_value("Ember")
    assert page.evaluate("document.documentElement.scrollWidth") == page.viewport_size["width"]
    page.locator("#print-reset").click()
    expect(lines).to_have_value("88")
    page.locator("#print-report").click()
    expect(page.locator("#report-content h3")).to_be_in_viewport()


@pytest.mark.parametrize("demo_page", [375, 1440], indirect=True)
def test_price_chart_opens_the_matching_evidence_without_changing_audience(demo_page):
    page, base_url, _ = demo_page
    page.emulate_media(reduced_motion="reduce")
    page.goto(base_url.rstrip("/") + "/#snapshot-C")
    expect(page.locator("#open-report")).to_have_attribute("href", "/data/C/report-owner.html")
    page.locator("#role-buyer").click()
    for name in ("A", "B", "C"):
        link = page.locator(f'[data-price-case="{name}"]')
        source = page.request.get(urljoin(base_url, f"/data/{name}/artifacts/source-pricing.json")).json()
        minimum = source["price"] if source["features"]["csv_export"] else source["pro_price"]
        expect(link.locator("b")).to_have_text(f"${minimum}")
        if page.viewport_size["width"] == 375:
            link.tap()
        else:
            link.focus()
            link.press("Enter")
        expect(page.locator(f"#snapshot-{name}")).to_have_attribute("aria-selected", "true")
        expect(page.locator("#open-report")).to_have_attribute("href", f"/data/{name}/report-buyer.html")
    page.locator("#snapshot-A").click()
    page.locator('[data-price-case="C"]').click()
    expect(page.locator("#snapshot-C")).to_have_attribute("aria-selected", "true")
    assert page.locator(".price-chart").evaluate("e => e.getAnimations({subtree:true}).length") == 0
    assert page.evaluate("document.documentElement.scrollWidth") == page.viewport_size["width"]


def test_demo_snapshot_and_audience_views_use_actual_report_data(demo_page):
    page, base_url, errors = demo_page
    for snapshot in ("A", "B", "C", "footer"):
        page.locator(f'[data-snapshot="{snapshot}"]').click()
        expect(page.locator(f'[data-snapshot="{snapshot}"]')).to_have_attribute("aria-selected", "true")
        for role, label in (("owner", "Product owner"), ("buyer", "Buyer / user"), ("marketing", "Marketing / support")):
            page.locator(f'[data-role="{role}"]').click()
            expect(page.locator(".report-kicker")).to_contain_text(label)
            href = page.locator("#open-report").get_attribute("href")
            assert href == f"/data/{snapshot}/report-{role}.html"
            response = page.request.get(urljoin(base_url, href))
            assert response.ok, href
        for link in page.locator(".artifact-download").all():
            href = link.get_attribute("href")
            assert href.startswith(f"/data/{snapshot}/artifacts/")
            assert page.request.get(urljoin(base_url, href)).ok, href
    page.locator('[data-snapshot="B"]').click()
    page.locator('[data-role="buyer"]').click()
    expect(page.locator("#report-content")).to_contain_text("fails")
    expect(page.locator("#report-content")).to_contain_text("29")
    expect(page.locator(".report-statuses")).to_contain_text("Required")
    expect(page.locator(".finding-label").filter(has_text="Optional")).to_be_visible()
    expect(page.locator("#report-content")).to_contain_text("Treat this criterion as unmet for the checked plan.")
    page.set_viewport_size({"width": 375, "height": 812})
    assert page.evaluate("document.documentElement.scrollWidth") == 375
    page.locator('[data-snapshot="C"]').click()
    expect(page.locator("#report-content")).to_contain_text("fails")
    page.locator('[data-role="marketing"]').click()
    expect(page.locator("#report-content")).to_contain_text("Fit: meets")
    page.locator('[data-role="buyer"]').click()
    page.locator('[data-snapshot="footer"]').click()
    expect(page.locator("#report-content")).to_contain_text("meets")


def test_demo_tabs_support_keyboard_and_evidence_expansion(demo_page):
    page, _, _ = demo_page
    page.locator('[data-snapshot="A"]').focus()
    page.keyboard.press("ArrowRight")
    expect(page.locator('[data-snapshot="B"]')).to_be_focused()
    expect(page.locator('[data-snapshot="B"]')).to_have_attribute("aria-selected", "true")
    page.keyboard.press("End")
    expect(page.locator('[data-snapshot="footer"]')).to_be_focused()
    page.keyboard.press("Home")
    expect(page.locator('[data-snapshot="A"]')).to_be_focused()
    page.locator('[data-role="owner"]').focus()
    page.keyboard.press("ArrowRight")
    expect(page.locator('[data-role="buyer"]')).to_be_focused()
    link = page.get_by_role("link", name="task-capture-attempt-export").first
    target = link.get_attribute("href")
    link.focus()
    page.keyboard.press("Enter")
    evidence = page.locator(target).locator("xpath=ancestor-or-self::details")
    expect(evidence).to_have_attribute("open", "")
    expect(evidence.locator("summary")).to_be_focused()
    page.locator('[data-role="marketing"]').click()
    expect(evidence).to_have_attribute("open", "")


def _control_boxes(locator):
    return locator.evaluate_all("""items => items.map(item => {
        const {x, y, width, height} = item.getBoundingClientRect()
        return [x, y, width, height]
    }).flat()""")


@pytest.mark.parametrize("demo_page", [320, 390, 768, 1440], indirect=True)
def test_audience_tabs_keep_their_hit_areas(demo_page):
    page, _, _ = demo_page
    width = page.viewport_size["width"]
    tabs = page.locator("[data-role]")
    page.locator(".role-tabs").evaluate("el => el.scrollIntoView({block:'center', behavior:'instant'})")
    page.evaluate("document.fonts.ready")
    before = _control_boxes(tabs)
    for role in ("buyer", "marketing", "owner"):
        tab = page.locator(f"#role-{role}")
        if width < 1000:
            tab.tap()
        else:
            tab.click()
        expect(tab).to_have_attribute("aria-selected", "true")
        assert _control_boxes(tabs) == pytest.approx(before, abs=0.25)
        assert tab.evaluate("""el => {
            const {x,y,width,height} = el.getBoundingClientRect()
            return el.contains(document.elementFromPoint(x + width/2, y + height/2))
        }""")
        assert page.evaluate("document.documentElement.scrollWidth") == width


def test_change_trail_stays_open_only_for_the_same_snapshot(demo_page):
    page, _, _ = demo_page
    page.locator("#snapshot-B").click()
    trail = page.locator(".change-note")
    trail.locator("summary").click()
    for selector in ("#role-buyer", "#snapshot-B"):
        page.locator(selector).click()
        expect(trail).to_have_attribute("open", "")
    page.locator("#snapshot-C").click()
    expect(trail).to_be_visible()
    expect(trail).not_to_have_attribute("open", "")


def test_demo_json_download_is_the_selected_generated_bundle(demo_page, tmp_path):
    page, _, _ = demo_page
    page.locator('[data-snapshot="B"]').click()
    with page.expect_download() as download_info:
        page.locator("#download-bundle").click()
    download = download_info.value
    assert download.suggested_filename == "decision-recheck-B.json"
    path = tmp_path / download.suggested_filename
    download.save_as(path)
    bundle = json.loads(path.read_text(encoding="utf-8"))
    assert bundle["schema_version"] == "1.0"
    assert bundle["mode"] == "fixture"
    assert bundle["artifacts"] and bundle["decisions"]
    pricing = next(source for source in bundle["sources"] if source["id"] == "pricing")
    assert pricing["values"]["price"] == 29


def test_local_metadata_import_renders_untrusted_text_without_execution(demo_page):
    page, base_url, _ = demo_page
    catalog = page.request.get(urljoin(base_url, "/data/demo.json")).json()
    bundle = deepcopy(catalog["snapshots"][0]["bundle"])
    payload = '<img src=x onerror="window.__injected=true">'
    bundle["title"] = payload
    bundle["decisions"][0]["title"] = payload
    bundle["decisions"][0]["next_step"] = payload
    for source in bundle["sources"]:
        source["url"] = "https://should-not-fetch.invalid/private-source"
    requests = []
    page.on("request", lambda request: requests.append(request.url))
    page.locator("#bundle-file").set_input_files({"name": "synthetic-untrusted.json", "mimeType": "application/json", "buffer": json.dumps(bundle).encode()})
    expect(page.locator(".case-sidebar #import-feedback")).to_contain_text("metadata preview")
    expect(page.locator("#case-title")).to_have_text(payload)
    page.locator('[data-role="buyer"]').click()
    expect(page.locator("#report-content")).to_contain_text(payload)
    assert page.locator('img[src="x"]').count() == 0
    assert page.evaluate("window.__injected === true") is False
    assert page.locator(".artifact-download").count() == 0
    expect(page.locator("#open-report")).to_be_hidden()
    assert not any("should-not-fetch.invalid" in url for url in requests), "Opening a local metadata bundle must not contact its supplied sources"
    page.locator('[data-snapshot="A"]').click()
    expect(page.locator("#open-report")).to_be_visible()


def test_invalid_and_oversized_import_preserve_working_fixture(demo_page):
    page, _, _ = demo_page
    feedback = page.locator(".case-sidebar #import-feedback")
    page.locator("#bundle-file").set_input_files({"name": "broken.json", "mimeType": "application/json", "buffer": b'{"schema_version":'})
    expect(feedback).to_be_visible()
    expect(feedback).to_contain_text("Could not open")
    expect(page.locator("#demo-feedback")).not_to_contain_text("Could not open")
    page.locator('[data-snapshot="B"]').click()
    expect(page.locator("#report-content .finding").first).to_be_visible()
    page.locator("#bundle-file").set_input_files({"name": "oversized.json", "mimeType": "application/json", "buffer": b"x" * (2 * 1024 * 1024 + 1)})
    expect(feedback).to_contain_text("smaller than 2 MB")
    page.locator('[data-role="buyer"]').click()
    expect(page.locator("#report-content")).to_contain_text("fails")


@pytest.fixture
def unloaded_demo_page(demo_target):
    """Own a browser before navigation so initial network failures can be tested."""
    base_url, channel = demo_target
    with sync_playwright() as p:
        browser = p.chromium.launch(channel=channel, headless=True)
        page = browser.new_page(accept_downloads=True)
        errors = []
        page.on("pageerror", lambda error: errors.append(str(error)))
        catalog = page.request.get(urljoin(base_url, "/data/demo.json")).json()
        yield page, base_url, catalog
        browser.close()
        assert errors == [], errors


def _select_bundle(page, bundle, name="local-review.json"):
    page.locator("#bundle-file").set_input_files({
        "name": name, "mimeType": "application/json",
        "buffer": json.dumps(bundle).encode(),
    })


def _import_example(page, catalog):
    bundle = deepcopy(catalog["snapshots"][0]["bundle"])
    bundle["title"] = "My retained local review"
    _select_bundle(page, bundle)
    expect(page.locator("#case-title")).to_have_text("My retained local review")
    return bundle


@pytest.mark.parametrize("width", [320, 768, 1440])
def test_import_keeps_file_actions_in_place_with_long_titles(unloaded_demo_page, width):
    page, base_url, catalog = unloaded_demo_page
    page.set_viewport_size({"width": width, "height": 800})
    page.goto(base_url)
    expect(page.locator("#download-bundle")).to_be_enabled()
    label = page.locator(".import-label")
    label.evaluate("el => el.scrollIntoView({block:'center', behavior:'instant'})")
    page.evaluate("document.fonts.ready")
    actions = page.locator(".import-label, #download-bundle")
    before = _control_boxes(actions)
    bundle = deepcopy(catalog["snapshots"][1]["bundle"])
    bundle["title"] = "Scope" * 22
    bundle["scope"]["plan"] = "Plan" * 22
    bundle["sources"][0]["id"] = "QuarterlyExportCheck" * 4
    bundle["status"] = "Test" * 22
    with page.expect_file_chooser() as chooser:
        label.click()
    chooser.value.set_files({"name": "review.json", "mimeType": "application/json",
                             "buffer": json.dumps(bundle).encode()})
    expect(page.locator("#case-title")).to_have_text(bundle["title"])
    assert _control_boxes(actions) == pytest.approx(before, abs=0.25)
    page.locator(".evidence-item").first.locator("summary").click()
    assert page.locator("#case-title").evaluate("el => el.scrollWidth <= el.clientWidth")
    assert page.evaluate("document.documentElement.scrollWidth") == width


def test_retry_target_stays_put_during_pending_request(unloaded_demo_page):
    page, base_url, catalog = unloaded_demo_page
    page.set_viewport_size({"width": 320, "height": 568})
    page.route("**/data/demo.json", lambda route: route.fulfill(status=503, body="{}"), times=1)
    page.goto(base_url)
    retry = page.locator("#retry-fixture")
    expect(retry).to_be_visible()
    retry.evaluate("el => el.scrollIntoView({block:'center', behavior:'instant'})")
    page.evaluate("document.fonts.ready")
    before = _control_boxes(retry)
    pending = {}

    def complete_retry(route):
        pending["disabled"] = retry.get_attribute("aria-disabled")
        pending["message"] = page.locator("#demo-feedback").inner_text()
        pending["box"] = _control_boxes(retry)
        route.fulfill(json=catalog)

    page.route("**/data/demo.json", complete_retry)
    with page.expect_response(lambda response: response.url.endswith("/data/demo.json")):
        retry.click()
    assert pending["disabled"] == "true"
    assert "Loading" in pending["message"]
    assert pending["box"] == pytest.approx(before, abs=0.25)
    expect(retry).to_be_hidden()
    expect(page.locator("#snapshot-A")).to_be_focused()


def test_missing_catalog_keeps_import_until_successful_retry(unloaded_demo_page):
    page, base_url, catalog = unloaded_demo_page
    def fail(route):
        route.fulfill(status=503, body="temporarily unavailable")
    page.route("**/data/demo.json", fail)
    page.goto(base_url)
    expect(page.locator("#retry-fixture")).to_be_visible()
    bundle = _import_example(page, catalog)
    page.locator('[data-snapshot="B"]').click()
    expect(page.locator("#case-title")).to_have_text(bundle["title"])
    expect(page.locator("#demo-feedback")).to_contain_text("local preview stays open")
    expect(page.locator("#open-report")).to_be_hidden()
    assert page.locator('[data-snapshot][aria-selected="true"]').count() == 0
    page.unroute("**/data/demo.json", fail)
    page.locator("#retry-fixture").click()
    expect(page.locator("#retry-fixture")).to_be_hidden()
    expect(page.locator("#case-title")).to_have_text(bundle["title"])
    page.locator('[data-snapshot="B"]').click()
    expect(page.locator('[data-snapshot="B"]')).to_have_attribute("aria-selected", "true")
    expect(page.locator("#case-title")).to_contain_text("within budget")
    expect(page.locator("#open-report")).to_have_attribute("href", "/data/B/report-owner.html")


def test_late_catalog_failure_does_not_replace_imported_status(unloaded_demo_page):
    page, base_url, catalog = unloaded_demo_page
    pending = []
    page.route("**/data/demo.json", lambda route: pending.append(route))
    page.goto(base_url, wait_until="domcontentloaded")
    bundle = _import_example(page, catalog)
    status = page.locator("#run-status").text_content()
    assert pending, "The catalog request must be outstanding for this regression"
    pending[0].fulfill(status=503, body="unavailable")
    expect(page.locator("#retry-fixture")).to_be_visible()
    expect(page.locator("#run-status")).to_have_text(status)
    expect(page.locator("#case-title")).to_have_text(bundle["title"])
    expect(page.locator("#download-bundle")).to_be_enabled()


def test_changed_offer_cta_remembers_selection_while_loading(unloaded_demo_page):
    page, base_url, catalog = unloaded_demo_page
    pending = []
    page.route("**/data/demo.json", lambda route: pending.append(route))
    page.goto(base_url, wait_until="domcontentloaded")
    page.locator("#explore-changed-offer").click()
    assert pending
    pending[0].fulfill(status=200, content_type="application/json", body=json.dumps(catalog))
    expect(page.locator('[data-snapshot="B"]')).to_have_attribute("aria-selected", "true")
    expect(page.locator("#open-report")).to_have_attribute("href", "/data/B/report-owner.html")
    expect(page.locator("#report-content")).to_contain_text("fails")


def test_pending_catalog_uses_last_selected_snapshot_and_audience(unloaded_demo_page):
    page, base_url, catalog = unloaded_demo_page
    page.set_viewport_size({"width": 1440, "height": 960})
    pending = []
    page.route("**/data/demo.json", lambda route: pending.append(route))
    page.goto(base_url, wait_until="domcontentloaded")
    page.locator('[data-edition="buyer"]').click()
    expect(page.locator("#open-report")).to_be_hidden()
    page.locator('[data-snapshot="B"]').click()
    page.locator('[data-snapshot="C"]').click()
    page.locator('[data-role="marketing"]').click()
    tabs = page.locator("[data-role]")
    page.evaluate("document.fonts.ready")
    before = _control_boxes(tabs)
    expect(page.locator("#demo-feedback")).not_to_contain_text("local preview")
    assert len(pending) == 1
    pending[0].fulfill(status=200, content_type="application/json", body=json.dumps(catalog))
    expect(page.locator('[data-snapshot="C"]')).to_have_attribute("aria-selected", "true")
    expect(page.locator("#open-report")).to_have_attribute("href", "/data/C/report-marketing.html")
    expect(page.locator("#open-report")).to_be_visible()
    assert _control_boxes(tabs) == pytest.approx(before, abs=0.25)


def test_retry_keeps_focus_on_failure_and_recovers_queued_snapshot(unloaded_demo_page):
    page, base_url, catalog = unloaded_demo_page
    statuses = iter([503, 503, 200])

    def respond(route):
        status = next(statuses)
        route.fulfill(status=status, content_type="application/json", body=json.dumps(catalog) if status == 200 else "{}")

    page.route("**/data/demo.json", respond)
    page.goto(base_url)
    retry = page.locator("#retry-fixture")
    expect(retry).to_be_visible()
    snapshot = page.locator('[data-snapshot="B"]')
    snapshot.click()
    expect(page.locator("#demo-feedback")).not_to_contain_text("local preview")

    with page.expect_response(lambda response: response.url.endswith("/data/demo.json") and response.status == 503):
        retry.click()
    expect(retry).to_be_enabled()
    expect(retry).to_be_focused()
    retry.click()
    expect(retry).to_be_hidden()
    expect(snapshot).to_have_attribute("aria-selected", "true")
    expect(snapshot).to_be_focused()


@pytest.mark.parametrize("newer_intent", ["import", "snapshot"])
def test_late_file_read_cannot_replace_a_newer_choice(unloaded_demo_page, newer_intent):
    page, base_url, catalog = unloaded_demo_page
    page.add_init_script("""
        const readText = File.prototype.text;
        File.prototype.text = function () {
            if (this.name !== 'slow-review.json') return readText.call(this);
            return new Promise((resolve, reject) => {
                window.releaseReviewFile = async () => {
                    try { resolve(await readText.call(this)); }
                    catch (error) { reject(error); }
                };
            });
        };
    """)
    page.goto(base_url, wait_until="domcontentloaded")
    expect(page.locator("#download-bundle")).to_be_enabled()
    old = deepcopy(catalog["snapshots"][0]["bundle"])
    old["title"] = "Earlier local file"
    _select_bundle(page, old, "slow-review.json")
    page.wait_for_function("typeof window.releaseReviewFile === 'function'")

    if newer_intent == "import":
        current = _import_example(page, catalog)
        expected_name = "decision-recheck-imported.json"
    else:
        page.locator('[data-snapshot="C"]').click()
        expect(page.locator('[data-snapshot="C"]')).to_have_attribute("aria-selected", "true")
        current = next(item["bundle"] for item in catalog["snapshots"] if item["id"] == "C")
        expected_name = "decision-recheck-C.json"

    page.evaluate("async () => { await window.releaseReviewFile(); await new Promise(requestAnimationFrame); }")
    with page.expect_download() as saved:
        page.locator("#download-bundle").click()
    download = saved.value
    assert download.suggested_filename == expected_name
    with open(download.path(), encoding="utf-8") as stream:
        assert json.load(stream) == current


def test_recheck_that_changed_ninth_dependency_displays_the_task(unloaded_demo_page):
    page, base_url, catalog = unloaded_demo_page
    page.goto(base_url)
    bundle = deepcopy(catalog["snapshots"][2]["bundle"])
    unchanged = [{"source_id": f"source-{index}", "kind": "unchanged", "affected_ids": []} for index in range(1, 9)]
    bundle["changes"] = [
        *unchanged,
        {"source_id": "attempt:export", "kind": "changed", "affected_ids": ["decision-owner-alignment"]},
    ]
    _select_bundle(page, bundle)
    change_note = page.locator(".change-note")
    summary = change_note.locator("summary")
    expect(summary).to_contain_text("1 changed dependency record")
    summary.click()
    expect(change_note).to_contain_text("attempt:export")
    for entry in unchanged:
        expect(change_note).to_contain_text(entry["source_id"])


@pytest.mark.parametrize("demo_page", [320, 1440], indirect=True)
def test_turkish_page_translates_every_recorded_sentence(demo_page):
    page, base_url, _ = demo_page
    page.get_by_role("link", name="Türkçe").click()
    expect(page).to_have_url(base_url.rstrip("/") + "/tr/")
    expect(page.locator("html")).to_have_attribute("lang", "tr")
    expect(page.locator("#download-bundle")).to_be_enabled()
    catalog = page.request.get(base_url.rstrip("/") + "/data/demo.json").json()
    sentences = set()
    for snapshot in catalog["snapshots"]:
        bundle = snapshot["bundle"]
        sentences.update(bundle["warnings"])
        for record in bundle["tasks"] + bundle["findings"] + bundle["decisions"]:
            sentences.update(record.get(key) for key in ("title", "summary", "suggestion", "next_step"))
    sentences = sorted(filter(None, sentences))
    assert page.evaluate("list => list.filter(text => recordedExample(text) === text)", sentences) == []
    for snapshot in ("Paket değişti", "Metin düzeltildi", "Alt bilgi denemesi", "İlk teklif"):
        page.get_by_role("tab", name=snapshot).click()
        for role in ("Alıcı / kullanıcı", "Pazarlama / destek", "Ürün sahibi"):
            page.get_by_role("tab", name=role).click()
            shown = page.locator("#report-content").inner_text()
            assert [text for text in sentences if text in shown] == []
            # Quoted source text stays in the language it was recorded in.
            own = re.sub(r"“[^”]*”", "", shown)
            assert not re.search(r"\b(the|was|requirement|decision|meets|fails)\b", own, re.I), own
    assert page.evaluate("document.documentElement.scrollWidth") == page.viewport_size["width"]


@pytest.mark.parametrize("demo_page", [1280], indirect=True)
def test_turkish_page_leaves_an_imported_bundle_as_written(demo_page):
    page, base_url, _ = demo_page
    page.goto(base_url.rstrip("/") + "/tr/")
    expect(page.locator("#download-bundle")).to_be_enabled()
    catalog = page.request.get(base_url.rstrip("/") + "/data/demo.json").json()
    bundle = deepcopy(catalog["snapshots"][1]["bundle"])
    _select_bundle(page, bundle)
    expect(page.locator("#evidence-mode")).to_have_text("İçe aktarılan kayıt")
    title = next(item["title"] for item in bundle["decisions"] if item["audience"] == "owner")
    expect(page.locator("#report-content h3")).to_have_text(title)
    page.locator("#bundle-file").set_input_files({"name": "x.json", "mimeType": "application/json", "buffer": b"{"})
    expect(page.locator("#import-feedback")).to_have_text("Paket açılamadı. Dosya geçerli bir JSON değil.")
