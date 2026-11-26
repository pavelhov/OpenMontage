"""Checkpoint writer/reader for pipeline state persistence.

Each stage writes a checkpoint after completion. The orchestrator uses
checkpoints to resume pipelines and to present state at human checkpoints.
"""

from __future__ import annotations

import hashlib
import json
from functools import lru_cache
from datetime import datetime, timezone
from pathlib import Path
from typing import Any, Optional

import jsonschema

from schemas.artifacts import ARTIFACT_NAMES, validate_artifact

# All known stages across all pipelines (used only for artifact name lookup).
ALL_KNOWN_STAGES = frozenset([
    "research", "proposal", "idea", "script", "scene_plan",
    "assets", "edit", "compose", "publish",
])

# Backward-compatible alias — existing code / tests that import STAGES still work.
# New code should use get_pipeline_stages(pipeline_type) instead.
STAGES = ["research", "proposal", "idea", "script", "scene_plan",
          "assets", "edit", "compose", "publish"]

CANONICAL_STAGE_ARTIFACTS = {
    "research": "research_brief",
    "proposal": "proposal_packet",
    "idea": "brief",
    "script": "script",
    "scene_plan": "scene_plan",
    "assets": "asset_manifest",
    "edit": "edit_decisions",
    "compose": "render_report",
    "publish": "publish_log",
}

# Additional artifacts that may be produced alongside canonical ones.
# These are not stage-defining but are required by governance contracts.
SUPPLEMENTARY_ARTIFACTS = {
    "source_media_review",  # Required before first planning stage when user media exists
    "final_review",         # Required by compose stage before presenting to user
    "video_analysis_brief", # Reference-video grounding artifact carried alongside stages
}


def get_pipeline_stages(pipeline_type: str | None) -> list[str]:
    """Return the ordered stage list for a specific pipeline.

    Falls back to STAGES (deterministic canonical order) when pipeline_type
    is not provided or the manifest cannot be loaded.

    Previous versions used a set intersection here, which produced
    nondeterministic ordering. The fallback now uses a stable list.
    """
    if pipeline_type is None:
        # Deterministic canonical fallback — sorted to ensure stable ordering
        import logging
        logging.getLogger(__name__).warning(
            "get_pipeline_stages called without pipeline_type — "
            "using canonical fallback order. Pass pipeline_type for correctness."
        )
        return list(STAGES)

    try:
        from lib.pipeline_loader import load_pipeline_readonly, get_stage_order
        manifest = load_pipeline_readonly(pipeline_type)
        return get_stage_order(manifest)
    except (FileNotFoundError, Exception):
        # Graceful fallback: return all known stages in canonical order
        return list(STAGES)

CHECKPOINT_SCHEMA_PATH = (
    Path(__file__).resolve().parent.parent
    / "schemas"
    / "checkpoints"
    / "checkpoint.schema.json"
)

# Canonical project root. Checkpoints, artifacts, and the project marker all
# live under PROJECTS_DIR/<project_id>/ — this is the location the Backlot
# board watches. Callers may still pass a different pipeline_dir (tests do),
# but production runs should use the default.
from lib.paths import PROJECTS_DIR  # noqa: E402  (single source of truth)

PROJECT_MARKER_FILENAME = "project.json"
HISTORY_DIRNAME = "history"


class CheckpointValidationError(ValueError):
    """Raised when a checkpoint or its canonical artifacts are invalid."""


def _validate_style_playbook(style_playbook: str | None) -> None:
    """Fail closed when a checkpoint names a visual identity that cannot load."""

    if style_playbook is None:
        return
    try:
        from styles.playbook_loader import list_playbooks, load_playbook

        load_playbook(style_playbook)
    except Exception as exc:
        try:
            available = list_playbooks()
        except Exception:
            available = []
        raise CheckpointValidationError(
            f"Unknown or invalid style_playbook {style_playbook!r}. "
            f"Available playbooks: {available}. Underlying error: {exc}"
        ) from exc


def _validate_artifact_style_playbooks(artifacts: dict[str, Any]) -> None:
    """Validate optional playbook references before writing new checkpoints."""

    references: list[tuple[str, str | None]] = []
    proposal = artifacts.get("proposal_packet")
    if isinstance(proposal, dict):
        production_plan = proposal.get("production_plan")
        if isinstance(production_plan, dict):
            references.append(
                (
                    "proposal_packet.production_plan.playbook",
                    production_plan.get("playbook"),
                )
            )

    scene_plan = artifacts.get("scene_plan")
    if isinstance(scene_plan, dict):
        references.append(
            ("scene_plan.style_playbook", scene_plan.get("style_playbook"))
        )

    for location, playbook_name in references:
        if playbook_name is None:
            continue
        try:
            _validate_style_playbook(playbook_name)
        except CheckpointValidationError as exc:
            raise CheckpointValidationError(
                f"Invalid playbook reference at {location}: {exc}"
            ) from exc


@lru_cache(maxsize=1)
def _load_checkpoint_schema() -> dict[str, Any]:
    with open(CHECKPOINT_SCHEMA_PATH, encoding="utf-8") as f:
        return json.load(f)


