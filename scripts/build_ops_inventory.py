#!/usr/bin/env python3
"""Build the public, read-only data inventory consumed by the /ops page."""
import argparse
import json
import os
import re
import statistics
from datetime import date, datetime, timezone, timedelta
from pathlib import Path
from urllib.error import URLError
from urllib.request import Request, urlopen
from urllib.parse import quote

import set_catalog
from build_set_page import SET_TAXONOMY

WORKFLOWS = ("discover-limited-sets.yml", "acquire-set-data-bundle.yml", "build-set-page.yml", "publish-card-metrics.yml", "expand-draft-environment.yml")
REPOSITORY = "sedward5/urzas-oculus"
UA = "UrzasOculus-OpsInventory/1.0"
BUILD_SET_PAGE_WORKFLOW = "https://github.com/sedward5/urzas-oculus/actions/workflows/build-set-page.yml?ref=main"


def read_json(path):
    try:
        return json.loads(path.read_text(encoding="utf-8"))
    except (OSError, ValueError):
        return {}


def read_front_matter(path):
    """Read simple scalar keys from a Hugo front matter block without a YAML dependency."""
    try:
        content = path.read_text(encoding="utf-8")
    except OSError:
        return {}
    match = re.match(r"^---\s*\n(.*?)\n---", content, re.S)
    if not match:
        return {}
    values = {}
    for key in ("content_status", "evidence_path", "source_url", "archetype_source", "archetype_review_status", "detection_review_status"):
        found = re.search(rf"""(?m)^{key}:\s*["']?([^"'\n]+)""", match.group(1))
        if found:
            values[key] = found.group(1).strip()
    return values

def workflow_history(repository=None, token=None):
    """Return workflow-run metadata only; no user, secret, or analytics payloads."""
    repository = repository or os.environ.get("GITHUB_REPOSITORY", REPOSITORY)
    token = token or os.environ.get("GITHUB_TOKEN")
    if not token:
        return []
    runs = []
    for workflow in WORKFLOWS:
        url = f"https://api.github.com/repos/{repository}/actions/workflows/{workflow}/runs?per_page=20"
        request = Request(url, headers={"Authorization": f"Bearer {token}",
            "Accept": "application/vnd.github+json", "X-GitHub-Api-Version": "2022-11-28",
            "User-Agent": UA})
        try:
            with urlopen(request, timeout=20) as response:
                payload = json.loads(response.read().decode("utf-8"))
            for run in payload.get("workflow_runs", []):
                started = run.get("run_started_at")
                completed = run.get("updated_at") if run.get("status") == "completed" else None
                duration_seconds = None
                if started and completed:
                    try:
                        duration_seconds = max(0, int((
                            datetime.fromisoformat(completed.replace("Z", "+00:00"))
                            - datetime.fromisoformat(started.replace("Z", "+00:00"))
                        ).total_seconds()))
                    except (TypeError, ValueError):
                        pass
                runs.append({"workflow": workflow, "name": run.get("name"),
                    "run_number": run.get("run_number"), "status": run.get("status"),
                    "conclusion": run.get("conclusion"), "created_at": run.get("created_at"),
                    "run_started_at": started, "updated_at": run.get("updated_at"),
                    "duration_seconds": duration_seconds, "html_url": run.get("html_url"),
                    "event": run.get("event")})
        except (OSError, URLError, ValueError) as error:
            runs.append({"workflow": workflow, "status": "unavailable", "note": str(error)[:200]})
    return sorted(runs, key=lambda item: item.get("created_at") or "", reverse=True)


def validated_archive_count(manifest):
    """Count only archives whose retained provenance records validation evidence."""
    archives = manifest.get("archives", {})
    return sum(
        1 for record in archives.values()
        if isinstance(record, dict)
        and record.get("sha256")
        and record.get("gzip_valid") is True
        and isinstance(record.get("bytes"), int)
        and record.get("bytes", 0) > 0
    )


def processed_data_status(event_root):
    """Validate the explicit processed-data manifest and each declared JSON artifact.

    Contract: processed/manifest.json contains an 'artifacts' array. Each item
    has a repository-relative-to-event-root 'path' and optional 'records'.
    Artifact paths may not escape the event directory. A manifest is the
    declaration of completeness; loose JSON files are not treated as products.
    """
    processed_root = event_root / "processed"
    manifest_path = processed_root / "manifest.json"
    if not manifest_path.is_file():
        return {"status": "not_generated", "artifacts": [], "artifact_count": 0,
                "invalid_artifacts": []}
    manifest = read_json(manifest_path)
    entries = manifest.get("artifacts")
    if not isinstance(entries, list) or not entries:
        return {"status": "invalid", "artifacts": [], "artifact_count": 0,
                "invalid_artifacts": ["processed/manifest.json: missing non-empty artifacts list"]}
    artifacts = []
    invalid = []
    base = event_root.resolve()
    for entry in entries:
        if not isinstance(entry, dict) or not isinstance(entry.get("path"), str):
            invalid.append("manifest entry missing path")
            continue
        relative = Path(entry["path"])
        if relative.is_absolute() or ".." in relative.parts:
            invalid.append(entry["path"] + ": unsafe path")
            continue
        path = (event_root / relative).resolve()
        if base not in path.parents:
            invalid.append(entry["path"] + ": path escapes event directory")
            continue
        if not path.is_file():
            invalid.append(entry["path"] + ": file missing")
            continue
        try:
            json.loads(path.read_text(encoding="utf-8"))
        except (OSError, ValueError):
            invalid.append(entry["path"] + ": invalid JSON")
            continue
        # Resolve both sides before computing the relative path. On macOS,
        # tempfile paths commonly enter through /var but resolve under /private/var.
        artifacts.append(str(path.relative_to(base)))
    return {"status": "available" if not invalid else "invalid",
            "artifacts": artifacts, "artifact_count": len(artifacts),
            "invalid_artifacts": invalid}


