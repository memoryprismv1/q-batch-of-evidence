"""Small deterministic evaluator for evidence-linked PR action states.

This evaluates curated event records. It does not classify raw GitHub prose.
"""
from __future__ import annotations

from typing import Any


def _verification_supports_action(
    event: dict[str, Any], action: dict[str, Any], case: dict[str, Any]
) -> bool:
    if event.get("evidence_for_artifact_id") != action.get("artifact_id"):
        return False
    if event.get("event_type") == "ci_verification":
        # A green run on an older/different head cannot verify the current PR revision.
        return bool(
            event.get("verified_head_sha")
            and case.get("current_head_sha")
            and event["verified_head_sha"] == case["current_head_sha"]
        )
    return True


def evaluate_obligation(case: dict[str, Any], obligation_id: str) -> dict[str, Any]:
    """Derive obligation state using explicit target/evidence links only."""
    events = [
        event for event in case.get("events", [])
        if event.get("target_id") == obligation_id
    ]
    events.sort(key=lambda event: (event.get("timestamp", ""), event.get("event_id", "")))

    deferred_index = None
    reopened_index = None
    commitments: list[str] = []
    actions: list[tuple[int, dict[str, Any]]] = []
    verifications: list[dict[str, Any]] = []

    for index, event in enumerate(events):
        kind = event.get("event_type")
        if kind == "commitment_made":
            commitments.append(event["event_id"])
        elif kind == "obligation_deferred":
            deferred_index = index
        elif kind == "obligation_reopened":
            reopened_index = index
        elif kind in {"action_committed", "fix_committed"}:
            actions.append((index, event))
        elif kind in {"verification", "manual_verification", "ci_verification"}:
            verifications.append(event)

    # A deferral remains in force until explicitly reopened or followed by
    # a new action on that same obligation. A nearby comment is never enough.
    action_after_deferral = any(
        deferred_index is not None and index > deferred_index
        for index, _ in actions
    )
    reopened_after_deferral = (
        deferred_index is not None and reopened_index is not None
        and reopened_index > deferred_index
    )
    if deferred_index is not None and not action_after_deferral and not reopened_after_deferral:
        status = "deferred"
    elif actions:
        verified_actions = [
            action for _, action in actions
            if any(_verification_supports_action(event, action, case) for event in verifications)
        ]
        status = "verified" if verified_actions else "committed_unverified"
    elif commitments:
        status = "committed_not_executed"
    else:
        status = "open"

    return {
        "obligation_id": obligation_id,
        "status": status,
        "commitment_event_ids": commitments,
        "action_artifact_ids": [action.get("artifact_id") for _, action in actions],
        "verification_event_ids": [event["event_id"] for event in verifications],
        "deferred_event_id": events[deferred_index]["event_id"] if deferred_index is not None else None,
        "reopened_event_id": events[reopened_index]["event_id"] if reopened_index is not None else None,
        "evidence_event_ids": [event["event_id"] for event in events],
    }


def evaluate_review_freshness(case: dict[str, Any]) -> list[dict[str, str]]:
    """Compare approval SHAs with the current PR head; do not infer dismissal."""
    current_head = case.get("current_head_sha")
    results = []
    for event in case.get("events", []):
        if event.get("event_type") != "review_approved":
            continue
        reviewed_sha = event.get("reviewed_head_sha")
        if not current_head or not reviewed_sha:
            status = "freshness_unknown"
        elif reviewed_sha == current_head:
            status = "matches_current_head"
        else:
            status = "revision_mismatch_requires_revalidation"
        results.append({
            "event_id": event["event_id"],
            "reviewed_head_sha": reviewed_sha or "",
            "current_head_sha": current_head or "",
            "status": status,
        })
    return results


def evaluate_case(case: dict[str, Any]) -> dict[str, Any]:
    obligations = [
        evaluate_obligation(case, obligation_id)
        for obligation_id in case.get("obligation_ids", [])
    ]
    return {
        "case_id": case["case_id"],
        "obligations": obligations,
        "review_freshness": evaluate_review_freshness(case),
    }
