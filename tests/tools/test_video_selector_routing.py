"""Provider-routing regression coverage for VideoSelector (REVIEW §8 #3, #5, #7, #10).

The selector had NO routing tests (``ls tests | grep video`` turned up only
provider-specific suites), so several routing defects shipped:

- #3 Seedance dedup race: two tools sharing provider="seedance" (the fal and
  Replicate backends) were keyed by provider string in tool_by_provider, so
  only the first-registered was ever selectable. The other was invisible.
- #5 preferred_provider had no score-gap gate: it returned the preferred
  provider on the first ranking match regardless of how far below the top it
  scored (the comment claimed "unless drastically worse" but nothing enforced it).
- #7 fallback_tools appended image_selector unconditionally — a motion-required
  brief could fall back to an image-only tool.

These tests exercise _select_best_tool / estimate_cost / estimate_runtime /
fallback_tools_for directly with stub providers, patching lib.scoring.rank_providers
for deterministic rankings so we test ROUTING logic, not the scorer.
"""

from __future__ import annotations

from typing import Any

import pytest

from tools.base_tool import ToolResult, ToolStatus
from tools.video.video_selector import VideoSelector


class _StubTool:
    """Minimal stand-in satisfying what _select_best_tool / _filter_candidates touch."""

    capability = "video_generation"

    def __init__(
        self,
        name: str,
        provider: str,
        *,
        supports_image_to_video: bool = True,
        status: ToolStatus = ToolStatus.AVAILABLE,
        cost: float = 0.10,
        runtime: float = 60.0,
        explicit_only: bool = False,
        execute_success: bool = True,
        estimate_error: str | None = None,
    ) -> None:
        self.name = name
        self.provider = provider
        self.quality_score: float | None = None
        self.best_for = [name]
        self.supports = {
            "text_to_video": True,
            "image_to_video": supports_image_to_video,
            "explicit_selection_only": explicit_only,
        }
        self.input_schema = {"properties": {"prompt": {}}}
        self._status = status
        self._cost = cost
        self._runtime = runtime
        self.last_execute_inputs: dict[str, Any] | None = None
        self.execute_calls = 0
        self.estimate_calls = 0
        self._execute_success = execute_success
        self._estimate_error = estimate_error

    # --- BaseTool surface used by the selector -------------------------------
    def get_status(self) -> ToolStatus:
        return self._status

    def is_operation_available(self, operation: str) -> bool:
        return self.supports.get(operation, False)

    def get_info(self) -> dict[str, Any]:
        return {
            "name": self.name,
            "provider": self.provider,
            "agent_skills": [],
            "best_for": self.best_for,
            "supports": self.supports,
            "quality_score": self.quality_score,
        }

    def estimate_cost(self, inputs: dict[str, Any]) -> float:
        self.estimate_calls += 1
        if self._estimate_error:
            raise ValueError(self._estimate_error)
        return self._cost

    def estimate_runtime(self, inputs: dict[str, Any]) -> float:
        return self._runtime

    def execute(self, inputs: dict[str, Any]) -> ToolResult:
        self.execute_calls += 1
        self.last_execute_inputs = dict(inputs)
        return ToolResult(
            success=self._execute_success,
            data={},
            error=None if self._execute_success else "provider failed",
        )


# ProviderScore.weighted_score is a read-only computed property, so we can't
# override it per-instance. Instead _ScoreStub exposes the same attribute surface
# (provider / tool_name / weighted_score) the selector reads via getattr.
class _ScoreStub:
    def __init__(self, tool_name: str, provider: str, weighted: float) -> None:
        self.tool_name = tool_name
        self.provider = provider
        self.weighted_score = weighted

    def explain(self) -> str:  # noqa: D401 - selector may call this
        return f"{self.tool_name} ({self.provider}): {self.weighted_score:.2f}"

    def to_dict(self) -> dict[str, Any]:
        return {"tool_name": self.tool_name, "provider": self.provider, "weighted_score": self.weighted_score}