def event_manifests(root, code):
    """Read retained per-event acquisition manifests, independent of catalog health."""
    event_root = root / "website" / "static" / "data" / "17lands" / code
    found = {}
    if not event_root.is_dir():
        return found
    for path in sorted(event_root.glob("*/manifest.json")):
        manifest = read_json(path)
        event_type = manifest.get("event_type") or path.parent.name
        if event_type:
            found[event_type] = (path.parent, manifest)
    return found


def metrics_publication_status(root, code):
    """Describe canonical artifact publication separately from archive acquisition."""
    root = Path(root)
    artifact_path = root / "website/static/data/metrics" / code / "current.json"
    events = event_manifests(root, code)
    archive_count = sum(validated_archive_count(manifest) for _, manifest in events.values())
    archive_dates = [manifest.get("generated_at") for _, manifest in events.values()
                     if manifest.get("generated_at")]
    if not artifact_path.is_file():
        observed_status = "not_imported" if archive_count else "not_yet_eligible"
        return {
            "state": "missing" if archive_count else "not_yet_eligible",
            "artifact_status": "missing", "artifact_path": None,
            "predictive_status": "missing", "observed_status": observed_status,
            "archive_count": archive_count, "archive_manifest_dates": archive_dates,
            "next_action": ("Run the metrics publication workflow to import the retained public archives."
                            if archive_count else
                            "No compatible retained public archive is recorded; check the public catalog during the next data review."),
            "sample_coverage": {}
        }
    artifact = read_json(artifact_path)
    if artifact.get("schemaVersion") != 1 or artifact.get("artifactType") != "urzas-oculus-card-metrics":
        return {
            "state": "invalid", "artifact_status": "invalid",
            "artifact_path": str(artifact_path.relative_to(root)),
            "predictive_status": "unknown", "observed_status": "unknown",
            "archive_count": archive_count, "archive_manifest_dates": archive_dates,
            "next_action": "Investigate the canonical artifact schema validation failure.",
            "sample_coverage": {}
        }
    predictive = artifact.get("predictive") or {}
    observed = artifact.get("observed") or {}
    cards = artifact.get("cards") or []
    observed_cards = sum(1 for card in cards if card.get("observed") is not None)
    coverage = ((observed.get("manifest") or {}).get("coverage") or {}) if observed else {}
    generated = artifact.get("generatedAt")
    age_days = None
    try:
        generated_date = datetime.fromisoformat(generated.replace("Z", "+00:00"))
        age_days = (datetime.now(timezone.utc) - generated_date.astimezone(timezone.utc)).days
    except (AttributeError, TypeError, ValueError):
        pass
    observed_status = "available" if observed else ("not_imported" if archive_count else "not_yet_eligible")
    expected_cards = (artifact.get("set") or {}).get("cardCount") or len(cards)
    coverage_incomplete = bool(
        observed and (
            observed_cards < expected_cards or
            (coverage.get("metricsWithoutGIHSample") or 0) > 0 or
            (coverage.get("metricsWithoutDraftSample") or 0) > 0
        )
    )
    archive_age_days = []
    for value in archive_dates:
        try:
            source_date = datetime.fromisoformat(value.replace("Z", "+00:00"))
            archive_age_days.append((datetime.now(timezone.utc) - source_date.astimezone(timezone.utc)).days)
        except (AttributeError, TypeError, ValueError):
            archive_age_days.append(None)
    if age_days is not None and age_days > 30:
        state = "stale"
        next_action = "Review source archive freshness and rerun publication if the source snapshot should be refreshed."
    elif predictive and observed and coverage_incomplete:
        state = "partial"
        next_action = "Observed data is imported, but some cards or facets lack samples. Review the visible counts; do not infer a quality threshold."
    elif predictive and observed:
        state = "current"
        next_action = "Predictive and observed artifacts are present. Review sample counts before relying on any individual metric."
    elif predictive and archive_count:
        state = "partial"
        next_action = "Import the recorded public archives and publish the observed section."
    elif predictive:
        state = "not_yet_eligible"
        next_action = "Predictive data is available; no compatible observed public archive is currently recorded."
    else:
        state = "missing"
        next_action = "Generate and validate the missing predictive artifact."
    return {
        "state": state, "artifact_status": "available",
        "artifact_path": str(artifact_path.relative_to(root)),
        "generated_at": generated, "artifact_age_days": age_days,
        "predictive_status": "available" if predictive else "missing",
        "predictive_run_id": predictive.get("runID"),
        "predictive_model_version": predictive.get("modelVersion"),
        "predictive_cutoff": predictive.get("cutoff"),
        "observed_status": observed_status,
        "observed_snapshot_id": observed.get("snapshotID"),
        "observed_scope": observed.get("scope"),
        "observed_card_count": observed_cards, "expected_card_count": expected_cards,
        "archive_count": archive_count, "archive_manifest_dates": archive_dates,
        "archive_manifest_age_days": archive_age_days,
        "sample_coverage": coverage,
        "next_action": next_action
    }