def _validate_artifacts_for_stage(
    stage: str,
    status: str,
    artifacts: dict[str, Any],
    pipeline_type: str | None = None,
    metadata: Any = None,
    *,
    policy_proposal: bool = False,
) -> None:
    # Valid stages come from the pipeline manifest (get_pipeline_stages), which
    # can declare stages beyond the 9 canonical ones (e.g. character-animation's
    # `character_design`/`rig_plan`, screen-demo's `real_capture`). Those have no
    # canonical artifact, so look it up defensively — a missing entry means the
    # stage simply has no required artifact, not a crash.
    required_artifact = CANONICAL_STAGE_ARTIFACTS.get(stage)
    if pipeline_type == "provider-qualification":
        required_artifact = {
            "prepare": "provider_qualification_packet",
            "generate": "provider_qualification_report",
        }.get(stage)
    if (
        required_artifact is not None
        and status in {"completed", "awaiting_human"}
        and required_artifact not in artifacts
        and not (stage in {"research", "proposal"} and isinstance(metadata, dict)
                 and _supplied_basis_shape_error(metadata.get("supplied_basis")) is None)
    ):
        raise CheckpointValidationError(
            f"Stage {stage!r} with status {status!r} must include "
            f"canonical artifact {required_artifact!r}"
        )

    # A generic proposal can omit its runtime while awaiting a human. A
    # policy-approved proposal retains the original human decision and must
    # still name a runtime. Packet-less supplied proposals were handled above.
    if stage == "proposal" and status == "completed" and "proposal_packet" in artifacts:
        proposal = artifacts["proposal_packet"]
        approval = proposal.get("approval") if isinstance(proposal, dict) else None
        approval_status = approval.get("status") if isinstance(approval, dict) else None
        if approval_status == "pending" and policy_proposal:
            plan = proposal.get("production_plan")
            if not isinstance(plan, dict) or "render_runtime" not in plan:
                raise CheckpointValidationError(
                    "A policy-approved proposal checkpoint must lock render_runtime"
                )
        elif approval_status not in {"approved", "approved_with_changes"}:
            raise CheckpointValidationError(
                "A completed proposal checkpoint must include a proposal_packet "
                "with approval.status 'approved' or 'approved_with_changes'"
            )

    for artifact_name, artifact_data in artifacts.items():
        if artifact_name not in ARTIFACT_NAMES:
            continue
        if not isinstance(artifact_data, dict):
            raise CheckpointValidationError(
                f"Artifact {artifact_name!r} must be a JSON object matching its schema"
            )
        try:
            validate_artifact(artifact_name, artifact_data)
        except Exception as exc:
            raise CheckpointValidationError(
                f"Artifact {artifact_name!r} failed schema validation: {exc}"
            ) from exc


def validate_checkpoint(checkpoint: dict[str, Any]) -> None:
    """Validate checkpoint structure and canonical artifact payloads.

    Uses pipeline_type (if present) to resolve the valid stage list.
    Falls back to ALL_KNOWN_STAGES when pipeline_type is absent.
    """
    stage = checkpoint.get("stage")
    status = checkpoint.get("status")
    artifacts = checkpoint.get("artifacts")
    pipeline_type = checkpoint.get("pipeline_type")
    metadata = checkpoint.get("metadata")
    review = checkpoint.get("review")

    valid_stages = (
        set(get_pipeline_stages(pipeline_type)) if pipeline_type
        else ALL_KNOWN_STAGES
    )

    if not isinstance(stage, str) or stage not in valid_stages:
        raise CheckpointValidationError(
            f"Invalid stage: {stage!r} for pipeline {pipeline_type!r}. "
            f"Valid stages: {sorted(valid_stages)}"
        )
    if not isinstance(status, str):
        raise CheckpointValidationError(f"Invalid status: {status!r}")
    if not isinstance(artifacts, dict):
        raise CheckpointValidationError("Checkpoint artifacts must be a dictionary")

    # The schema verifies these bindings' structure. The writer and
    # prerequisite checks separately revalidate retained policy authority.
    policy_proposal = (
        checkpoint.get("human_approved") is False
        and isinstance(metadata, dict)
        and "approval_basis" in metadata
        and isinstance(review, dict)
        and "preauth" in review
    )
    _validate_artifacts_for_stage(
        stage, status, artifacts, pipeline_type, metadata, policy_proposal=policy_proposal,
    )

    try:
        jsonschema.validate(instance=checkpoint, schema=_load_checkpoint_schema())
    except jsonschema.ValidationError as exc:
        raise CheckpointValidationError(f"Checkpoint failed schema validation: {exc.message}") from exc


def _checkpoint_path(pipeline_dir: Path, project_id: str, stage: str) -> Path:
    return pipeline_dir / project_id / f"checkpoint_{stage}.json"


SUPPLIED_BASIS_KINDS = frozenset({"supplied_script_scenes", "chosen_premise"})


