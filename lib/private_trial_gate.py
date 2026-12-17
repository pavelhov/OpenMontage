"""Fail-closed boundary for the reserved private trial namespace.

Default is offline. A separately bound Apple pass can release one action. A rehearsal can audit a proposed video
inside the connector lock, but can never obtain a usable host envelope.
"""

from contextlib import contextmanager
from contextvars import ContextVar
from pathlib import Path
import json

PREFIX = "private-story-trial-"
_audit = ContextVar("private_trial_audit", default=None)


class TrialHold(ValueError):
    pass


class DryRunComplete(TrialHold):
    """The guarded original passed admission. No connector call is possible."""


@contextmanager
def observe_only(root, audit):
    token = _audit.set((Path(root).resolve(), audit))
    try:
        yield
    finally:
        _audit.reset(token)


_release = ContextVar("private_apple_release", default=None)


@contextmanager
def apple_request(admit):
    token = _release.set(admit)
    try:
        yield
    finally:
        _release.reset(token)


_inspection = ContextVar("private_original_inspection", default=None)


@contextmanager
def inspect_originals(root, inspect):
    """Additional offline inspection only. Never grants a release, even for Apple."""
    token = _inspection.set((Path(root).resolve(), inspect))
    try:
        yield
    finally:
        _inspection.reset(token)


def intercept(root, operation, *, attempt=None, authority=None, native=None, inspect_locked=None):
    observer = _audit.get()
    root = Path(root).resolve()
    # A reserved directory or project id independently persists across restarts.
    # Never rely on an in-memory observer alone to keep a trial offline.
    marker = json.loads((root / "project.json").read_bytes())
    scoped = (
        root.name.startswith(PREFIX)
        or str(marker.get("project_id", "")).startswith(PREFIX)
        or "private_story_trial" in marker
    )
    inspection = _inspection.get()
    if inspection is not None:
        if (not scoped or inspection[0] != root or observer is not None
                or not root.name.startswith(PREFIX + "thisaccountisawarcrime-")
                or not root.name.endswith("-laundry-cart")
                or marker.get("project_id") != root.name
                or marker.get("identity_id") != "thisaccountisawarcrime"
                or _release.get() is not None or operation not in ("native_still", "upload", "video")):
            raise TrialHold("private inspection scope mismatch")
        if operation == "video":
            # begin already holds the connector lock and recompiled the request.
            inspection[1](root, operation, attempt, authority, native)
        elif inspect_locked is not None:
            inspect_locked(inspection[1])
        else:
            raise TrialHold("missing locked request inspection")
        raise DryRunComplete("offline inspection only, no envelope released")
    apple = "private-story-trial-thisaccountisawarcrime-c202-apple-thief"
    if (observer is None and _release.get() is not None
            and operation in ("upload", "video")
            and root == Path(__file__).resolve().parents[1] / "projects" / apple
            and marker.get("project_id") == apple
            and marker.get("identity_id") == "thisaccountisawarcrime"
            and marker.get("story_revision") == "c202-apple-stills-v1"):
        if _release.get()(root, operation, native) is True:
            return
        raise TrialHold("Apple request outside approved scope")
    if not scoped and observer is None:
        return
    if not scoped or observer is None or observer[0] != root:
        raise TrialHold("private trial offline: missing or mismatched observer")
    if operation != "video":
        raise TrialHold(
            f"{operation}: no verified included usage or bounded transfer cost"
        )
    observer[1](root, attempt, authority, native)
    raise DryRunComplete("offline only, no envelope released")