METRICS_WORKFLOW = "https://github.com/sedward5/urzas-oculus/actions/workflows/publish-card-metrics.yml?ref=main"
ACQUISITION_WORKFLOW = "https://github.com/sedward5/urzas-oculus/actions/workflows/acquire-set-data-bundle.yml?ref=main"


def workflow_duration_estimates(runs):
    """Use successful completed Actions runs to estimate workflow wall-clock time."""
    grouped = {}
    for run in runs or []:
        workflow = run.get("workflow")
        seconds = run.get("duration_seconds")
        if workflow and run.get("conclusion") == "success" and isinstance(seconds, (int, float)) and seconds > 0:
            grouped.setdefault(workflow, []).append(int(seconds))
    estimates = {}
    for workflow, samples in grouped.items():
        estimates[workflow] = {
            "median_seconds": int(round(statistics.median(samples))),
            "min_seconds": min(samples), "max_seconds": max(samples),
            "sample_count": len(samples), "basis": "successful GitHub Actions runs",
        }
    return estimates


def lands_expectation(item):
    """Describe expected and verified Draft + Game archive availability."""
    released = item.get("released_at")
    try:
        release_day = date.fromisoformat(released)
    except (TypeError, ValueError):
        return {"status": "unknown", "note": "Release date is unavailable."}
    draft_day = release_day + timedelta(days=14)
    game_day = release_day + timedelta(days=21)
    today = datetime.now(timezone.utc).date()
    local_events = item.get("17lands") or []
    local_kinds = {kind for event in local_events for kind in (event.get("local_archive_kinds") or [])}
    local_acquisitions = [event.get("local_acquired_at") for event in local_events if event.get("local_acquired_at")]
    local_acquired_at = max(local_acquisitions) if local_acquisitions else None
    if {"draft", "game"}.issubset(local_kinds):
        return {"status": "acquired_both", "draft_expected_at": draft_day.isoformat(),
                "game_expected_at": game_day.isoformat(), "both_expected_at": game_day.isoformat(),
                "days_until_both_expected": (game_day - today).days,
                "days_after_both_expected": max(0, (today - game_day).days),
                "draft_probe_status": "acquired_and_validated", "game_probe_status": "acquired_and_validated",
                "last_checked_at": None, "local_acquired_at": local_acquired_at,
                "initial_analysis": bool(item.get("17lands_initial_analysis")),
                "note": "Both source archives are locally acquired with retained validation provenance."}
    if local_kinds:
        local_status = "acquired_partial"
    else:
        local_status = None
    candidates = item.get("17lands_candidates") or {}
    draft = candidates.get("draft") or {}
    game = candidates.get("game") or {}
    draft_status, game_status = draft.get("status"), game.get("status")
    checked = [value.get("checked_at") for value in (draft, game) if value.get("checked_at")]
    if local_status:
        status = local_status
    elif draft_status == "available" and game_status == "available":
        status = "verified_both_available"
    elif item.get("17lands_status") == "listed_unverified":
        status = "listed_but_not_probe_verified"
    elif item.get("17lands_status") == "partially_listed":
        status = "partially_listed"
    elif "available" in {draft_status, game_status}:
        status = "verified_partial"
    elif "probe_failed" in {draft_status, game_status} or "invalid_response" in {draft_status, game_status}:
        status = "probe_inconclusive"
    elif draft_status == "url_not_available" and game_status == "url_not_available":
        status = "not_available_after_expected_window" if today >= game_day else "awaiting_expected_publication"
    elif today < draft_day:
        status = "before_expected_window"
    elif today < game_day:
        status = "draft_expected_game_pending"
    else:
        status = "likely_available_unverified"
    return {
        "status": status, "draft_expected_at": draft_day.isoformat(),
        "game_expected_at": game_day.isoformat(), "both_expected_at": game_day.isoformat(),
        "days_until_both_expected": (game_day - today).days,
        "days_after_both_expected": max(0, (today - game_day).days),
        "draft_probe_status": draft_status or "not_checked",
        "game_probe_status": game_status or "not_checked",
        "last_checked_at": max(checked) if checked else None,
        "local_acquired_at": local_acquired_at,
        "initial_analysis": bool(item.get("17lands_initial_analysis")),
        "note": "17Lands guidance is approximate: Draft around day 14 and Game around day 21 after release.",
    }