def _supplied_basis_shape_error(basis: Any) -> str | None:
    """Structural check for a research stage grounded in user-supplied material."""
    if not isinstance(basis, dict) or set(basis) != {"kind", "artifacts"}:
        return "supplied basis must be {kind, artifacts}"
    if not isinstance(basis["kind"], str) or basis["kind"] not in SUPPLIED_BASIS_KINDS:
        return f"supplied basis kind must be one of {sorted(SUPPLIED_BASIS_KINDS)}"
    items = basis["artifacts"]
    if not isinstance(items, list) or not items or not all(
        isinstance(item, dict) and set(item) == {"path", "sha256"}
        and isinstance(item["path"], str) and item["path"]
        and isinstance(item["sha256"], str) and len(item["sha256"]) == 64
        for item in items
    ):
        return "supplied basis artifacts must be non-empty [{path, sha256}]"
    return None


def _validate_supplied_basis(project_root: Path, basis: Any) -> None:
    """Bind a supplied script/scenes or chosen premise to current project bytes.

    The research stage then records what the user supplied instead of a
    fabricated research brief. Changed or missing bytes invalidate the basis.
    """
    error = _supplied_basis_shape_error(basis)
    if error is not None:
        raise CheckpointValidationError(error)
    root = Path(project_root).resolve()
    for item in basis["artifacts"]:
        path = (root / item["path"]).resolve()
        if not path.is_relative_to(root) or not path.is_file():
            raise CheckpointValidationError(
                f"supplied basis file {item['path']!r} must exist inside the project"
            )
        data = path.read_bytes()
        if hashlib.sha256(data).hexdigest() != item["sha256"]:
            raise CheckpointValidationError(f"supplied basis file {item['path']!r} changed")
        if basis["kind"] == "supplied_script_scenes":
            name = path.stem
            if path.suffix != ".json" or name not in {"script", "scene_plan"}:
                raise CheckpointValidationError(
                    "supplied basis script/scenes must be script.json or scene_plan.json"
                )
            try:
                validate_artifact(name, json.loads(data))
            except Exception as exc:
                raise CheckpointValidationError(
                    f"supplied basis {name!r} failed schema validation: {exc}"
                ) from exc


def init_project(
    project_id: str,
    *,
    title: str,
    pipeline_type: str,
    pipeline_dir: Optional[Path] = None,
    style_playbook: Optional[str] = None,
    governance: str | None = None,
    story_revision: str | None = None,
    series: Optional[str] = None,
) -> Path:
    """Initialize a project workspace with the canonical layout + marker file.

    Creates projects/<project_id>/ with the standard subdirectories and writes
    project.json — the marker the Backlot board uses to render a project's
    identity and stage rail before the first checkpoint exists.

    ``series`` optionally groups several projects (episodes of one show) into
    a single section of the Backlot library. Projects stay flat on disk.

    Idempotent: re-running preserves the original created_at and merges fields.
    Returns the project directory.
    """
    if governance not in (None, "strict"):
        raise ValueError("governance must be strict or omitted")
    if governance == "strict" and not story_revision:
        raise ValueError("strict production enrollment requires story_revision")
    _validate_style_playbook(style_playbook)
    base = pipeline_dir or PROJECTS_DIR
    project_dir = base / project_id
    for sub in (
        "artifacts",
        "assets/images",
        "assets/video",
        "assets/audio",
        "assets/music",
        "renders",
    ):
        (project_dir / sub).mkdir(parents=True, exist_ok=True)

    marker_path = project_dir / PROJECT_MARKER_FILENAME
    marker: dict[str, Any] = {}
    if marker_path.exists():
        try:
            with open(marker_path, encoding="utf-8") as f:
                marker = json.load(f)
        except (json.JSONDecodeError, OSError):
            marker = {}

    marker.setdefault("version", "1.0")
    marker.setdefault("created_at", datetime.now(timezone.utc).isoformat())
    marker["project_id"] = project_id
    marker["title"] = title
    marker["pipeline_type"] = pipeline_type
    if style_playbook is not None:
        marker["style_playbook"] = style_playbook
    if series is not None:
        marker["series"] = series

    if governance == "strict":
        marker["governance"] = {"version": "1.0", "mode": "strict"}
    if story_revision is not None:
        marker["story_revision"] = story_revision

    with open(marker_path, "w", encoding="utf-8") as f:
        json.dump(marker, f, indent=2)

    return project_dir


def enroll_production_project(project_dir: str | Path, *, story_revision: str) -> Path:
    """Enroll a known project; caller records approvals separately before dispatch."""
    if not story_revision or not isinstance(story_revision, str):
        raise ValueError("strict production enrollment requires story_revision")
    root = Path(project_dir).resolve()
    marker_path = root / PROJECT_MARKER_FILENAME
    with marker_path.open() as stream:
        marker = json.load(stream)
    if not marker.get("project_id"):
        raise ValueError("Cannot enroll an unknown project")
    marker["governance"] = {"version": "1.0", "mode": "strict"}
    marker["story_revision"] = story_revision
    with marker_path.open("w") as stream:
        json.dump(marker, stream, indent=2)
    return root


