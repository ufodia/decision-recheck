"""Inspect a brief's local configuration without capturing evidence."""
from pathlib import Path

from .models import claim_compares_itself, load_brief
from .policy import PolicyError, check_action, check_url


def _check_destination(url, path, permissions, errors):
    if url is not None:
        try:
            check_url(url, permissions, resolve=False)
        except PolicyError as error:
            errors.append(f"{path}: {error}")


def check_brief(path: Path) -> tuple[list[str], list[str]]:
    """Return static errors and coverage warnings for one local brief."""
    try:
        brief = load_brief(path)
    except (ValueError, OverflowError) as error:
        return [str(error)], []

    errors = []
    warnings = []
    permissions = brief["permissions"]
    sources = {source["id"]: source for source in brief["sources"]}
    if not sources:
        warnings.append("sources: No source was declared. Capture will have partial coverage.")
    for index, source in enumerate(brief["sources"]):
        _check_destination(source.get("url"), f"sources[{index}].url", permissions, errors)

    references = (
        ("requirements", (("source_id", "field"),)),
        ("claims", (("source_id", "field"), ("actual_source_id", "actual_field"))),
    )
    for collection, fields in references:
        for index, record in enumerate(brief[collection]):
            for source_key, field_key in fields:
                source_id = record[source_key]
                mapped = sources[source_id].get("fields")
                if mapped and record[field_key] not in mapped:
                    errors.append(
                        f"{collection}[{index}].{field_key}: {record[field_key]!r} "
                        f"is not in the selected fields for source {source_id!r}."
                    )

    for index, claim in enumerate(brief["claims"]):
        if claim_compares_itself(brief, claim):
            warnings.append(
                f"claims[{index}].actual_field: This comparison points back to "
                f"{claim['source_id']}.{claim['field']}. Select a distinct product reference."
            )

    for index, task in enumerate(brief["tasks"]):
        if task.get("method") == "fixture":
            continue
        location = f"tasks[{index}]"
        _check_destination(task["url"], f"{location}.url", permissions, errors)
        steps = task.get("steps", [])
        for step_index, step in enumerate(steps):
            try:
                check_action(step["action"], permissions)
            except PolicyError as error:
                errors.append(f"{location}.steps[{step_index}].action: {error}")
        if not any(step["action"] == "assert_text" for step in steps):
            warnings.append(f"{location}.steps: No text assertion was declared. This task cannot establish a pass.")
    return errors, warnings