def draft_environment_status(root, item, discovery_analysis=None):
    """Summarize reconciliation gaps and candidate codes without asserting membership."""
    code = item.get("code", "").upper()
    reconciliation_path = Path(root) / "website/static/data/reconciliation" / code / "current.json"
    if not reconciliation_path.is_file():
        return {"status": "awaiting_reconciliation", "analysis_present": False,
                "unmatched_count": 0, "ambiguous_count": 0, "candidate_set_codes": [],
                "confirmed_set_codes": [code], "note": "No 17Lands reconciliation report is published for this set."}
    reconciliation = read_json(reconciliation_path)
    summary = reconciliation.get("summary") or {}
    analysis = discovery_analysis or {}
    candidates = analysis.get("candidateSetCodes") or []
    covered_candidates = analysis.get("coveredCandidateSetCodes") or []
    manifest_path = Path(root) / "website/static/data/draft-environments" / code / "current.json"
    manifest = read_json(manifest_path) if manifest_path.is_file() else {}
    confirmed = [str(value).upper() for value in manifest.get("setCodes", [code])]
    unconfirmed = [candidate for candidate in candidates if candidate.get("code", "").upper() not in confirmed]
    raw_unmatched = int(summary.get("unmatchedCount", 0) or 0)
    raw_ambiguous = int(summary.get("ambiguousCount", 0) or 0)

    # The original reconciliation predates expanded environments. Count an
    # unmatched/ambiguous 17Lands name as resolved when the confirmed companion
    # manifest explicitly maps that exact name to an included Oracle identity.
    # Never infer membership from candidate discovery or from an unconfirmed set.
    def name_key(value):
        return " ".join(str(value or "").casefold().split())

    companion_names = set()
    membership = manifest.get("cardMembership") or {}
    for companion_code in confirmed:
        if companion_code == code:
            continue
        companion = membership.get(companion_code) or membership.get(companion_code.upper()) or {}
        companion_names.update(name_key(value) for value in companion.get("matchedCardNames", [])
                               if name_key(value))
    gap_rows = [row for row in reconciliation.get("records", [])
                if row.get("status") in {"unmatched", "ambiguous"}]
    resolved_rows = [row for row in gap_rows
                     if name_key(row.get("cardName")) in companion_names]
    resolved_unmatched = sum(1 for row in resolved_rows if row.get("status") == "unmatched")
    resolved_ambiguous = sum(1 for row in resolved_rows if row.get("status") == "ambiguous")
    # If older reconciliation artifacts omit records, retain the raw summary
    # rather than guessing how many names a manifest resolves.
    if not gap_rows:
        resolved_unmatched = resolved_ambiguous = 0
    unmatched = max(0, raw_unmatched - resolved_unmatched)
    ambiguous = max(0, raw_ambiguous - resolved_ambiguous)
    environment_resolved = resolved_unmatched + resolved_ambiguous
    if analysis.get("status") == "lookup_failed":
        status = "lookup_failed"
        note = "Scryfall candidate lookup failed. Retry discovery; unmatched names remain unresolved."
    elif not analysis.get("status") and (unmatched or ambiguous):
        status = "awaiting_candidate_discovery"
        note = "Reconciliation gaps are present, but the deterministic Scryfall candidate lookup has not run yet."
    elif unconfirmed:
        status = "review_required"
        note = "Same-release exact-name printings suggest companion codes. Confirm membership before expansion."
    elif manifest and len(confirmed) > 1:
        status = "confirmed_with_gaps" if unmatched or ambiguous else "confirmed"
        note = "Draft-environment membership is recorded in the provenance-backed manifest."
        if covered_candidates:
            note += " Other same-release candidates were excluded because their Oracle identities are already covered by confirmed companion sets; no additional expansion is indicated."
    elif unmatched or ambiguous:
        status = "unresolved_gaps"
        note = "Card-name gaps remain, but no unconfirmed same-release companion code was identified."
    else:
        status = "not_needed"
        note = "No unmatched or ambiguous card names remain; this set currently needs no environment expansion."
    return {
        "status": status, "analysis_present": True,
        "analysis_generated_at": reconciliation.get("generatedAt"),
        "metric_record_count": int(summary.get("metricRecordCount", 0) or 0),
        "identity_resolved_count": int(summary.get("identityResolvedCount", 0) or 0),
        "unmatched_count": unmatched, "ambiguous_count": ambiguous,
        "raw_unmatched_count": raw_unmatched, "raw_ambiguous_count": raw_ambiguous,
        "environment_resolved_count": environment_resolved,
        "candidate_discovery_status": analysis.get("status", "not_run"),
        "candidate_set_codes": candidates,
        "unconfirmed_candidate_set_codes": unconfirmed,
        "covered_candidate_set_codes": covered_candidates,
        "confirmed_set_codes": confirmed,
        "environment_manifest_present": bool(manifest),
        "environment_manifest_generated_at": manifest.get("generatedAt"),
        "note": note,
    }