def _stage_requires_approval(pipeline_type: Optional[str], stage: str) -> Optional[bool]:
    """Read human_approval_default for a stage from its pipeline manifest.

    Returns None when the stage isn't declared in the manifest or no
    pipeline_type was given — the caller then falls back to the value the
    agent passed in.

    A *provided but unknown* pipeline_type raises: a typo must not silently
    disable gate enforcement (fail-closed, not fail-open). Other manifest
    load failures are logged and fall back — a corrupt manifest shouldn't
    strand an otherwise-valid run, but the degradation must be visible.
    """
    if not pipeline_type or pipeline_type == "unknown":
        return None
    from lib.pipeline_loader import get_stage_human_approval_default, load_pipeline_readonly
    try:
        manifest = load_pipeline_readonly(pipeline_type)
    except FileNotFoundError:
        raise CheckpointValidationError(
            f"Unknown pipeline_type {pipeline_type!r} — cannot resolve gate "
            f"policy for stage {stage!r}. Check the spelling against "
            f"pipeline_defs/*.yaml."
        )
    except Exception as exc:
        import logging
        logging.getLogger(__name__).warning(
            "Gate policy unavailable for pipeline %r (%s) — falling back to "
            "the caller's human_approval_required flag.", pipeline_type, exc,
        )
        return None
    return get_stage_human_approval_default(manifest, stage)


def _enforce_stage_prerequisites(
    pipeline_dir: Path,
    project_id: str,
    pipeline_type: str | None,
    stage: str,
    status: str,
) -> None:
    """Require completed, approved predecessors before advancing a stage.

    ``in_progress`` and failure heartbeats remain writable so an operator can
    inspect or resume a broken run. Only lifecycle advancement
    (``awaiting_human``/``completed``) is gated.
    """

    if status not in {"awaiting_human", "completed"}:
        return
    if not pipeline_type or pipeline_type == "unknown":
        return

    stages = get_pipeline_stages(pipeline_type)
    if stage not in stages:
        return

    incomplete: list[str] = []
    unapproved: list[str] = []
    for predecessor in stages[: stages.index(stage)]:
        path = _checkpoint_path(pipeline_dir, project_id, predecessor)
        if not path.exists():
            incomplete.append(predecessor)
            continue
        try:
            with open(path, encoding="utf-8") as handle:
                checkpoint = json.load(handle)
            validate_checkpoint(checkpoint)
            basis = (checkpoint.get("metadata") or {}).get("supplied_basis")
            if basis is not None:
                _validate_supplied_basis(pipeline_dir / project_id, basis)
        except (OSError, json.JSONDecodeError, CheckpointValidationError):
            incomplete.append(predecessor)
            continue
        if (
            checkpoint.get("project_id") != project_id
            or checkpoint.get("pipeline_type") != pipeline_type
            or checkpoint.get("stage") != predecessor
        ):
            incomplete.append(predecessor)
            continue
        if checkpoint.get("status") != "completed":
            incomplete.append(predecessor)
            continue
        if _stage_requires_approval(pipeline_type, predecessor) and not checkpoint.get(
            "human_approved"
        ):
            basis = checkpoint.get("metadata", {}).get("approval_basis")
            if basis is None:
                unapproved.append(predecessor)
            else:
                _validate_policy_checkpoint(
                    pipeline_dir / project_id, pipeline_type, predecessor,
                    basis, checkpoint.get("review"), checkpoint["artifacts"],
                    supplied_basis=checkpoint.get('metadata', {}).get('supplied_basis'),
                )

    if incomplete or unapproved:
        details = []
        if incomplete:
            details.append(f"incomplete or missing: {incomplete}")
        if unapproved:
            details.append(f"completed without required approval: {unapproved}")
        raise CheckpointValidationError(
            f"PREREQUISITE VIOLATION: stage {stage!r} cannot advance; "
            + "; ".join(details)
            + f". Pipeline order: {stages}."
        )