@pytest.fixture()
def rankings(monkeypatch):
    """Set the ranking table the patched rank_providers returns."""
    table: list[_ScoreStub] = []

    def fake_rank(candidates, task_context):  # noqa: ANN001
        return list(table)

    monkeypatch.setattr("lib.scoring.rank_providers", fake_rank)
    return table


# ---------------------------------------------------------------------------
# #3 — Seedance dedup race: two tools, same provider, must both be selectable
# ---------------------------------------------------------------------------

def test_two_tools_sharing_provider_are_both_selectable(rankings):
    """The higher-RANKED of two same-provider tools wins; the other isn't shadowed.

    Pre-fix, tool_by_provider keyed by provider string, so whichever of
    seedance_video / seedance_replicate registered second was unreachable
    even if it ranked higher.
    """
    fal = _StubTool("seedance_video", "seedance")
    rep = _StubTool("seedance_replicate", "seedance")
    rankings.extend([
        _ScoreStub("seedance_replicate", "seedance", 0.90),  # ranked higher
        _ScoreStub("seedance_video", "seedance", 0.80),
    ])

    tool, score = VideoSelector()._select_best_tool(
        {"preferred_provider": "auto"}, [fal, rep], {}
    )
    assert tool is not None
    assert tool.name == "seedance_replicate", "higher-ranked same-provider tool must win"


def test_lower_ranked_same_provider_still_reachable_when_higher_unavailable(rankings):
    """If the top-ranked same-provider tool is unavailable, the other is selected.

    Pre-fix the unavailable one could shadow the available one in tool_by_provider
    depending on registration order.
    """
    fal = _StubTool("seedance_video", "seedance", status=ToolStatus.UNAVAILABLE)
    rep = _StubTool("seedance_replicate", "seedance")
    rankings.extend([
        _ScoreStub("seedance_video", "seedance", 0.95),     # ranked higher but unavailable
        _ScoreStub("seedance_replicate", "seedance", 0.80),
    ])

    tool, score = VideoSelector()._select_best_tool(
        {"preferred_provider": "auto"}, [fal, rep], {}
    )
    assert tool is not None
    assert tool.name == "seedance_replicate"


# ---------------------------------------------------------------------------
# #5 — preferred_provider score-gap gate
# ---------------------------------------------------------------------------

def test_preferred_provider_honored_when_within_gap(rankings):
    """Preferred provider ranked #2 but within the gap → selected."""
    veo = _StubTool("veo_video", "veo")
    kling = _StubTool("kling_video", "kling")
    rankings.extend([
        _ScoreStub("veo_video", "veo", 0.90),
        _ScoreStub("kling_video", "kling", 0.80),  # 0.10 below top, within default 0.15 gap
    ])

    tool, score = VideoSelector()._select_best_tool(
        {"preferred_provider": "kling"}, [veo, kling], {}
    )
    assert tool.name == "kling_video"


def test_preferred_provider_ignored_when_drastically_worse(rankings):
    """Preferred provider far below top → top-ranked provider wins instead.

    Pre-fix the preferred provider was returned on the first ranking match
    regardless of the gap (no gate), silently dragging selection to a worse tool.
    """
    veo = _StubTool("veo_video", "veo")
    kling = _StubTool("kling_video", "kling")
    rankings.extend([
        _ScoreStub("veo_video", "veo", 0.95),
        _ScoreStub("kling_video", "kling", 0.50),  # 0.45 below top, outside 0.15 gap
    ])

    tool, score = VideoSelector()._select_best_tool(
        {"preferred_provider": "kling"}, [veo, kling], {}
    )
    assert tool.name == "veo_video", "preference must yield to a drastically better top"