def archetype_synergy_spec_status(root, code):
    """Validate executable per-archetype policies and their human review state."""
    path = Path(root) / "website" / "data" / "archetype-synergy" / f"{code.upper()}.json"
    if not path.is_file():
        return {"status": "missing", "review_status": "missing", "path": None,
                "archetype_count": 0, "note": "No deterministic archetype synergy policy exists."}
    spec = read_json(path)
    entries = spec.get("archetypes")
    names = [entry.get("name") for entry in entries if isinstance(entry, dict) and entry.get("name")] if isinstance(entries, list) else []
    contract = spec.get("evaluation_contract") or {}
    contract_fields = ("purpose", "positive_credit", "downside", "modality", "evidence", "missing_data", "scope")
    policy_contract = spec.get("policy_contract") or {}
    valid = (spec.get("schema_version") == 2 and spec.get("set_code", "").upper() == code.upper()
             and isinstance(entries, list) and bool(names) and len(names) == len(entries)
             and len(names) == len(set(names))
             and all(contract.get(field) for field in contract_fields)
             and policy_contract.get("engine") == "urzas-oculus-archetype-synergy-policy"
             and policy_contract.get("engine_version") in {"1.0.0", "1.1.0", "1.2.0"}
             and spec.get("policy_bundle_version") == "1.0.0"
             and policy_contract.get("watermark_policy", {}).get("scoring_effect") == 0
             and all(entry.get("strategy_basis") and entry.get("positive_enablers")
                     and entry.get("positive_payoffs") and entry.get("downside_and_constraints")
                     and entry.get("interaction") and entry.get("modality_rule")
                     and entry.get("archetype_id")
                     and entry.get("scoring_policy", {}).get("engine") == policy_contract.get("engine")
                     and bool(entry.get("scoring_policy", {}).get("signals"))
                     and entry.get("scoring_policy", {}).get("modal_policy", {}).get("aggregation") == "best_legal_mode_selection"
                     for entry in entries if isinstance(entry, dict)))
    if valid:
        try:
            try:
                from archetype_synergy_policy import validate_policy
            except ImportError:
                from scripts.archetype_synergy_policy import validate_policy
            valid = not validate_policy(spec)
        except ImportError:
            valid = False
    if not valid:
        return {"status": "invalid", "review_status": spec.get("review_status", "unknown"),
                "path": str(path.relative_to(Path(root))), "archetype_count": len(names),
                "note": "The deterministic synergy policy is incomplete or has an unsupported schema/selector."}
    review_status = spec.get("review_status", "needs_review")
    status = "reviewed" if review_status == "reviewed" else "needs_review"
    return {"status": status, "review_status": review_status,
            "path": str(path.relative_to(Path(root))), "archetype_count": len(names),
            "note": spec.get("status_note") or "Executable set-specific synergy policy is present."}