def _validate_policy_checkpoint(
    project_root: Path,
    pipeline_type: str | None,
    stage: str,
    approval_basis: Any,
    review: Any,
    artifacts: dict[str, Any],
    *, supplied_basis: Any = None,
) -> None:
    """Revalidate retained policy authority and reviewed bytes without writes."""
    try:
        marker = json.loads(
            (project_root / PROJECT_MARKER_FILENAME).read_text(encoding="utf-8")
        )
        if not isinstance(marker, dict) or marker.get("pipeline_type") != pipeline_type:
            raise ValueError("policy checkpoint pipeline differs from the project manifest")
        if not _stage_requires_approval(pipeline_type, stage):
            raise ValueError("policy preauthorization requires an actual manifest gate")
        definitions = _load_checkpoint_schema()["$defs"]
        jsonschema.validate(approval_basis, definitions["approval_basis"])
        if stage == 'proposal' and supplied_basis is not None and 'proposal_packet' not in artifacts:
            _validate_supplied_basis(project_root, supplied_basis)
            from lib.production_autonomy import require_active_policy
            policy, sha, decision_id = require_active_policy(project_root)
            if (not policy.get('activation_basis') or stage not in policy['checkpoint_stages']
                    or approval_basis != {'kind': 'policy', 'policy_sha256': sha, 'decision_id': decision_id}):
                raise ValueError('supplied proposal requires exact active standing run authority')
            return True
        if not isinstance(review, dict):
            raise ValueError("policy preauthorization requires review.preauth")
        preauth = review.get("preauth")
        jsonschema.validate(preauth, definitions["preauth"])
        from lib.production_autonomy import validate_preauth
        validate_preauth(project_root, stage, approval_basis, preauth)
        # Checkpoint payloads must describe the same current artifact the
        # retained review approved, not a second caller-supplied revision.
        artifact_name = CANONICAL_STAGE_ARTIFACTS[stage]
        artifact_bytes = (project_root / preauth["artifact_path"]).read_bytes()
        if hashlib.sha256(artifact_bytes).hexdigest() != preauth["artifact_sha256"]:
            raise ValueError("canonical artifact changed during preauthorization")
        current_artifact = json.loads(artifact_bytes)
        if artifacts.get(artifact_name) != current_artifact:
            raise ValueError("checkpoint canonical artifact differs from reviewed bytes")
        review_bytes = (project_root / preauth["review_path"]).read_bytes()
        if hashlib.sha256(review_bytes).hexdigest() != preauth["review_sha256"]:
            raise ValueError("retained review changed during preauthorization")
        retained_review = json.loads(review_bytes)
        validate_artifact("review", retained_review)
        if retained_review.get("artifact_path") != preauth["artifact_path"]:
            raise ValueError("retained review does not bind the canonical artifact path")
    except Exception as exc:
        raise CheckpointValidationError(
            f"GATE VIOLATION: stage {stage!r} policy preauthorization failed: {exc}"
        ) from exc


def _archive_superseded_checkpoint(path: Path, stage: str) -> None:
    """Copy an existing checkpoint into history/ before it is overwritten.

    Preserves the full run record: stage re-runs (script v1 → v2) and gate
    transitions (awaiting_human → completed) remain reconstructable. Repeated
    in_progress refreshes are NOT archived — they are partial-progress
    heartbeats, not versions.

    Archiving is best-effort and must never crash a checkpoint write: the
    Backlot watcher may hold the file open (Windows denies renames of open
    files), so we copy rather than move, and swallow archival I/O failures.
    """
    if not path.exists():
        return
    try:
        with open(path, encoding="utf-8") as f:
            existing = json.load(f)
    except (json.JSONDecodeError, OSError):
        existing = {}
    if existing.get("status") == "in_progress":
        return

    try:
        import shutil
        stamp = str(existing.get("timestamp", ""))
        safe_stamp = "".join(c for c in stamp if c.isalnum()) or f"{path.stat().st_mtime_ns}"
        history_dir = path.parent / HISTORY_DIRNAME
        history_dir.mkdir(parents=True, exist_ok=True)
        target = history_dir / f"checkpoint_{stage}_{safe_stamp}.json"
        if target.exists():
            target = history_dir / f"checkpoint_{stage}_{safe_stamp}_{path.stat().st_mtime_ns}.json"
        shutil.copyfile(path, target)
    except OSError:
        import logging
        logging.getLogger(__name__).warning(
            "Could not archive superseded checkpoint %s to history/", path
        )


def _decision_log_path(pipeline_dir: Path, project_id: str) -> Path:
    return pipeline_dir / project_id / "decision_log.json"


def _merge_decision_log(
    pipeline_dir: Path, project_id: str, new_log: dict[str, Any],
    *, policy_merge: tuple[Path, dict[str, Any]] | None = None,
) -> None:
    """Append new decisions to the project-level decision log.

    Each stage may produce decisions. This function merges them into a
    single cumulative file so reviewers and the bench can inspect the
    full audit trail.
    """
    if policy_merge is not None:
        path, existing = policy_merge
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_text(json.dumps(existing, indent=2), encoding="utf-8")
        return
    path = _decision_log_path(pipeline_dir, project_id)
    if path.exists():
        with open(path, encoding="utf-8") as f:
            existing = json.load(f)
    else:
        existing = {
            "version": "1.0",
            "project_id": project_id,
            "decisions": [],
        }

    existing_ids = {d["decision_id"] for d in existing.get("decisions", [])}
    for decision in new_log.get("decisions", []):
        if decision.get("decision_id") not in existing_ids:
            existing["decisions"].append(decision)

    path.parent.mkdir(parents=True, exist_ok=True)
    with open(path, "w", encoding="utf-8") as f:
        json.dump(existing, f, indent=2)