def test_preferred_provider_gap_is_configurable(rankings):
    """A wider gap lets an otherwise-too-low preferred provider win."""
    veo = _StubTool("veo_video", "veo")
    kling = _StubTool("kling_video", "kling")
    rankings.extend([
        _ScoreStub("veo_video", "veo", 0.95),
        _ScoreStub("kling_video", "kling", 0.70),  # 0.25 below top
    ])

    # default gap (0.15) → veo wins
    tool_default, _ = VideoSelector()._select_best_tool(
        {"preferred_provider": "kling"}, [veo, kling], {}
    )
    assert tool_default.name == "veo_video"

    # widened gap (0.30) → kling wins
    tool_wide, _ = VideoSelector()._select_best_tool(
        {"preferred_provider": "kling", "preferred_provider_gap": 0.30}, [veo, kling], {}
    )
    assert tool_wide.name == "kling_video"


def test_preferred_provider_not_in_rankings_falls_through(rankings):
    """An unknown/preferred provider that doesn't rank yields the top provider."""
    veo = _StubTool("veo_video", "veo")
    rankings.append(_ScoreStub("veo_video", "veo", 0.90))

    tool, _ = VideoSelector()._select_best_tool(
        {"preferred_provider": "nonexistent"}, [veo], {}
    )
    assert tool.name == "veo_video"


# ---------------------------------------------------------------------------
# #7 — fallback_tools gate for motion-required briefs
# ---------------------------------------------------------------------------

def test_fallback_excludes_image_selector_for_image_to_video():
    sel = VideoSelector()
    fallback = sel.fallback_tools_for({"operation": "image_to_video"})
    assert "image_selector" not in fallback


def test_fallback_excludes_image_selector_for_reference_to_video():
    sel = VideoSelector()
    fallback = sel.fallback_tools_for({"operation": "reference_to_video"})
    assert "image_selector" not in fallback


def test_fallback_keeps_image_selector_for_text_to_video():
    """A still-image degraded fallback is acceptable for a non-motion brief."""
    sel = VideoSelector()
    fallback = sel.fallback_tools_for({"operation": "text_to_video"})
    assert "image_selector" in fallback


def test_static_fallback_tools_property_still_lists_image_selector():
    """The input-agnostic property preserves the old shape for external consumers."""
    assert "image_selector" in VideoSelector().fallback_tools


# ---------------------------------------------------------------------------
# #10 — estimate_cost / estimate_runtime delegate to the selected provider
# ---------------------------------------------------------------------------

def test_estimate_cost_uses_selected_provider(rankings):
    veo = _StubTool("veo_video", "veo", cost=0.42)
    kling = _StubTool("kling_video", "kling", cost=0.99)
    rankings.append(_ScoreStub("veo_video", "veo", 0.90))
    rankings.append(_ScoreStub("kling_video", "kling", 0.50))

    sel = VideoSelector()
    sel._providers = lambda: [veo, kling]  # type: ignore[assignment]
    assert sel.estimate_cost({"prompt": "x"}) == pytest.approx(0.42)


def test_estimate_runtime_uses_selected_provider(rankings):
    veo = _StubTool("veo_video", "veo", runtime=123.0)
    rankings.append(_ScoreStub("veo_video", "veo", 0.90))

    sel = VideoSelector()
    sel._providers = lambda: [veo]  # type: ignore[assignment]
    assert sel.estimate_runtime({"prompt": "x"}) == pytest.approx(123.0)


def test_estimate_cost_zero_when_no_providers():
    sel = VideoSelector()
    sel._providers = lambda: []  # type: ignore[assignment]
    assert sel.estimate_cost({"prompt": "x"}) == 0.0