def recommended_next_step(item):
    """Return one honest, prioritized maintainer action for the set."""
    code = item.get("code", "").upper()
    acquisition = item.get("acquisition") or {}
    guide = item.get("wizards_guide") or {}
    page = item.get("archetype_page") or {}
    events = item.get("17lands") or []
    archive_count = sum(int(event.get("provenance_archive_count", 0) or 0) for event in events)

    if not acquisition.get("card_file_present"):
        return {"label": "Acquire source data", "detail": "Collect Scryfall cards, available 17Lands archives, and the official Wizards guide.",
                "url": ACQUISITION_WORKFLOW, "link_label": "Open acquisition workflow"}
    if guide.get("status") == "search_available":
        return {"label": "Find official prerelease guide", "detail": "Locate the Wizards article and rerun acquisition with its exact URL so Ops can retain source evidence.",
                "url": guide.get("url"), "link_label": "Search Wizards articles"}
    reviewed_content = item.get("reviewed_content") or {}
    synergy_spec = item.get("synergy_spec") or {}
    if synergy_spec.get("status") == "invalid":
        return {"label": "Fix synergy policy validation",
                "detail": synergy_spec.get("note") or "The reviewed policy does not pass the deterministic schema or selector checks.",
                "url": "/ops/", "link_label": "Inspect policy status"}
    if reviewed_content.get("status") != "reviewed":
        pending = []
        if reviewed_content.get("archetypes") != "reviewed":
            pending.append("archetype strategy and taxonomy review")
        if reviewed_content.get("detection_review") != "reviewed":
            pending.append("deterministic synergy detection review")
        return {"label": "Review archetype logic",
                "detail": "Still outstanding: " + ", ".join(pending) + ". Source provenance, curated card relationships, and 17Lands availability are tracked separately.",
                "url": "/ops/", "link_label": "Review set details"}
    if page.get("status") == "missing":
        return {"label": "Build set page", "detail": "Generate the archetype page and matching Card Explorer route from the acquired source catalog.",
                "url": BUILD_SET_PAGE_WORKFLOW, "link_label": "Run Build Set Page"}
    card_explorer = item.get("card_explorer")
    if card_explorer is not None and card_explorer.get("status") == "missing":
        return {"label": "Build Card Explorer route", "detail": "The archetype page exists, but the separate /cards route has not been generated. Run Build Set Page to create both routes.",
                "url": BUILD_SET_PAGE_WORKFLOW, "link_label": "Generate Card Explorer"}
    metrics = item.get("metrics_publication") or {}
    if (reviewed_content.get("status") == "reviewed"
            and metrics.get("predictive_status") == "available"
            and metrics.get("observed_status") == "not_yet_eligible"
            and not archive_count):
        return {"label": "Await 17Lands data",
                "detail": "Archetype and detection reviews are complete. No compatible public Draft + Game archive pair is recorded yet; this is an external data dependency, not unfinished review work.",
                "url": "https://www.17lands.com/public_datasets", "link_label": "Check 17Lands catalog"}
    if metrics.get("state") == "missing" and archive_count:
        return {"label": "Publish canonical card metrics", "detail": "Generate the predictive baseline and import retained public archives when a complete game/draft pair is available.",
                "url": METRICS_WORKFLOW, "link_label": "Open metrics workflow"}
    prediction = item.get("prediction") or {}
    if metrics.get("predictive_status") != "available" and not prediction.get("artifacts"):
        return {"label": "Generate predictive baseline", "detail": "No canonical predictive baseline is published for this set. Run the metrics publication workflow; observed metrics will be imported when a complete retained game/draft archive pair is available.",
                "url": METRICS_WORKFLOW, "link_label": "Open metrics workflow"}
    environment = item.get("draft_environment") or {}
    if environment.get("status") == "review_required":
        codes = ", ".join(candidate.get("code", "") for candidate in environment.get("unconfirmed_candidate_set_codes", []))
        return {"label": "Review companion set codes",
                "detail": f"Reconciliation suggests {codes}. Confirm draft-environment membership, then run the lightweight Scryfall + Predictive expansion; no 17Lands reprocessing is needed.",
                "url": "https://github.com/sedward5/urzas-oculus/actions/workflows/expand-draft-environment.yml?ref=main",
                "link_label": "Review and expand environment"}
    if environment.get("status") in {"lookup_failed", "awaiting_candidate_discovery"}:
        return {"label": "Retry companion-code discovery",
                "detail": "Scryfall candidate lookup failed during the last discovery run. Retry Discover before concluding that no companion set code exists.",
                "url": "https://github.com/sedward5/urzas-oculus/actions/workflows/discover-limited-sets.yml?ref=main",
                "link_label": "Retry discovery"}
    if environment.get("status") == "unresolved_gaps":
        return {"label": "Review unmatched 17Lands cards",
                "detail": f"{environment.get('unmatched_count', 0)} unmatched and {environment.get('ambiguous_count', 0)} ambiguous card names remain. No same-release companion code was identified.",
                "url": f"/data/reconciliation/{code}/current.json", "link_label": "Open reconciliation report"}
    if metrics.get("predictive_status") == "available" and metrics.get("state") in {"current", "partial", "stale", "not_yet_eligible"}:
        return {"label": "Review metric coverage", "detail": metrics.get("next_action") or "Check sample counts and source freshness before relying on individual ratings.",
                "url": "/", "link_label": "Review published metrics"}
    return {"label": "Review set status", "detail": "Source acquisition is present. Check the expanded sections for any remaining evidence or publication gaps.",
            "url": "/ops/", "link_label": "Review set details"}