def _prepare_policy_decision_log(
    project_root: Path, project_id: str, new_log: dict[str, Any]
) -> tuple[Path, dict[str, Any]]:
    """Validate the exact append and canonical locator before any mutation."""
    try:
        from lib.production_execution import _artifact_path
        path = _artifact_path(project_root, "decision_log.json")
        # Updating one of two aliases would leave conflicting authority. Keep
        # this new path fail-closed rather than make a non-atomic double write.
        if (project_root / "artifacts/decision_log.json").exists() and (
            project_root / "decision_log.json"
        ).exists():
            raise ValueError("policy decision-log append requires one canonical log, not two aliases")
        existing = json.loads(path.read_text(encoding="utf-8")) if path.exists() else {
            "version": "1.0", "project_id": project_id, "decisions": [],
        }
        validate_artifact("decision_log", existing)
        validate_artifact("decision_log", new_log)
        if existing["project_id"] != project_id or new_log.get("project_id") != project_id:
            raise ValueError("policy decision-log append belongs to a different project")
        projected = dict(existing, decisions=list(existing["decisions"]))
        retained = {entry["decision_id"]: entry for entry in projected["decisions"]}
        if len(retained) != len(projected["decisions"]):
            raise ValueError("retained policy decision log repeats a decision_id")
        caller_ids = set()
        for entry in new_log["decisions"]:
            decision_id = entry["decision_id"]
            if decision_id in caller_ids:
                raise ValueError("policy decision-log append repeats a caller decision_id")
            caller_ids.add(decision_id)
            if decision_id in retained:
                if entry != retained[decision_id]:
                    raise ValueError("policy decision-log append contradicts a retained decision_id")
                continue
            projected["decisions"].append(entry)
        validate_artifact("decision_log", projected)
        json.dumps(projected)
        return path, projected
    except Exception as exc:
        raise CheckpointValidationError(f"GATE VIOLATION: invalid policy decision-log append: {exc}") from exc