def test_ark_local_reference_routes_without_fal_upload(rankings, monkeypatch, tmp_path):
    """An explicit Ark route preserves the local path for Ark's own encoder."""
    ark = _StubTool("seedance_ark", "ark")
    ark.input_schema = {
        "properties": {
            "prompt": {},
            "reference_image_path": {},
            "reference_image_url": {},
        }
    }
    rankings.append(_ScoreStub("seedance_ark", "ark", 0.99))

    def fail_upload(*args, **kwargs):
        raise AssertionError("Ark local references must never be uploaded via FAL")

    monkeypatch.setattr("tools.video._shared.upload_image_fal", fail_upload)
    image_path = tmp_path / "anchor.png"
    image_path.write_bytes(b"not-read-by-selector")

    selector = VideoSelector()
    selector._providers = lambda: [ark]  # type: ignore[assignment]
    result = selector.execute({
        "prompt": "motion",
        "operation": "image_to_video",
        "preferred_provider": "ark",
        "allowed_providers": ["ark"],
        "reference_image_path": str(image_path),
    })

    assert result.success is True
    assert ark.last_execute_inputs is not None
    assert ark.last_execute_inputs["reference_image_path"] == str(image_path)
    assert "image_url" not in ark.last_execute_inputs
    assert result.data["selected_tool"] == "seedance_ark"
    assert result.data["selected_provider"] == "ark"


# ---------------------------------------------------------------------------
# Explicit-selection-only providers
# ---------------------------------------------------------------------------

@pytest.mark.parametrize(
    "inputs",
    [
        {"prompt": "x"},
        {"prompt": "x", "preferred_provider": "private"},
        {"prompt": "x", "allowed_providers": ["private"]},
        {
            "prompt": "x",
            "preferred_provider": "private",
            "allowed_providers": ["private", "public"],
        },
    ],
)
def test_explicit_only_video_provider_is_excluded_without_exact_singleton_pin(rankings, inputs):
    public = _StubTool("public_video", "public")
    private = _StubTool("private_video", "private", explicit_only=True)
    rankings[:] = [_ScoreStub("private_video", "private", 0.99), _ScoreStub("public_video", "public", 0.50)]

    selector = VideoSelector()
    filtered = selector._filter_candidates(inputs, [public, private])

    assert private not in filtered


def test_exact_explicit_video_rank_returns_unscored_preflight_without_scoring(monkeypatch):
    public = _StubTool("public_video", "public")
    private = _StubTool("private_video", "private", explicit_only=True)
    private.supports["cost_preestimate"] = False
    monkeypatch.setattr(
        "lib.scoring.rank_providers",
        lambda *args, **kwargs: (_ for _ in ()).throw(AssertionError("must not score")),
    )
    selector = VideoSelector()
    selector._providers = lambda: [public, private]  # type: ignore[assignment]

    result = selector.execute({
        "prompt": "x",
        "operation": "rank",
        "target_operation": "text_to_video",
        "preferred_provider": "private",
        "allowed_providers": ["private"],
    })

    assert result.success is True
    assert result.data["rankings"] == [{
        "tool_name": "private_video",
        "provider": "private",
        "weighted_score": None,
        "selection_mode": "explicit_pin",
        "cost_estimate_status": "unknown",
        "estimated_cost_usd": None,
        "agent_skills": [],
        "usage_location": None,
        "best_for": ["private_video"],
        "supports": private.supports,
        "status": str(ToolStatus.AVAILABLE),
    }]
    assert private.execute_calls == 0
    assert private.estimate_calls == 0


def test_rank_mode_excludes_explicit_only_video_without_exact_pin(monkeypatch):
    public = _StubTool("public_video", "public")
    private = _StubTool("private_video", "private", explicit_only=True)
    seen: list[_StubTool] = []

    def fake_rank(candidates, task_context):  # noqa: ANN001
        seen.extend(candidates)
        return []

    monkeypatch.setattr("lib.scoring.rank_providers", fake_rank)
    selector = VideoSelector()
    selector._providers = lambda: [public, private]  # type: ignore[assignment]

    result = selector.execute({
        "prompt": "x",
        "operation": "rank",
        "target_operation": "text_to_video",
        "preferred_provider": "private",
        "allowed_providers": ["private", "public"],
    })

    assert result.success is True
    assert private not in seen


