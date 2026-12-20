---
name: decision-recheck
description: Review SaaS plan promises and observed tasks against explicit user requirements, producing evidence-linked owner, buyer, and marketing/support reports with the Decision Recheck local runner. Use for a bounded product review or a recheck after an offer or source changes.
---

# Decision Recheck

## Set up the runner

This skill can be installed separately from the runner. If `decision-recheck check-brief --help` works, use that CLI. Otherwise, use a current Decision Recheck checkout or clone [ufodia/decision-recheck](https://github.com/ufodia/decision-recheck) into a workspace location. With Python 3.12 and uv available, run `uv sync --locked --project "<runner-checkout>"`. From the case workspace, run the commands below as `uv run --locked --project "<runner-checkout>" decision-recheck …` so the case paths stay relative to that workspace. Replace the placeholder with the actual checkout path.

Use `docs/usage.md` in the runner checkout for field mappings, browser setup, and recovery, or open the [usage guide](https://github.com/ufodia/decision-recheck/blob/main/docs/usage.md) when you only have the CLI. Try `decision-recheck demo --output runs/demo` and open `runs/demo/index.html` to learn the three views without a browser installation or model key. Label the fixture as fictional.

## Prepare the case

Capture the allowed scope, selected plan and locale, currency, billing period and tax basis, and the buyer's budget. Mark each supplied requirement as required or optional. Keep an inferred condition provisional until the operator accepts it as a hard constraint.

Create an editable fictional brief with `decision-recheck init --output brief.json`. Replace sample sources, requirements, claims, and permissions with the actual case. Map each criterion to a named field and an expected value of the same type. Compare a budget with a numeric field on the same commercial basis. Link a requirement to a permitted browser task only when that task can establish part of the criterion. For a document-only case, remove the fixture tasks and their `task_id` links. Keep capture and action scope within the user's authorization.

For browser checks, inspect the authorized page in the intended rendered state before choosing selectors. Use a selector that identifies one meaningful target. Match the assertion to the claim. A help heading can establish that guidance is visible, while an export outcome requires evidence from the completed task.

Run `decision-recheck check-brief --brief brief.json` against the exact file intended for capture. Fix known mapping and permission errors and read the coverage warnings. This check reads only the brief. Page availability, selectors, and task outcomes remain unverified until collection.

For a claim, trace both field names back to what they select. If the product reference repeats the statement itself, map it to a separate plan term or leave the comparison unresolved. Inspect provenance even across different source IDs. [Independent outcome checks](https://github.com/magnus919/agent-skills/commit/ecbcca9f30f1e0c1c0d4fb77d1dfad420477e3c6) informed this check.

Use each key only once per object in a JSON brief. The runner rejects repeated keys before checking field mappings, including keys that decode from different escape spellings. This file-brief check draws on a CI check for tracked JSON files in Corey Haines's MIT-licensed Marketing Skills repository. [Pinned change](https://github.com/coreyhaines31/marketingskills/commit/0f97658bbadcb96a48346145bfc2a4f5c2419d60)

## Run and inspect

Execute `decision-recheck run --brief brief.json --output runs/baseline` in a new or empty output directory. The default run makes no model calls. Use `--live-model` only when provider use and sending scoped evidence are authorized. Read `docs/model-and-privacy.md` in the runner checkout or the [model and privacy guide](https://github.com/ufodia/decision-recheck/blob/main/docs/model-and-privacy.md) for the inputs sent and how to configure the provider. Stop the affected work at authentication, CAPTCHA, unauthorized actions, or exhausted limits and retain the partial result.

Validate with `decision-recheck validate --bundle runs/baseline`. Check the run status and warnings even after a successful exit, then inspect the cited artifact and decision or task result for each material claim. Bundle validation establishes stored evidence structure and integrity. Preserve the separate execution, support, freshness, fit, and review states. Report a blocked task as an unresolved observation.

## Recheck and report

After a relevant change, validate the baseline and use `check-brief` on the updated brief. Keep the same `case_id` and run `decision-recheck recheck --baseline runs/baseline --brief brief.json --output runs/recheck` into a separate directory. Validate the new bundle and inspect what was fetched or rerun. Preserve prior decisions and explain which dependencies changed and where evidence remains historical, blocked, or untested.

For each requested audience, lead with the decision and link the reported evidence or recheck needed to make it.

- **Owner** — Give the highest-impact discrepancies first. Identify the affected plan, source, or task and specify what to reproduce and what result would verify the fix. A buyer preference can be unmet even when the product works as described.
- **Buyer** — Show which required criteria pass, fail, or remain unresolved. Name the field, commercial term, or task result that would resolve each material unknown. Keep optional preferences separate when deciding whether a plan works for the buyer.
- **Marketing/support** — Identify the supplied statement and its product-side reference. Give a scoped correction only as far as the evidence supports it. Verify behavior before changing a factual claim. For unresolved comparisons, request the exact missing source or field before publishing a claim.

Treat model interpretations as proposals. Share or publish bundles only when authorized, after checking for private content. Keep credentials out of briefs and reports.