def build_inventory(root, discovered=None, runs=None):
    root = Path(root)
    report = discovered if discovered is not None else set_catalog.discover(root)
    archetypes = read_json(root / "scripts" / "data" / "reviewed_archetypes.json").get("sets", {})
    reviewed_cards = read_json(root / "scripts" / "data" / "reviewed_cards.json").get("sets", {})
    for item in report.get("sets", []):
        code = item["code"].upper()
        set_root = root / "website" / "static" / "data" / "sets" / code
        manifest = read_json(set_root / "manifest.json")
        card_file = set_root / "scryfall" / f"{code.lower()}-cards.json"
        archetype = archetypes.get(code, {})
        page_path = root / "website" / "content" / "archetypes" / code.lower() / "_index.md"
        card_explorer_path = root / "website" / "content" / "cards" / f"{code.lower()}.md"
        page_meta = read_front_matter(page_path)
        archetype_review_status = (page_meta.get("archetype_review_status")
            or ("reviewed" if archetype or page_meta.get("content_status") == "reviewed" else "needs_review" if page_path.is_file() else "missing"))
        content_status = ("reviewed" if archetype_review_status == "reviewed" else
            page_meta.get("content_status", "preliminary") if page_path.is_file() else "missing")
        # Existence means the page is published with the repository; content maturity
        # remains a separate field so preliminary pages are not mistaken for missing.
        page_status = "published" if page_path.is_file() else "missing"
        evidence_path = page_meta.get("evidence_path")
        evidence = read_json(root / "website" / evidence_path) if evidence_path else {}
        if not evidence:
            evidence = read_json(set_root / "wizards" / "guide-evidence.json")
        evidence_images = evidence.get("overview_images") or []
        evidence_image = next((entry for entry in evidence_images if entry.get("url")), {})
        image = archetype.get("overview_image") or {}
        image_url = image.get("source_url") or evidence_image.get("url")
        guide = (archetype.get("source_url") or evidence.get("source_url")
                 or page_meta.get("source_url") or (manifest.get("wizards_guide") or {}).get("url"))
        scryfall_records = sum(
            int(entry.get("records", 0)) for entry in manifest.get("files", [])
            if "scryfall" in entry.get("path", "").lower() and entry.get("records") is not None
        )
        item["acquisition"] = {
            "status": manifest.get("status", {}).get("scryfall", "not_run"),
            "generated_at": manifest.get("generated_at"),
            "manifest_present": bool(manifest),
            "card_file_present": card_file.is_file(),
            "card_record_count": scryfall_records or None,
            "manifest_status": manifest.get("status", {})
        }
        synergy_spec = archetype_synergy_spec_status(root, code)
        item["synergy_spec"] = synergy_spec
        policy_review_status = synergy_spec.get("review_status")
        detection_review_status = (policy_review_status if policy_review_status not in {None, "missing"}
                                   else page_meta.get("detection_review_status", policy_review_status or "missing"))
        # Review completion is independent of source provenance, curated card examples,
        # builder implementation details, and 17Lands publication timing.
        item["reviewed_content"] = {
            "archetypes": archetype_review_status,
            "detection_review": detection_review_status,
            "card_relationships": "curated" if code in reviewed_cards else "not_curated",
            "builder_taxonomy": "present" if code in SET_TAXONOMY else "not_required_for_published_page",
            "synergy_spec": synergy_spec["status"],
            "status": "reviewed" if archetype_review_status == "reviewed" and detection_review_status == "reviewed" and synergy_spec["status"] == "reviewed" else "needs_review"
        }
        item["archetype_page"] = {
            "status": page_status,
            # Source provenance and review completion are separate dimensions.
            "content_status": content_status,
            "archetype_review_status": archetype_review_status,
            "detection_review_status": detection_review_status,
            "source": page_meta.get("archetype_source") or ("official_wizards_guide" if archetype else "not_recorded"),
            "url": f"/archetypes/{code.lower()}/" if page_path.is_file() else None
        }
        item["card_explorer"] = {
            "status": "published" if card_explorer_path.is_file() else "missing",
            "url": f"/cards/{code.lower()}/" if card_explorer_path.is_file() else None
        }
        item["archetype_image"] = {
            "status": "present" if image_url else "missing",
            "url": image_url,
            "review_status": image.get("review_status") or evidence.get("review_status")
        }
        guide_status = ("found_in_reviewed_catalog" if archetype.get("source_url") else
            "found_in_acquisition_evidence" if evidence.get("source_url") else
            "found_on_archetype_page" if page_meta.get("source_url") else "search_available")
        search_query = quote(f'site:magic.wizards.com/en/news/feature "{item["name"]}" "Prerelease Guide"')
        item["wizards_guide"] = {
            "status": guide_status,
            "url": guide or f"https://www.google.com/search?q={search_query}"
        }
        prediction_dir = root / "website" / "static" / "data" / "predictions" / code
        legacy_prediction_files = sorted(str(path.relative_to(root)) for path in prediction_dir.glob("*.json")) if prediction_dir.is_dir() else []
        metrics_status = metrics_publication_status(root, code)
        canonical_prediction = (metrics_status.get("artifact_path")
            if metrics_status.get("predictive_status") == "available" else None)
        prediction_files = ([canonical_prediction] if canonical_prediction else []) + legacy_prediction_files
        item["prediction"] = {
            "status": "available" if prediction_files else "not_generated",
            "artifacts": prediction_files,
            "source": "canonical_metrics" if canonical_prediction else ("legacy_prediction" if legacy_prediction_files else None)
        }
        item["metrics_publication"] = metrics_status
        item["draft_environment"] = draft_environment_status(
            root, item, (report.get("draft_environment_analysis") or {}).get(code)
        )

        # Merge public discovery with retained event manifests. The public
        # listing is optional and may be unavailable long after acquisition.
        discovered_events = {event["event_type"]: event for event in item.get("17lands", [])}
        retained_events = event_manifests(root, code)
        merged_events = []
        for event_type in sorted(set(discovered_events) | set(retained_events)):
            event = dict(discovered_events.get(event_type, {}))
            event_root, event_manifest = retained_events.get(event_type, (None, {}))
            event["event_type"] = event_type
            event["archives"] = event.get("archives") or event_manifest.get("archives", {})
            event["provenance_archive_count"] = validated_archive_count(event_manifest)
            event["local_archives"] = event_manifest.get("archives", {})
            event["local_archive_kinds"] = sorted(event["local_archives"])
            event["local_raw_archive_count"] = (
                len(list(event_root.glob("*.csv.gz"))) if event_root and event_root.is_dir() else 0
            )
            event["processed_data"] = (
                processed_data_status(event_root) if event_root
                else {"status": "not_generated", "artifacts": [], "artifact_count": 0,
                      "invalid_artifacts": []}
            )
            event["local_acquired_at"] = event_manifest.get("generated_at")
            raw_date = (event.get("last_updated") or "")[:10]
            try:
                updated = date.fromisoformat(raw_date)
                event["last_updated_date"] = updated.isoformat()
                event["days_since_update"] = (datetime.now(timezone.utc).date() - updated).days
            except ValueError:
                event["last_updated_date"] = None
                event["days_since_update"] = None
            acquired_at = event.get("local_acquired_at")
            acquired_date = acquired_at[:10] if acquired_at else None
            source_is_newer = bool(event["last_updated_date"] and acquired_date
                and event["last_updated_date"] > acquired_date)
            has_source_listing = bool(event.get("archives"))
            refresh_recommended = bool(has_source_listing and (not acquired_at or source_is_newer))
            event["refresh_recommended"] = refresh_recommended
            event["refresh_reason"] = (
                "source listing is newer than the local acquisition" if source_is_newer else
                "no retained acquisition manifest" if has_source_listing and not acquired_at else
                "source listing unavailable; retained provenance preserved" if not has_source_listing and event_manifest else
                "source listing unavailable" if report.get("source_status", {}).get("17lands", {}).get("status") == "unavailable" else
                "local acquisition appears current" if acquired_at else "no source listing or acquisition manifest"
            )
            merged_events.append(event)
        item["17lands"] = merged_events
        item["17lands_expectation"] = lands_expectation(item)
        item["next_step"] = recommended_next_step(item)
        if merged_events:
            statuses = [event["processed_data"]["status"] for event in merged_events]
            processed_status = ("available" if "available" in statuses else
                "invalid" if "invalid" in statuses else "not_generated")
        else:
            processed_status = "not_checked" if report.get("source_status", {}).get("17lands", {}).get("status") == "unavailable" else "not_listed"
        item["processed_data"] = {
            "status": processed_status,
            "artifact_count": sum(event["processed_data"]["artifact_count"] for event in merged_events),
            "artifacts": [
                f"{code}/{event['event_type']}/{artifact}"
                for event in merged_events for artifact in event["processed_data"]["artifacts"]
            ]
        }
        # Keep catalog health separate from retained acquisition evidence.
        if retained_events and not discovered_events:
            item["17lands_status"] = "catalog_unavailable_acquisition_retained" if report.get("source_status", {}).get("17lands", {}).get("status") == "unavailable" else "acquisition_manifest_present"
    report["schema_version"] = 4
    # Discovery time describes the source catalog, not this enriched inventory.
    # Keep both timestamps so Ops never presents an old discovery time as a stale refresh.
    report["discovery_generated_at"] = report.get("generated_at")
    report["generated_at"] = datetime.now(timezone.utc).isoformat()
    report["workflow_runs"] = runs if runs is not None else workflow_history()
    report["workflow_estimates"] = workflow_duration_estimates(report["workflow_runs"])
    report["workflow_urls"] = {
        "discovery": "https://github.com/sedward5/urzas-oculus/actions/workflows/discover-limited-sets.yml",
        "acquisition": "https://github.com/sedward5/urzas-oculus/actions/workflows/acquire-set-data-bundle.yml",
        "build_set_page": BUILD_SET_PAGE_WORKFLOW,
        "metrics_publication": "https://github.com/sedward5/urzas-oculus/actions/workflows/publish-card-metrics.yml",
        "draft_environment": "https://github.com/sedward5/urzas-oculus/actions/workflows/expand-draft-environment.yml"
    }
    return report



def write_inventory(path, report):
    """Write a standards-compliant JSON inventory with a real final newline."""
    path = Path(path)
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(json.dumps(report, indent=2, ensure_ascii=False) + "\n", encoding="utf-8")

def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--root", type=Path, default=Path(__file__).resolve().parents[1])
    parser.add_argument("--output", type=Path, default=Path("website/static/data/ops/limited-sets.json"))
    parser.add_argument("--discovery", type=Path, help="Reuse a report produced by set_catalog.py discover")
    args = parser.parse_args()
    discovered = read_json(args.discovery) if args.discovery else None
    report = build_inventory(args.root, discovered=discovered)
    write_inventory(args.output, report)
    print(f"Published operations inventory for {len(report.get('sets', []))} Limited sets.")


if __name__ == "__main__":
    main()