def test_exact_explicit_video_rank_honors_operation_readiness(monkeypatch):
    private = _StubTool("private_video", "private", explicit_only=True)
    monkeypatch.setattr(private, "is_operation_available", lambda operation: False)
    monkeypatch.setattr(
        "lib.scoring.rank_providers",
        lambda *args, **kwargs: (_ for _ in ()).throw(AssertionError("must not score")),
    )
    selector = VideoSelector()
    selector._providers = lambda: [private]  # type: ignore[assignment]

    result = selector.execute({
        "prompt": "x",
        "operation": "rank",
        "target_operation": "reference_to_video",
        "preferred_provider": "private",
        "allowed_providers": ["private"],
    })

    assert result.success is True
    assert result.data["rankings"] == []
    assert private.execute_calls == 0
    assert private.estimate_calls == 0


def test_exact_explicit_video_pin_bypasses_ranking(monkeypatch):
    private = _StubTool("private_video", "private", explicit_only=True)

    def fail_rank(*args, **kwargs):  # noqa: ANN002, ANN003
        raise AssertionError("exact explicit routing must not invoke scoring")

    monkeypatch.setattr("lib.scoring.rank_providers", fail_rank)
    selector = VideoSelector()
    selector._providers = lambda: [private]  # type: ignore[assignment]

    result = selector.execute({
        "prompt": "x",
        "preferred_provider": "private",
        "allowed_providers": [" private ", "private"],
    })

    assert result.success is True
    assert private.execute_calls == 1
    assert result.data["alternatives_considered"] == []
    assert result.data["fallback_tools"] == []


def test_automatic_video_estimate_never_touches_explicit_only_unknown_estimator(rankings):
    public = _StubTool("public_video", "public", cost=0.42)
    private = _StubTool(
        "private_video", "private", explicit_only=True,
        estimate_error="unknown media cost",
    )
    rankings[:] = [_ScoreStub("public_video", "public", 0.90)]
    selector = VideoSelector()
    selector._providers = lambda: [public, private]  # type: ignore[assignment]

    assert selector.estimate_cost({"prompt": "x"}) == pytest.approx(0.42)
    assert private.estimate_calls == 0


def test_exact_explicit_video_estimate_propagates_unknown_cost_without_scoring(monkeypatch):
    private = _StubTool(
        "private_video", "private", explicit_only=True,
        estimate_error="unknown media cost",
    )
    monkeypatch.setattr(
        "lib.scoring.rank_providers",
        lambda *args, **kwargs: (_ for _ in ()).throw(AssertionError("must not score")),
    )
    selector = VideoSelector()
    selector._providers = lambda: [private]  # type: ignore[assignment]

    with pytest.raises(ValueError, match="unknown media cost"):
        selector.estimate_cost({
            "prompt": "x",
            "preferred_provider": "private",
            "allowed_providers": ["private"],
        })


def test_video_discovery_surfaces_and_fallbacks_omit_explicit_only_provider():
    public = _StubTool("public_video", "public")
    private = _StubTool("private_video", "private", explicit_only=True)
    selector = VideoSelector()
    selector._providers = lambda: [public, private]  # type: ignore[assignment]

    assert selector.get_status() == ToolStatus.AVAILABLE
    assert "private" not in selector.provider_matrix
    assert "private_video" not in selector.fallback_tools
    assert "private_video" not in selector.fallback_tools_for({"operation": "text_to_video"})
    assert selector.fallback_tools_for({
        "operation": "text_to_video",
        "preferred_provider": "private",
        "allowed_providers": ["private"],
    }) == []

    selector._providers = lambda: [private]  # type: ignore[assignment]
    assert selector.get_status() == ToolStatus.UNAVAILABLE