def write_checkpoint(
    pipeline_dir: Path,
    project_id: str,
    stage: str,
    status: str,
    artifacts: dict[str, Any],
    *,
    pipeline_type: Optional[str] = None,
    style_playbook: Optional[str] = None,
    checkpoint_policy: str = "guided",
    human_approval_required: bool = False,
    human_approved: bool = False,
    review: Optional[dict] = None,
    cost_snapshot: Optional[dict] = None,
    error: Optional[str] = None,
    metadata: Optional[dict] = None,
    approval_basis: Optional[dict] = None,
) -> Path:
    """Write a checkpoint file for a pipeline stage."""
    # Backfill identity fields from the project marker so omitted kwargs
    # cannot bypass either gate enforcement or style validation.
    marker = None
    marker_path = pipeline_dir / project_id / PROJECT_MARKER_FILENAME
    if marker_path.exists() and (not pipeline_type or not style_playbook):
        try:
            with open(marker_path, encoding="utf-8") as f:
                marker = json.load(f)
        except (json.JSONDecodeError, OSError):
            marker = None
    if isinstance(marker, dict):
        if not pipeline_type and marker.get("pipeline_type"):
            pipeline_type = marker["pipeline_type"]
        if not style_playbook and marker.get("style_playbook"):
            style_playbook = marker["style_playbook"]
    _validate_style_playbook(style_playbook)

    valid_stages = (
        set(get_pipeline_stages(pipeline_type)) if pipeline_type
        else ALL_KNOWN_STAGES
    )
    if stage not in valid_stages:
        raise ValueError(
            f"Invalid stage: {stage!r} for pipeline {pipeline_type!r}. "
            f"Valid stages: {sorted(valid_stages)}"
        )

    # --- Gate enforcement (GI-4) ---
    # The pipeline manifest is the binding source of truth for whether a stage
    # gates on human approval; a caller may gate MORE strictly (e.g. a
    # manual_all checkpoint policy) but never less. A gated stage can only be
    # written "completed" with explicit evidence of approval
    # (human_approved=True). Skipping a gate is a hard error.
    #
    # Enforcement happens at write time only: pre-existing checkpoints written
    # before gating (or by hand) still read as completed — deliberate
    # back-compat so in-flight and legacy projects keep resuming.
    policy_requested = not human_approved and (
        approval_basis is not None
        or (isinstance(metadata, dict) and "approval_basis" in metadata)
    )
    if pipeline_type == "provider-qualification" and policy_requested:
        raise CheckpointValidationError(
            "GATE VIOLATION: provider qualification requires exact human approval; "
            "retained Auto-continue policy is not authority for this pipeline"
        )
    try:
        manifest_gate = _stage_requires_approval(pipeline_type, stage)
    except CheckpointValidationError as exc:
        if policy_requested:
            raise CheckpointValidationError(f"GATE VIOLATION: {exc}") from exc
        raise
    gated = bool(manifest_gate) or human_approval_required
    policy_approved = False
    if policy_requested:
        if status != "completed" or not manifest_gate:
            raise CheckpointValidationError(
                "GATE VIOLATION: policy approval requires a completed manifest-gated stage"
            )
        supplied_gate = _validate_policy_checkpoint(
            pipeline_dir / project_id, pipeline_type, stage,
            approval_basis, review, artifacts,
            supplied_basis=(metadata or {}).get('supplied_basis') if isinstance(metadata, dict) else None,
        )
        if metadata is not None and not isinstance(metadata, dict):
            raise CheckpointValidationError("GATE VIOLATION: policy checkpoint metadata must be an object")
        from lib.production_autonomy import ACTIVATION_CATEGORY, ACTIVATION_SUBJECT
        decision_log = artifacts.get("decision_log")
        decisions = decision_log.get("decisions") if isinstance(decision_log, dict) else None
        if isinstance(decisions, list) and any(
            isinstance(entry, dict)
            and entry.get("category") == ACTIVATION_CATEGORY
            and entry.get("subject") == ACTIVATION_SUBJECT
            for entry in decisions
        ):
            raise CheckpointValidationError(
                "GATE VIOLATION: a policy-approved checkpoint cannot change its activation decision"
            )
        metadata = dict(metadata or {})
        metadata["approval_basis"] = dict(approval_basis)
        # Retain the exact validated binding for later prerequisite checks.
        review = dict(review or {}) if supplied_gate else dict(review, preauth=dict(review["preauth"]))
        policy_approved = True
    if gated:
        human_approval_required = True
        if status == "completed" and not human_approved and not policy_approved:
            gate_source = (
                f"human_approval_default: true in the {pipeline_type!r} manifest"
                if manifest_gate
                else "human_approval_required=True was passed by the caller"
            )
            raise CheckpointValidationError(
                f"GATE VIOLATION: stage {stage!r} requires human approval "
                f"({gate_source}) but status='completed' was written without "
                f"human_approved=True. Correct protocol: write "
                f"status='awaiting_human', present the artifact summary to the "
                f"user, END YOUR TURN, and only after the user approves "
                f"re-write with status='completed', human_approved=True."
            )

    if isinstance(metadata, dict) and "supplied_basis" in metadata:
        if stage not in {"research", "proposal"}:
            raise CheckpointValidationError("supplied basis applies only to research/proposal stages")
        _validate_supplied_basis(pipeline_dir / project_id, metadata["supplied_basis"])

    _enforce_stage_prerequisites(
        pipeline_dir,
        project_id,
        pipeline_type,
        stage,
        status,
    )

    # Completion of rendering is distinct from current final certification.
    # Historical checkpoint reads remain structural; every new final claim and
    # publish advancement goes through the same current-byte certification gate.
    if stage in {"compose", "publish"}:
        metadata = dict(metadata or {})
        final_review = artifacts.get("final_review")
        project_root = pipeline_dir / project_id
        # Publishing legacy footage/tooling remains available without claiming
        # current certification. Strict generated projects cannot omit a review
        # to take that compatibility path.
        try:
            current_marker = json.loads((project_root / PROJECT_MARKER_FILENAME).read_text(encoding="utf-8"))
        except (OSError, ValueError):
            current_marker = {}
        if not isinstance(current_marker, dict):
            current_marker = {"governance": {"mode": "invalid"}}
        governed_project = (
            bool(current_marker.get("governance"))
            or (project_root / "artifacts" / "shot_contract.json").exists()
            or (project_root / "shot_contract.json").exists()
            or (project_root / "production_attempts").exists()
            or (isinstance(final_review, dict) and final_review.get("version") in ("2.0", "3.0"))
        )
        final_claim = (
            metadata.get("release_status") == "final"
            or (isinstance(final_review, dict) and final_review.get("release_status") == "final")
            or (stage == "publish" and governed_project and status in {"awaiting_human", "completed"})
        )
        if final_claim:
            from lib.production_review import assert_final_eligible, FinalCertificationError
            if final_review is None and stage == "publish":
                review_path = pipeline_dir / project_id / "artifacts" / "final_review.json"
                try:
                    final_review = json.loads(review_path.read_text(encoding="utf-8"))
                except (OSError, ValueError):
                    final_review = None
            outputs = artifacts.get("render_report", {}).get("outputs")
            output_paths = [item["path"] for item in outputs] if outputs else None
            try:
                assert_final_eligible(pipeline_dir / project_id, final_review, output_paths=output_paths)
            except FinalCertificationError as exc:
                raise CheckpointValidationError(str(exc)) from exc
            metadata["release_status"] = "final"
        else:
            metadata["release_status"] = "uncertified_legacy" if stage == "publish" else "draft"
            metadata["certification_note"] = (
                "Render/diagnostic completion only; current full audiovisual final review required."
            )

    checkpoint = {
        "version": "1.0",
        "project_id": project_id,
        "pipeline_type": pipeline_type or "unknown",
        "stage": stage,
        "status": status,
        "timestamp": datetime.now(timezone.utc).isoformat(),
        "checkpoint_policy": checkpoint_policy,
        "human_approval_required": human_approval_required,
        "human_approved": human_approved,
        "artifacts": artifacts,
    }
    if style_playbook is not None:
        checkpoint["style_playbook"] = style_playbook
    if review is not None:
        checkpoint["review"] = review
    if cost_snapshot is not None:
        checkpoint["cost_snapshot"] = cost_snapshot
    if error is not None:
        checkpoint["error"] = error
    if metadata is not None:
        checkpoint["metadata"] = metadata

    # Artifact schemas can express that a playbook name is optional, but JSON
    # Schema cannot prove that the referenced YAML exists. Enforce referential
    # integrity for new writes while keeping legacy checkpoints readable.
    _validate_artifact_style_playbooks(artifacts)

    # Add references before validating the full checkpoint. Persist decisions
    # only after validation, so rejected stage writes leave history intact.
    if "decision_log" in artifacts and isinstance(artifacts["decision_log"], dict):
        log_ref = str(_decision_log_path(pipeline_dir, project_id))

        # Write decision_log_ref into proposal_packet and render_report
        # artifacts if they are present in this checkpoint.
        # A policy-approved canonical payload is already byte-bound to its
        # retained review. Do not add an unreviewed decision-log reference.
        for artifact_key in (() if policy_approved else ("proposal_packet", "render_report")):
            if artifact_key in artifacts and isinstance(artifacts[artifact_key], dict):
                plan_or_top = artifacts[artifact_key]
                # proposal_packet stores it under production_plan
                if artifact_key == "proposal_packet":
                    plan = plan_or_top.get("production_plan")
                    if isinstance(plan, dict):
                        plan["decision_log_ref"] = log_ref
                else:
                    plan_or_top["decision_log_ref"] = log_ref

    try:
        validate_checkpoint(checkpoint)
        serialized = json.dumps(checkpoint, indent=2)
    except (TypeError, ValueError) as exc:
        if policy_approved:
            raise CheckpointValidationError(f"GATE VIOLATION: {exc}") from exc
        raise

    decision_log = artifacts.get("decision_log")
    policy_merge = None
    if policy_approved and isinstance(decision_log, dict):
        policy_merge = _prepare_policy_decision_log(
            pipeline_dir / project_id, project_id, decision_log,
        )

    path = _checkpoint_path(pipeline_dir, project_id, stage)
    path.parent.mkdir(parents=True, exist_ok=True)
    # Serialize to a temp file first so a mid-write failure (disk full,
    # unserializable metadata) can never leave the stage with a truncated
    # current checkpoint; then archive the superseded file and swap in the
    # new one atomically.
    tmp_path = path.with_suffix(".json.tmp")
    with open(tmp_path, "w", encoding="utf-8") as f:
        f.write(serialized)
    if isinstance(decision_log, dict):
        _merge_decision_log(
            pipeline_dir, project_id, decision_log, policy_merge=policy_merge,
        )
    # Preserve run history: a superseded completed/awaiting_human checkpoint
    # is copied to history/ (stage versioning, gate audit trail, replay).
    _archive_superseded_checkpoint(path, stage)
    import os
    os.replace(tmp_path, path)

    return path


