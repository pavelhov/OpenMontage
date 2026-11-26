"""Capability-level image selector that routes between generation and stock providers.

Provider discovery is automatic — any BaseTool with capability="image_generation"
is picked up from the registry.  Adding a new image provider requires only creating
the tool file in tools/graphics/; no changes to this selector are needed.

Optional per-request hooks (duck-typed, resolved with ``getattr``; tools that
don't define them keep the static behaviour):

- ``accepts_image_input(inputs) -> bool``: decides whether the tool can take a
  reference image for this request (e.g. the template/workflow it selects has
  an image input). When defined, it alone decides whether the tool stays in an
  edit request, and ``image_path`` is forwarded even if the default schema
  doesn't list it. Only ``image_path`` is covered: ``image_paths``,
  ``image_url`` and ``image_urls`` must still be declared in ``input_schema``.
- ``get_status_for(inputs) -> ToolStatus``: readiness for this request; used
  instead of ``get_status()`` when choosing a provider.
"""

from __future__ import annotations

from typing import Any

from tools.base_tool import (
    BaseTool,
    ToolResult,
    ToolRuntime,
    ToolStability,
    ToolStatus,
    ToolTier,
)


class ImageSelector(BaseTool):
    name = "image_selector"
    version = "0.2.0"
    tier = ToolTier.GENERATE
    capability = "image_generation"
    provider = "selector"
    stability = ToolStability.BETA
    runtime = ToolRuntime.HYBRID
    agent_skills = ["flux-best-practices", "bfl-api", "atlas-cloud"]

    capabilities = [
        "generate_image",
        "search_image",
        "download_image",
        "provider_selection",
        "text_to_image",
        "stock_image",
    ]
    supports = {
        "user_preference_routing": True,
        "offline_fallback": True,
        "stock_fallback": True,
    }
    best_for = [
        "preflight routing — pick the best image provider for the task",
        "switching between generated and stock images",
        "automatic fallback when preferred provider is unavailable",
    ]

    input_schema = {
        "type": "object",
        "required": ["prompt"],
        "properties": {
            "preferred_tool": {
                "type": "string",
                "description": "Exact tool name; never falls back.",
            },
            "hosting_provider": {
                "type": "string",
                "description": "Required API host, e.g. fal.ai, atlascloud, replicate.",
            },
            "prompt": {
                "type": "string",
                "description": "Image description (used as prompt for generation or query for stock)",
            },
            "negative_prompt": {
                "type": "string",
                "description": "What to avoid in the generated image. Passed to providers that support it.",
            },
            "width": {"type": "integer", "description": "Image width in pixels"},
            "height": {"type": "integer", "description": "Image height in pixels"},
            "seed": {
                "type": "integer",
                "description": "Random seed for reproducibility (generation providers only)",
            },
            "n": {
                "type": "integer",
                "description": "Number of image variations to request when supported.",
            },
            "aspect_ratio": {
                "type": "string",
                "description": "Aspect ratio hint for providers that support ratio-based generation.",
            },
            "resolution": {
                "type": "string",
                "description": "Resolution tier for providers that support named resolutions.",
            },
            "api_family": {
                "type": "string",
                "description": "Provider-specific API family hint passed through when supported.",
            },
            "model_name": {
                "type": "string",
                "description": "Provider-specific model name passed through when supported.",
            },
            "model": {
                "type": "string",
                "description": "Exact provider model id, e.g. an Atlas Cloud live model route.",
            },
            "quality": {"type": "string", "description": "Provider-specific quality, e.g. low/medium/auto for Grok Image 2.0."},
            "generation_mode": {
                "type": "string",
                "enum": ["generate", "edit", "precise_edit"],
                "default": "generate",
                "description": "Use 'edit' when providing one or more source images.",
            },
            "image_url": {
                "type": "string",
                "description": "Single source image URL for edit-capable providers.",
            },
            "image_path": {
                "type": "string",
                "description": "Single local source image path for edit-capable providers.",
            },
            "image_urls": {
                "type": "array",
                "items": {"type": "string"},
                "description": "Multiple source image URLs for compositing edits.",
            },
            "image_paths": {
                "type": "array",
                "items": {"type": "string"},
                "description": "Multiple local source image paths for compositing edits.",
            },
            "image_list": {
                "type": "array",
                "description": "Provider-specific image reference list, e.g. Kling Official Image Omni.",
            },
            "element_list": {
                "type": "array",
                "description": "Provider-specific element references, e.g. Kling Official element_id objects.",
            },
            "image_reference": {
                "type": "string",
                "description": "Provider-specific reference type, e.g. subject or face.",
            },
            "image_fidelity": {
                "type": "number",
                "description": "Provider-specific reference image fidelity hint.",
            },
            "human_fidelity": {
                "type": "number",
                "description": "Provider-specific human or face fidelity hint.",
            },
            "result_type": {
                "type": "string",
                "description": "Provider-specific result type, e.g. single or series.",
            },
            "series_amount": {
                "type": "string",
                "description": "Provider-specific series amount for image series generation.",
            },
            "watermark": {
                "type": "boolean",
                "description": "Provider-specific watermark toggle passed through when supported.",
            },
            "callback_url": {
                "type": "string",
                "description": "Provider-specific callback URL. Current OpenMontage providers still poll by default.",
            },
            "external_task_id": {
                "type": "string",
                "description": "Provider-specific idempotency/provenance task id.",
            },
            "preferred_provider": {
                "type": "string",
                "description": "Provider name or 'auto'. Valid values are discovered at runtime from the registry.",
                "default": "auto",
            },
            "allowed_providers": {
                "type": "array",
                "items": {"type": "string"},
            },
            "operation": {
                "type": "string",
                "enum": ["generate", "rank"],
                "default": "generate",
                "description": "Operation mode. 'rank' returns scored provider rankings without generating.",
            },
            "workflow_json": {
                "type": "string",
                "description": (
                    "Optional full ComfyUI workflow JSON. Routes to a custom-workflow-capable "
                    "provider (e.g. comfyui_image) based on server availability, not bundled "
                    "model readiness. Requires output_node."
                ),
            },
            "workflow_path": {
                "type": "string",
                "description": (
                    "Optional path to a ComfyUI workflow JSON file. Routes to a custom-workflow-"
                    "capable provider based on server availability. Requires output_node."
                ),
            },
            "output_node": {
                "type": "string",
                "description": "ComfyUI output node ID for a custom workflow_json/workflow_path.",
            },
            "workflow_name": {
                "type": "string",
                "description": "Optional human-readable provenance label for a custom workflow.",
            },
            "workflow_model": {
                "type": "string",
                "description": "Optional model/provenance label for a custom workflow.",
            },
            "workflow_model_stack": {
                "type": "array",
                "items": {"type": "object"},
                "description": "Optional provenance metadata for custom workflow dependencies.",
            },
            "output_path": {"type": "string"},
        },
    }

    def _providers(self) -> list[BaseTool]:
        """Auto-discover image generation providers from the registry."""
        from tools.tool_registry import registry

        registry.ensure_discovered()
        return [
            t
            for t in registry.get_by_capability("image_generation")
            if t.name != self.name
        ]

    @property
    def fallback_tools(self) -> list[str]:
        """Dynamically built from automatically routable providers."""
        return [t.name for t in self._automatic_candidates()]

    def fallback_tools_for(self, inputs: dict[str, Any]) -> list[str]:
        """Return input-aware fallbacks without exposing explicit-only routes."""
        if self._exact_explicit_candidate(inputs, self._providers()) is not None:
            return []
        return [t.name for t in self._filter_candidates(inputs, self._providers())]

    @property
    def provider_matrix(self) -> dict[str, dict[str, str]]:
        """Built at runtime from each provider's best_for field."""
        matrix = {}
        for tool in self._automatic_candidates():
            strength = ", ".join(tool.best_for) if tool.best_for else tool.name
            matrix[tool.provider] = {"tool": tool.name, "strength": strength}
        return matrix

    def get_status(self) -> ToolStatus:
        if any(tool.get_status() == ToolStatus.AVAILABLE for tool in self._automatic_candidates()):
            return ToolStatus.AVAILABLE
        return ToolStatus.UNAVAILABLE

    def estimate_cost(self, inputs: dict[str, Any]) -> float:
        candidates = self._filter_candidates(inputs, self._providers())
        if not candidates:
            return 0.0
        explicit = self._exact_explicit_candidate(inputs, candidates)
        if explicit is not None:
            return explicit.estimate_cost(self._normalize_model_input(explicit, inputs))
        tool, _ = self._select_best_tool(inputs, candidates, self._prepare_task_context(inputs))
        return tool.estimate_cost(self._normalize_model_input(tool, inputs)) if tool else 0.0

    @staticmethod
    def _normalize_model_input(tool: BaseTool, inputs: dict[str, Any]) -> dict[str, Any]:
        """Use the same provider model for quotes and generation."""
        adapted = dict(inputs)
        props = getattr(tool, "input_schema", {}).get("properties", {})
        if "model_name" in adapted and "model" in props and "model" not in adapted:
            adapted["model"] = adapted["model_name"]
        return adapted

    def estimate_runtime(self, inputs: dict[str, Any]) -> float:
        candidates = self._filter_candidates(inputs, self._providers())
        if not candidates:
            return 0.0
        explicit = self._exact_explicit_candidate(inputs, candidates)
        if explicit is not None:
            return explicit.estimate_runtime(inputs)
        tool, _ = self._select_best_tool(inputs, candidates, self._prepare_task_context(inputs))
        return tool.estimate_runtime(inputs) if tool else 0.0

    def execute(self, inputs: dict[str, Any]) -> ToolResult:
        import logging
        from lib.scoring import rank_providers

        logger = logging.getLogger(__name__)
        task_context = self._prepare_task_context(inputs)
        rank_mode = inputs.get("operation") == "rank"
        providers = self._providers()
        candidates = self._filter_candidates(inputs, providers, rank_mode=rank_mode)

        # Rank mode — return scored provider rankings without generating
        if inputs.get("operation") == "rank":
            # Explicit-only providers are intentionally absent from automatic
            # ranking. An exact singleton pin is different: surface the chosen
            # provider for preflight, but do not score it (which could mistake
            # an unknown cost for zero) or invoke the provider.
            explicit = self._exact_explicit_candidate(
                inputs,
                self._filter_candidates(inputs, providers),
            )
            if explicit is not None:
                return ToolResult(
                    success=True,
                    data={
                        "rankings": [self._explicit_pin_ranking(explicit)],
                        "explanation": f"{explicit.name}: explicitly pinned; not scored",
                        "normalized_task_context": task_context,
                    },
                )
            rankings = rank_providers(candidates, task_context)
            return ToolResult(
                success=True,
                data={
                    "rankings": self._serialize_rankings(candidates, rankings),
                    "explanation": "\n".join(r.explain() for r in rankings[:5]),
                    "normalized_task_context": task_context,
                },
            )

        # Normal generation — use scored selection
        explicit_route = self._exact_explicit_candidate(inputs, candidates) is not None
        tool, score = self._select_best_tool(inputs, candidates, task_context)
        if tool is None:
            return ToolResult(
                success=False,
                data=(
                    {"alternatives_considered": [], "fallback_tools": []}
                    if explicit_route else {}
                ),
                error="No image provider available.",
            )

        # Adapt input keys: stock tools use 'query' while generators use 'prompt'
        adapted = self._normalize_model_input(tool, inputs)
        if hasattr(tool, "input_schema"):
            props = tool.input_schema.get("properties", {})
            if "query" in props and "query" not in adapted:
                adapted["query"] = adapted.get("prompt", "")
            # Normalize the selector's shared reference-image inputs for
            # providers whose native contract accepts an ``images`` array.
            # Providers that also accept the canonical reference fields (e.g.
            # SchemaMedia adapters) encode them themselves; copying them into
            # ``images`` too would submit duplicate refs and raw local paths.
            canonical_refs = ("image_path", "image_paths", "image_url", "image_urls")
            if (
                "images" in props
                and "images" not in adapted
                and not any(k in props for k in canonical_refs)
            ):
                refs = list(adapted.get("image_paths") or []) + list(
                    adapted.get("image_urls") or []
                )
                refs += [
                    adapted[k] for k in ("image_path", "image_url") if adapted.get(k)
                ]
                if refs:
                    adapted["images"] = refs
            # model_name -> model is handled by _normalize_model_input so
            # quotes and generation use the same provider model.
            if "n" in adapted and "number_of_images" in props:
                adapted["number_of_images"] = adapted["n"]
            if "n" in adapted and "num_images" in props and "num_images" not in adapted:
                adapted["num_images"] = adapted["n"]

        # Strip selector-only keys that downstream tools don't understand
        adapted.pop("preferred_provider", None)
        adapted.pop("allowed_providers", None)
        adapted.pop("preferred_tool", None)
        adapted.pop("hosting_provider", None)

        # Pass through generation params only to tools that accept them.
        if hasattr(tool, "input_schema"):
            props = dict(tool.input_schema.get("properties", {}))
            accepts_image = getattr(tool, "accepts_image_input", None)
            if accepts_image is not None and accepts_image(adapted):
                props.setdefault("image_path", {})
            stripped = []
            for passthrough_key in (
                "negative_prompt",
                "width",
                "height",
                "seed",
                "n",
                "aspect_ratio",
                "resolution",
                "generation_mode",
                "image_url",
                "image_path",
                "image_urls",
                "image_paths",
                "image_list",
                "element_list",
                "api_family",
                "model_name",
                "model",
                "image_reference",
                "image_fidelity",
                "human_fidelity",
                "result_type",
                "series_amount",
                "watermark",
                "callback_url",
                "external_task_id",
                "workflow_json",
                "workflow_path",
                "output_node",
                "workflow_name",
                "workflow_model",
                "workflow_model_stack",
            ):
                if passthrough_key in adapted and passthrough_key not in props:
                    stripped.append(f"{passthrough_key}={adapted.pop(passthrough_key)}")
            if stripped:
                logger.warning(
                    "image_selector: stripped unsupported params for %s: %s",
                    tool.name,
                    ", ".join(stripped),
                )

        result = tool.execute(adapted)
        if explicit_route:
            result.data["alternatives_considered"] = []
            result.data["fallback_tools"] = []
        if result.success:
            result.data.setdefault("selected_tool", tool.name)
            result.data["selected_provider"] = tool.provider
            result.data["selection_reason"] = (
                score.explain() if score else f"Selected {tool.provider} ({tool.name})"
            )
            if score:
                result.data["provider_score"] = score.to_dict()
            result.data.update(self._tool_context_payload(tool))
            if not explicit_route:
                result.data["alternatives_considered"] = [
                    t.name for t in candidates
                    if t.name != tool.name and t.get_status().value == "available"
                ]
                result.data.setdefault("fallback_tools", self.fallback_tools_for(inputs))
        return result

    def _select_best_tool(
        self,
        inputs: dict[str, Any],
        candidates: list[BaseTool],
        task_context: dict[str, Any],
    ) -> tuple[BaseTool | None, object]:
        """Select the best provider using scored ranking."""
        from lib.scoring import rank_providers

        candidates = self._filter_candidates(inputs, candidates)

        explicit = self._exact_explicit_candidate(inputs, candidates)
        if explicit is not None:
            return (explicit, None) if self._tool_selectable(explicit, inputs) else (None, None)

        rankings = rank_providers(candidates, task_context)

        preferred = inputs.get("preferred_provider", "auto")

        tool_by_name: dict[str, BaseTool] = {}
        for tool in candidates:
            if tool.name not in tool_by_name and self._tool_selectable(tool, inputs):
                tool_by_name[tool.name] = tool

        if preferred != "auto":
            for score_item in rankings:
                if (
                    score_item.provider == preferred
                    and score_item.tool_name in tool_by_name
                ):
                    return tool_by_name[score_item.tool_name], score_item

        for score_item in rankings:
            if score_item.tool_name in tool_by_name:
                return tool_by_name[score_item.tool_name], score_item

        return None, None

    def _prepare_task_context(self, inputs: dict[str, Any]) -> dict[str, Any]:
        from lib.scoring import normalize_task_context

        return normalize_task_context(
            inputs.get("task_context", {}),
            prompt=inputs.get("prompt", ""),
            capability=self.capability,
            operation=inputs.get(
                "generation_mode", inputs.get("operation", "generate")
            ),
        )

    @staticmethod
    def _tool_context_payload(tool: BaseTool) -> dict[str, Any]:
        info = tool.get_info()
        return {
            "selected_tool_agent_skills": info.get("agent_skills", []),
            "required_agent_skills": info.get("agent_skills", []),
            "selected_tool_usage_location": info.get("usage_location"),
            "selected_tool_best_for": info.get("best_for", []),
        }

    def _serialize_rankings(
        self, candidates: list[BaseTool], rankings: list[object]
    ) -> list[dict[str, Any]]:
        tool_by_name = {tool.name: tool for tool in candidates}
        serialized: list[dict[str, Any]] = []
        for score in rankings:
            item = score.to_dict()
            tool = tool_by_name.get(score.tool_name)
            if tool:
                info = tool.get_info()
                item["agent_skills"] = info.get("agent_skills", [])
                item["usage_location"] = info.get("usage_location")
                item["best_for"] = info.get("best_for", [])
                item["supports"] = info.get("supports", {})
                item["status"] = str(tool.get_status())
            serialized.append(item)
        return serialized

    @staticmethod
    def _explicit_pin_ranking(tool: BaseTool) -> dict[str, Any]:
        """Serialize an exact explicit-only pin without sending it to scoring."""
        info = tool.get_info()
        supports = info.get("supports", getattr(tool, "supports", {}))
        cost_preestimate = supports.get("cost_preestimate")
        return {
            "tool_name": tool.name,
            "provider": tool.provider,
            "weighted_score": None,
            "selection_mode": "explicit_pin",
            "cost_estimate_status": (
                "unknown" if cost_preestimate is False else "not_evaluated"
            ),
            "estimated_cost_usd": None,
            "agent_skills": info.get("agent_skills", []),
            "usage_location": info.get("usage_location"),
            "best_for": info.get("best_for", []),
            "supports": supports,
            "status": str(tool.get_status()),
        }

    def _filter_candidates(
        self,
        inputs: dict[str, Any],
        candidates: list[BaseTool],
        *,
        rank_mode: bool = False,
    ) -> list[BaseTool]:
        from tools.provider_routing import filter_explicit_route

        allowed = self._allowed_provider_set(inputs)
        if allowed:
            candidates = [tool for tool in candidates if tool.provider in allowed]

        candidates = [
            tool for tool in candidates
            if not self._is_explicit_only(tool)
            or (
                not rank_mode
                and self._is_exact_provider_pin(inputs, tool.provider)
            )
        ]

        candidates = filter_explicit_route(inputs, candidates)
        exact_model = inputs.get("model") or inputs.get("model_name")
        if exact_model:
            model_matches = [
                tool
                for tool in candidates
                if exact_model
                in getattr(tool, "input_schema", {})
                .get("properties", {})
                .get("model", {})
                .get("enum", [])
                or exact_model in tool.get_info().get("model_catalog", {})
            ]
            # An exact model is a routing constraint: never substitute a
            # different model when nothing serves the requested one.
            candidates = model_matches

        # A caller-supplied custom workflow is provider-specific (ComfyUI graph
        # JSON). Route it only to custom-workflow-capable providers whose server
        # is reachable — bundled-model readiness is irrelevant in that case.
        if self._has_custom_workflow(inputs):
            return [t for t in candidates if self._custom_workflow_eligible(t, inputs)]

        wants_edit = (
            inputs.get("generation_mode") == "edit"
            or inputs.get("image_url")
            or inputs.get("image_path")
            or inputs.get("image_urls")
            or inputs.get("image_paths")
        )
        if not wants_edit:
            return candidates

        filtered: list[BaseTool] = []
        for tool in candidates:
            # Template tools decide per request: the ``workflow`` input can pick
            # an edit template even when the default one is text-only.
            accepts_image = getattr(tool, "accepts_image_input", None)
            if accepts_image is not None:
                if accepts_image(inputs):
                    filtered.append(tool)
                continue
            props = getattr(tool, "input_schema", {}).get("properties", {})
            supports = getattr(tool, "supports", {})
            if supports.get("image_edit") or any(
                key in props
                for key in (
                    "image",
                    "images",
                    "image_url",
                    "image_path",
                    "image_urls",
                    "image_paths",
                )
            ):
                filtered.append(tool)
        return filtered

    def _automatic_candidates(self) -> list[BaseTool]:
        return [tool for tool in self._providers() if not self._is_explicit_only(tool)]

    @staticmethod
    def _is_explicit_only(tool: BaseTool) -> bool:
        return bool(getattr(tool, "supports", {}).get("explicit_selection_only"))

    @staticmethod
    def _allowed_provider_set(inputs: dict[str, Any]) -> set[str]:
        values = inputs.get("allowed_providers") or []
        if not isinstance(values, (list, tuple, set, frozenset)):
            values = [values]
        return {
            value.strip()
            for item in values
            if (value := str(item).strip())
        }

    def _is_exact_provider_pin(
        self,
        inputs: dict[str, Any],
        provider: str,
    ) -> bool:
        preferred = inputs.get("preferred_provider", "auto")
        return preferred == provider and self._allowed_provider_set(inputs) == {provider}

    def _exact_explicit_candidate(
        self,
        inputs: dict[str, Any],
        candidates: list[BaseTool],
    ) -> BaseTool | None:
        preferred = inputs.get("preferred_provider")
        return next(
            (
                tool for tool in candidates
                if tool.provider == preferred
                and self._is_explicit_only(tool)
                and self._is_exact_provider_pin(inputs, tool.provider)
            ),
            None,
        )

    @staticmethod
    def _has_custom_workflow(inputs: dict[str, Any]) -> bool:
        return bool(inputs.get("workflow_json") or inputs.get("workflow_path"))

    def _custom_workflow_eligible(self, tool: BaseTool, inputs: dict[str, Any]) -> bool:
        """Whether a tool can run the caller-supplied custom workflow.

        Eligibility is based on server availability, not bundled-model readiness:
        a provider qualifies when it advertises ``custom_workflow`` support, an
        ``output_node`` is supplied, and its backend is reachable (status is not
        UNAVAILABLE).
        """
        if not self._has_custom_workflow(inputs):
            return False
        if not inputs.get("output_node"):
            return False
        supports = getattr(tool, "supports", {})
        if not supports.get("custom_workflow"):
            return False
        return tool.get_status() != ToolStatus.UNAVAILABLE

    def _tool_selectable(self, tool: BaseTool, inputs: dict[str, Any]) -> bool:
        """A provider is selectable if it is AVAILABLE, or if it can serve a
        caller-supplied custom workflow even while bundled models report DEGRADED."""
        status_for = getattr(tool, "get_status_for", None)
        status = status_for(inputs) if status_for else tool.get_status()
        if status == ToolStatus.AVAILABLE:
            return True
        return self._custom_workflow_eligible(tool, inputs)