def test_exact_explicit_video_runtime_estimate_bypasses_scoring(monkeypatch):
    private = _StubTool("private_video", "private", explicit_only=True, runtime=321.0)
    monkeypatch.setattr(
        "lib.scoring.rank_providers",
        lambda *args, **kwargs: (_ for _ in ()).throw(AssertionError("must not score")),
    )
    selector = VideoSelector()
    selector._providers = lambda: [private]  # type: ignore[assignment]

    assert selector.estimate_runtime({
        "prompt": "x",
        "preferred_provider": "private",
        "allowed_providers": ["private"],
    }) == pytest.approx(321.0)


def test_explicit_video_failure_is_terminal_and_reports_no_fallbacks(monkeypatch):
    private = _StubTool("private_video", "private", explicit_only=True, execute_success=False)
    public = _StubTool("public_video", "public")
    monkeypatch.setattr(
        "lib.scoring.rank_providers",
        lambda *args, **kwargs: (_ for _ in ()).throw(AssertionError("must not score")),
    )
    selector = VideoSelector()
    selector._providers = lambda: [private, public]  # type: ignore[assignment]

    result = selector.execute({
        "prompt": "x",
        "preferred_provider": "private",
        "allowed_providers": ["private"],
    })

    assert result.success is False
    assert private.execute_calls == 1
    assert public.execute_calls == 0
    assert result.data["alternatives_considered"] == []
    assert result.data["fallback_tools"] == []


# ---------------------------------------------------------------------------
# U5: explicit OpenArt singleton pin preserves approved settings, never falls
# through to scoring/fallback, and missing controls fail before any dispatch.
# ---------------------------------------------------------------------------

def _openart_stub(**kwargs: Any) -> _StubTool:
    tool = _StubTool("openart_cli_video", "openart_cli", explicit_only=True, **kwargs)
    tool.supports.update(first_last_frame=False, native_audio=False, multiple_reference_images=False)
    tool.input_schema = {"type": "object", "additionalProperties": False, "properties": {
        "prompt": {}, "model": {"type": "string"}, "duration": {"type": "integer"},
        "aspect_ratio": {}, "resolution": {}, "image_path": {}, "operation": {}}}
    base_info = tool.get_info
    tool.get_info = lambda: {**base_info(), "model_catalog": {"qualified-model": {"level": "full"}}}  # type: ignore[method-assign]
    return tool


def _no_scoring(monkeypatch) -> None:
    monkeypatch.setattr(
        "lib.scoring.rank_providers",
        lambda *a, **k: (_ for _ in ()).throw(AssertionError("explicit pin must not score")),
    )


def _selector_body(selector: VideoSelector, inputs: dict[str, Any]):
    """Run the selector routing body without the strict-governance wrapper.

    The governed wrapper separately refuses ungoverned OpenArt pins (see
    test_ungoverned_openart_pin_is_refused_before_any_provider_call)."""
    fn = VideoSelector.execute
    while hasattr(fn, "__wrapped__"):
        fn = fn.__wrapped__
    return fn(selector, inputs)


def _openart_pin(**extra: Any) -> dict[str, Any]:
    return {"prompt": "courier hands the parcel over", "preferred_provider": "openart_cli",
            "allowed_providers": ["openart_cli"], "model": "qualified-model", "duration": "5",
            "aspect_ratio": "16:9", "resolution": "720p", **extra}


def test_openart_pin_preserves_exact_approved_settings(monkeypatch):
    _no_scoring(monkeypatch)
    openart, public = _openart_stub(), _StubTool("public_video", "public", cost=0.0)
    selector = VideoSelector()
    selector._providers = lambda: [public, openart]  # type: ignore[assignment]

    result = _selector_body(selector, _openart_pin())

    assert result.success is True and public.execute_calls == 0
    sent = openart.last_execute_inputs
    assert sent == {"prompt": "courier hands the parcel over", "model": "qualified-model",
                    "duration": 5, "aspect_ratio": "16:9", "resolution": "720p"}
    assert result.data["fallback_tools"] == [] and result.data["alternatives_considered"] == []