def read_checkpoint(
    pipeline_dir: Path, project_id: str, stage: str
) -> Optional[dict[str, Any]]:
    """Read a checkpoint file. Returns None if not found."""
    path = _checkpoint_path(pipeline_dir, project_id, stage)
    if not path.exists():
        return None
    with open(path, encoding="utf-8") as f:
        checkpoint = json.load(f)
    validate_checkpoint(checkpoint)
    return checkpoint


def get_latest_checkpoint(
    pipeline_dir: Path, project_id: str
) -> Optional[dict[str, Any]]:
    """Find the most recent checkpoint for a project (by file mtime)."""
    project_dir = pipeline_dir / project_id
    if not project_dir.exists():
        return None

    checkpoints = sorted(
        project_dir.glob("checkpoint_*.json"),
        key=lambda p: p.stat().st_mtime,
        reverse=True,
    )
    if not checkpoints:
        return None

    with open(checkpoints[0], encoding="utf-8") as f:
        checkpoint = json.load(f)
    validate_checkpoint(checkpoint)
    return checkpoint


def get_completed_stages(
    pipeline_dir: Path, project_id: str, pipeline_type: str | None = None
) -> list[str]:
    """Return list of stages that have a completed checkpoint.

    When pipeline_type is provided, only checks stages defined in that
    pipeline's manifest and requires their recorded pipeline_type to match —
    preventing false positives from a previous pipeline's shared stages.
    """
    stages_to_check = get_pipeline_stages(pipeline_type)
    completed = []
    for stage in stages_to_check:
        cp = read_checkpoint(pipeline_dir, project_id, stage)
        if (
            cp
            and cp.get("status") == "completed"
            and (pipeline_type is None or cp.get("pipeline_type") == pipeline_type)
        ):
            completed.append(stage)
    return completed


def get_next_stage(
    pipeline_dir: Path, project_id: str, pipeline_type: str | None = None
) -> Optional[str]:
    """Determine the next stage to run based on completed checkpoints.

    Uses pipeline-specific stage order so that pipelines with different
    stage sequences (e.g. cinematic vs explainer) progress correctly.
    """
    stages = get_pipeline_stages(pipeline_type) if pipeline_type else STAGES
    completed = set(get_completed_stages(pipeline_dir, project_id, pipeline_type))
    for stage in stages:
        if stage not in completed:
            return stage
    return None