@pytest.mark.parametrize("model", ["unqualified-model", "fixture-model"])
def test_openart_pin_unknown_model_never_falls_through(monkeypatch, model):
    _no_scoring(monkeypatch)
    openart, public = _openart_stub(), _StubTool("public_video", "public")
    selector = VideoSelector()
    selector._providers = lambda: [public, openart]  # type: ignore[assignment]

    result = _selector_body(selector, _openart_pin(model=model))

    assert result.success is False
    assert openart.execute_calls == 0 and public.execute_calls == 0
    assert result.data["dispatch_status"] == "not_dispatched" and result.data["fallback_tools"] == []


def test_openart_pin_unavailable_never_falls_through_to_higher_provider(monkeypatch):
    _no_scoring(monkeypatch)
    openart = _openart_stub(status=ToolStatus.UNAVAILABLE)
    public = _StubTool("public_video", "public")
    selector = VideoSelector()
    selector._providers = lambda: [public, openart]  # type: ignore[assignment]

    result = _selector_body(selector, _openart_pin())

    assert result.success is False
    assert openart.execute_calls == 0 and public.execute_calls == 0
    assert result.data["fallback_tools"] == []


@pytest.mark.parametrize(("extra", "missing"), [
    ({"endpoint_requirement_id": "payoff-end", "last_image_path": "/tmp/end.png"}, "first_last_frame"),
    ({"native_audio": True}, "native_audio"),
    ({"voices": ["courier"]}, "native_audio"),
    ({"reference_image_paths": ["/tmp/a.png", "/tmp/b.png"]}, "multiple_reference_images"),
])
def test_openart_pin_missing_controls_fail_visibly_before_dispatch(monkeypatch, extra, missing):
    _no_scoring(monkeypatch)
    openart, grok = _openart_stub(), _StubTool("grok_cli_video", "grok_cli", explicit_only=True)
    selector = VideoSelector()
    selector._providers = lambda: [grok, openart]  # type: ignore[assignment]

    result = _selector_body(selector, _openart_pin(**extra))

    assert result.success is False
    assert openart.execute_calls == 0 and grok.execute_calls == 0
    assert result.data["dispatch_status"] == "not_dispatched"
    assert any(item.startswith(missing) for item in result.data["missing_controls"]) and missing in result.error
    assert result.data["fallback_tools"] == []
    # No prompt substitute: the selector never rewrites the creative prompt.
    assert "prompt" not in result.data


@pytest.mark.parametrize(("preferred", "allowed"), [
    ("openart_cli", ["grok_cli"]),
    ("grok_cli", ["openart_cli"]),
    ("openart_cli", ["openart_cli", "grok_cli"]),
])
def test_crossed_provider_scopes_fail_before_any_provider_call(monkeypatch, preferred, allowed):
    _no_scoring(monkeypatch)
    openart = _openart_stub()
    grok = _StubTool("grok_cli_video", "grok_cli", explicit_only=True)
    public = _StubTool("public_video", "public")
    selector = VideoSelector()
    selector._providers = lambda: [public, grok, openart]  # type: ignore[assignment]

    result = _selector_body(selector, _openart_pin(preferred_provider=preferred, allowed_providers=allowed))

    assert result.success is False
    assert openart.execute_calls == grok.execute_calls == public.execute_calls == 0
    assert result.data["dispatch_status"] == "not_dispatched" and result.data["fallback_tools"] == []
    assert result.data["crossed_scopes"]["preferred_provider"] == preferred


def test_real_openart_adapter_exact_model_pin_seam(monkeypatch, tmp_path):
    """The real adapter's get_info()['model_catalog'] is the only exact-model seam:
    absent catalog entry -> safe rejection; catalogued model -> exact pass-through."""
    from tools.video.openart_cli_video import OpenArtCLIVideo

    _no_scoring(monkeypatch)
    monkeypatch.setenv("OPENMONTAGE_OPENART_STATE_DIR", str(tmp_path.resolve() / "absent-state"))
    adapter = OpenArtCLIVideo()
    monkeypatch.setattr(adapter, "get_status", lambda: ToolStatus.AVAILABLE)
    calls: list[Any] = []
    monkeypatch.setattr(adapter, "execute",
                        lambda inputs: calls.append(dict(inputs)) or ToolResult(success=True, data={}))
    selector = VideoSelector()
    selector._providers = lambda: [adapter]  # type: ignore[assignment]

    assert adapter.get_info()["model_catalog"] == {}
    assert not (tmp_path / "absent-state").exists()
    result = _selector_body(selector, _openart_pin())
    assert calls == []
    assert result.success is False and result.data["dispatch_status"] == "not_dispatched"

    monkeypatch.setattr(OpenArtCLIVideo, "_model_catalog",
                        staticmethod(lambda: {"qualified-model": {"provider": "openart_cli", "modes": {}}}))
    result = _selector_body(selector, _openart_pin())
    assert result.success is True and len(calls) == 1
    # Exact approved settings pass through; the integer duration is the
    # adapter schema's declared form of the approved "5".
    expected = {k: v for k, v in _openart_pin().items()
                if k not in ("preferred_provider", "allowed_providers")}
    expected["duration"] = 5
    for key, value in expected.items():
        assert calls[0][key] == value


def test_ungoverned_openart_pin_is_refused_before_any_provider_call(monkeypatch, tmp_path):
    from lib.production_execution import ProductionGovernanceError

    monkeypatch.chdir(tmp_path)
    _no_scoring(monkeypatch)
    openart, public = _openart_stub(), _StubTool("public_video", "public")
    selector = VideoSelector()
    selector._providers = lambda: [public, openart]  # type: ignore[assignment]
    monkeypatch.setattr("subprocess.Popen", lambda *a, **k: (_ for _ in ()).throw(AssertionError("Popen")))

    with pytest.raises(ProductionGovernanceError, match="strict enrollment"):
        selector.execute(_openart_pin())
    assert openart.execute_calls == 0 and public.execute_calls == 0


# ---------------------------------------------------------------------------
# A first frame without an operation means image_to_video (otherwise an
# image-only provider is filtered out: "No video generation provider available")
# ---------------------------------------------------------------------------

def _i2v_only(name: str = "i2v_only_video") -> _StubTool:
    tool = _StubTool(name, "i2v_only", supports_image_to_video=True)
    tool.supports["text_to_video"] = False
    tool.input_schema = {"properties": {"prompt": {}, "reference_image_path": {}}}
    return tool


@pytest.mark.parametrize("key", ["reference_image_path", "reference_image_url", "image_url"])
def test_single_image_without_operation_routes_as_image_to_video(rankings, key, monkeypatch):
    monkeypatch.setattr("tools.video._shared.upload_image_fal", lambda *a, **k: "https://u/x.png")
    local = _i2v_only()
    rankings.append(_ScoreStub(local.name, local.provider, 0.9))
    selector = VideoSelector()
    selector._providers = lambda: [local]  # type: ignore[assignment]

    result = selector.execute({"prompt": "she turns", key: "frame.png"})

    assert result.success, result.error
    assert local.last_execute_inputs["operation"] == "image_to_video"
    assert "image_selector" not in selector.fallback_tools_for({"prompt": "x", key: "frame.png"})


def test_explicit_operation_is_never_overridden(rankings):
    local = _i2v_only()
    rankings.append(_ScoreStub(local.name, local.provider, 0.9))
    selector = VideoSelector()
    selector._providers = lambda: [local]  # type: ignore[assignment]

    result = selector.execute(
        {"prompt": "x", "operation": "reference_to_video", "reference_image_path": "a.png"}
    )

    assert result.success, result.error
    assert local.last_execute_inputs["operation"] == "reference_to_video"


def test_no_image_keeps_text_to_video():
    assert "image_selector" in VideoSelector().fallback_tools_for({"prompt": "x"})
