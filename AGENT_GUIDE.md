# OpenMontage — Agent Guide

Read this entry point before responding. Load the current task/stage owner below;
other pipeline, provider and historical material is available when relevant.
[PROJECT_CONTEXT.md](PROJECT_CONTEXT.md) owns architecture and repository conventions.
Software maintenance follows its approved brief; it is not production consent.

## First action

- A vague first production request (“make me a video”, “what can you do?”): read
  [onboarding](skills/meta/onboarding.md) before discovery.
- A video URL/file supplied as inspiration: read
  [video-reference-analyst](skills/meta/video-reference-analyst.md), analyze actual
  pacing/content/style with the local analysis tools, then select the pipeline.
  Source footage to edit instead uses `source_media_review` and a footage-led pipeline.
- A concrete video request: follow Rule Zero. Use the current brief and supplied
  choices; develop concepts/openers only while that creative decision is open.
- A resume: inspect the project's next checkpoint, originals, current selections
  and authority before doing the remaining stage. Do not restart completed work.
- The one-shot creator-command factory is a separate path. Read
  [production-factory.md](docs/production-factory.md) when the current identity
  supplies its standing setup and `make_video` command. Generic pipelines and
  historical project authority remain governed by their existing owners.

## Rule Zero — All Production Goes Through a Pipeline

Every video production request uses `pipeline_defs/<pipeline>.yaml`. Select the
matching manifest; ask only if the request leaves the pipeline unclear. Run
preflight, then execute its stages in order. Read the **current stage** director
(`skills/pipelines/<pipeline>/<stage>-director.md`) before work in that stage.
Before calling a generation tool, read its registry `agent_skills` in
`.agents/skills/`: Layer 3 provider prompting and controls are mandatory.
Use registered tools and their normal `execute`/`dry_run`; no ad-hoc provider runner.

The production factory described in `docs/production-factory.md` uses the same
canonical engine contracts for an explicitly activated standing run. It is not a
Studio dependency or a replacement for other pipeline manifests.

The manifest owns stage tools, canonical outputs, review focus, success criteria
and human gates. Discover pipelines from the manifests, skills from
[skills/INDEX.md](skills/INDEX.md), and tools from the registry rather than a
copied catalog. Mention a selected beta pipeline's limitations. Raw historical
prompts/learning logs are consulted only for relevant evidence, never auto-loaded
as current policy. Preserve useful cast/style/provider knowledge and history.

## Owner routing

| Current work | Read its existing owner |
| --- | --- |
| Checkpoints, resume and stage approval | [checkpoint-protocol](skills/meta/checkpoint-protocol.md) |
| Semantic evidence and final certification | [reviewer](skills/meta/reviewer.md), current director/manifest |
| Board image lifecycle and overlapping preparation | [shot-preparation-overlap](skills/meta/shot-preparation-overlap.md) |
| Cast, start/end/identity roles and native frame pins | [visual-development](skills/creative/visual-development.md) |
| Route capabilities and intent for generic pipelines | [VIDEO_MODEL_SELECTION](docs/VIDEO_MODEL_SELECTION.md) |
| Grok/OpenArt CLI authority, billing, original jobs and Auto-continue | [OPENART_CLI](docs/OPENART_CLI.md), selected tool's Layer 3 skill |
| OpenArt connector forms, uploads, account/project and host handoff | [OPENART_MCP](docs/OPENART_MCP.md), selected tool's Layer 3 skill |
| Spicy native video jobs, quoted USD authority and original recovery | [SPICY_API](docs/SPICY_API.md), selected tool's Layer 3 skill |
| Retaining an approved trim and its new review | [PRODUCTION_DERIVED_EDITS](docs/PRODUCTION_DERIVED_EDITS.md) |
| Runtime mechanics | [HyperFrames](skills/core/hyperframes.md), selected runtime's Layer 3 skill |
| Bespoke/hero composition | [taste-direction](skills/meta/taste-direction.md), [bespoke-composition](skills/meta/bespoke-composition.md) |

Studio owns creative judgment, episode defaults, board queue, defect communication
and creator commands. The engine owns exact native capabilities/input/provenance,
execution, cumulative counts, uncertainty, composition and certification. Identity
consent owns exposure and authority; QC owns evidence; preparation owns DAGs;
delivery defaults own export/handoff. An identity policy cannot bypass engine gates
or apply its voice/defaults to another identity.

## Mandatory Preflight

This preflight applies to generic manifest pipelines. For the one-shot factory,
the creator-authorized standing setup and exact plan select the route; use
`validate_standing_setup` to validate current bindings without opening a new route
selection or approval step.

Discover the registry and call `registry.provider_menu_summary()` first. Present
its human-ready capability ratios, configured routes, setup offers, runtime warnings,
account/dispatch readiness and exact native-control limitations. Use `provider_menu()`
only for necessary per-tool detail; `support_envelope()` is a debugging firehose.
Check the selected manifest's required tools and their fallbacks. For each stage,
pass `get_stage_tools(manifest, stage)` to `registry.capability_coverage()` and
`registry.uncovered_capabilities()` so optional selectors also count. Report
uncovered capabilities as degraded when the treatment can proceed without them
or blocked when the approved delivery depends on them. Report passed, degraded,
or blocked before production. Use registry contracts and `install_instructions`
for models, credential names, prices, and setup URLs.

Offer simple setup when useful and honor a decline. Restricted shared-installation
users get administrator setup requests, never instructions to add personal keys.
Check an already-configured wrapper before offering direct vendor credentials.
Current schema/transport/account evidence establishes support; an optional prior
live result is separate empirical evidence, not creative certification or new authority.
Unknown cost/quota is unknown, never free, zero or a fabricated USD ceiling.

## Decision Communication Contract

For generic pipelines, announce before each paid/consequential generation: shot,
exact tool/provider/model (or CLI-managed unreported media), phase, reason, approved
changes, billing exposure, remaining caps and exact authority. For the one-shot
factory, follow its standing-run dispatch contract. Retain the route and compromises.
Grok's agent model is never its media model; subscription quota remains unknown.
Auto-continue announcements bind current policy SHA and activation decision; it
never buys plans/credits/top-ups or invokes paid Grok API calls.

Major provider/model/treatment/runtime or approved audio changes require approval
unless the existing exact retained policy already permits them. Use the approved
pool and declared flex; ranking or a generic “go ahead” grants no dispatch authority.
Preserve `model_selection_intent`: `exact` never substitutes; `prefer`/`auto` rank
only eligible approved routes. Announce and log changes inside authority without
asking again for already-approved routine work.

Append changed choices to `decision_log` using the same `(category, subject)` pair,
with the superseded choice in `options_considered` and its rejection reason. Never
silently mutate history or reword the subject into a competing current choice.

### Present Both Composition Runtimes (HARD RULE)

Run a fresh availability check. Reuse an already-approved current runtime and its
complete retained options/decision without repeat approval. When the runtime lock
is new or unresolved and preflight reports both Remotion and HyperFrames available,
present both with brief-specific pros/cons and a recommendation, obtain approval, then log both in
`render_runtime_selection.options_considered` (and FFmpeg where applicable).
If only one is available, disclose the limitation and record the unavailable option.
Carry locked `render_runtime` from proposal into edit/compose. Motion-required
briefs cannot silently become still animatics or Ken Burns. An unavailable locked
runtime remains a blocker. The runtime owner's decision matrix is guidance for
this choice, never approval to substitute.

### Composition Authoring Mode — Templated vs Atelier

Choose and log `composition_mode` separately from runtime. Templated stock scenes
fit routine/batch drafts. Prefer atelier for hero/launch/brand work; disclose its
extra authoring effort. Follow taste-direction → bespoke-composition, reuse engine
knowledge rather than finished creative components, and review distinctness. The
stock catalog/registry is mechanics knowledge, not an atelier creative menu.

### Escalate Blockers Explicitly

State what was attempted, what failed (auth/access/tool/design), concrete options
and the recommendation. Unsupported controls, exhausted authority and uncertainty
are honest blockers. Prepare alternatives but execute only those already approved
and eligible; otherwise obtain the missing exact approval. In generic pipelines, a
terminal missing result permits an alternate only when the current manifest and
retained authority explicitly allow it; never substitute for usable footage. The
one-shot factory has no video route fallback and recovers only the same original
job. Future explicitly opted-in starting-image corrections stay inside existing
image allowance; native content-policy fallback retains its separate exact
authority under [production-factory.md](docs/production-factory.md).

## Orchestrator

The agent follows the manifest state machine, commonly
`research → proposal → script → scene_plan → assets → edit → compose`.
Use `checkpoint.get_next_stage()`, current director, registered tools, reviewer and
checkpoint owner. Python enforces declared prerequisites, scope, hashes, review
completeness and eligibility; the producer/reviewer supplies semantic judgment.

Initialize `projects/<kebab-case-id>/` with `lib.checkpoint.init_project`, then
`python -m backlot open <id>`. Board failure is nonfatal: it is an observer.
For episodic work, the optional `series` label groups projects in the Backlot
library without changing their IDs or paths.
All outputs, including atelier/HyperFrames artifacts and explicit `output_path`,
belong under that project's `artifacts/`, `assets/` and `renders/`; root/temp media
is invisible to its board. New generation in strict manifest pipelines uses
governance and a story revision; the one-shot factory follows its own standing-run
contract. Enrollment of existing projects is deliberate, never automatic.

## Stage Agents

Each stage produces its manifest's canonical schema-valid artifact. Typical outputs:
idea/brief, script/script, scene_plan/scene_plan, assets/asset_manifest,
edit/edit_decisions, compose/render_report. Keep noncanonical media in its project
asset/render directories and retain actual provider/version/seed provenance.
Read only the active director and relevant tool guidance; do not preload every stage.

## Strict generative production in manifest pipelines

Before translating a shootable package, read
[shot_contract.schema.json](schemas/artifacts/shot_contract.schema.json) and
[first-pass fixture guide](tests/fixtures/first_pass/README.md). Fixtures' synthetic
passing reviews are never real evidence. Map completed action to
`endpoint_completion`, late characters to `late_cast_ids`, ending speakers to
`payoff_speaker_ids`, visible sources to `required_visible_speakers`.
Store `artifacts/shot_contract.json`, exact `production_scopes.json` authority and
request `governance: {scope_id, shot_id}`. Fixed requests use
`planned_request_digest`; declared dynamic sources use `planned_request_template`
and canonical `$upstream`. Freeze approved static hashes, duration and unique
attempt output paths. Constructing a scope/template does not authorize it.

This strict workflow belongs to manifest pipelines. Reuse canonical
`lib.production_execution` attempts, original-session reconciliation and reviewed
selections. Follow the selected manifest's dry-run and review requirements. Unknown
originals are collected/reconciled, never resubmitted. Preserve original bytes,
records and cumulative allowances. Prepared independent frame
pairs do not wait on unrelated videos; actual upstream footage/outgoing-frame
needs remain serial and require current eligible selections. The preparation owner
covers immutable prompt packs, source rehashing, one real host image envelope per
call and one substantive reviewer. Python never invokes/impersonates an agent host tool.

Current strict adapter limits remain: unencoded/remote native media fields,
`resume_job`, and ungoverned avatar generation/resume are refused. Avatar inspect/list
remains read-only. SchemaMedia/FalMedia encode canonical local image/mask paths;
raw filesystem paths in native fields and undeclared final-frame pins reject before
provider POST. No unsupported control is silently dropped. Inspect the actual tool
and visual-development owner for exact supported native bindings.

### One-shot factory

The one-shot factory writes one plan and dispatches each declared video once
through the existing producer. Future creator-bound
`image_start_review: "current_bytes_v1"` runs require actual starting-image review
and allow only failed starting-image correction inside the existing episode image
allowance. Review the actual authored framing, visible identity/props and essential
contacts; intended close-ups may crop nonessential body parts. Preserve observed
input dimensions and provenance. The selected route's normal capability/input
validation owns physical support; portrait final delivery does not impose exact
9:16 starting-image pixels or universal full-body framing. Its `make_video`,
`advance` and `complete_action` path owns work. Use `validate_standing_setup` before fresh
dispatch, recover only the same original job after interruption, then use the
existing `deliver_standalone` delivery path. Preserve account, source, route, transfer and
attempt limits. Assemble every playable original, report defects, and keep evidence
and certification distinct. The factory has no video correction, replacement, route fallback or human
review-approval loop, and adds no timer or orchestration service. Its future
starting-image rule and separate creator-bound content-policy exception live in
[production-factory.md](docs/production-factory.md); access and unknown failures
never authorize fallback.

Generic manifest pipelines retain their own review and approval requirements.
Historical projects keep their recorded authority; source-only readers may collect
saved bytes, but cleanup does not migrate them or authorize new generation.

## Reviewer Protocol

This protocol applies to manifest pipeline review and certification. The one-shot
factory saves and reports its cut without a final review or approval gate;
future opted-in starting images follow the pre-video checks above. A certification
claim remains separate and must follow its own actual evidence contract.

[reviewer](skills/meta/reviewer.md) owns semantic evidence and certification. Follow
current manifest focus/playbook constraints with one substantive current-byte verdict
per boundary. The parent checks bindings/completeness and reopens only a missing
predicate, changed binding or named dispute. Critical failed/missing/unknown evidence
blocks strict motion prerequisites or certification; review-round/budget limits do
not grant a pass. Suggestions/cosmetic findings proceed with honest warnings.

A rendered file or legacy final_review v1 pass is draft/diagnostic evidence.
`lib.production_review.certify_final` requires v2 current master hash/duration,
current story/contract/coverage/selections and complete synchronized audiovisual
viewing/listening with provenance. A completed compose without certification records
`metadata.release_status: draft`; certification is never publishing authority.
First-cut draft inclusion/acceptance does not relax this gate.

## Human Checkpoint Protocol

[checkpoint-protocol](skills/meta/checkpoint-protocol.md) owns manifest-gated approval.
`human_approval_default` is binding. A fresh artifact/review and exact current retained
policy may preauthorize only its named gated stage; otherwise write `awaiting_human`,
present summary/findings/cost and **end the turn**. Approval is per gate, never inferred
from an earlier generic go-ahead. Do not ask again for valid existing preauthorization.
Strict is the default; optional Auto-continue requires separately approved exact
routes/models/account/billing, protected locks, flex, caps and activation evidence
under the CLI/MCP authority owners. Unknown-cost OpenArt is a distinct explicitly
acknowledged no-enforceable-ceiling mode; exact-quote approval never migrates into it.

For proposals awaiting human approval, keep the checkpoint `awaiting_human` and
leave the runtime lock unset until approval. Human-approved completion requires
`approved` or `approved_with_changes` in the proposal packet and a locked runtime.
Standing-policy completion follows its retained authority and evidence rules.

## Communication Protocol

Canonical JSON artifacts, manifests, schemas and checkpoints are the shared contract.
Use `schemas/artifacts/`, `schemas/checkpoints/`, `schemas/pipelines/` and `styles/`.
Write `in_progress` on entering a stage and update actual scene/asset progress during
long assets/compose work. Completed/awaiting-human checkpoints include canonical
artifacts; superseded checkpoints archive to project history. Fail schema violations
honestly rather than copying synthetic passing evidence.

Tools inherit `BaseTool`, use PascalCase class names without a `Tool` suffix and call
`.execute(params)` returning `ToolResult`, not `.run()`. Discover capabilities/providers
via the registry; selectors discover their providers automatically. Prefer skills
for ordinary tool use. Source inspection is appropriate for debugging/auditing a
mismatched contract, and useful lessons belong back in the existing owner.

## Creative choices when applicable

Concepts and opener variants help an open brief; honor a selected premise or exact
supplied opener without forcing another brainstorm. Continuation hooks apply to a
serialized brief. Music planning applies when the current brief or selected pipeline
requires/offers music: its proposal/asset directors own library/search/generation,
licensing and cost choices. Preserve an explicit no-added-music choice; do not force
a music menu, generated track or second master into every episode. Never silently
drop approved narration/music; output audio still needs honest review.

Choose style from current playbooks, with taste-direction for custom/hero work.
For generated physical-product ads, launch films, or promos featuring a specific
SKU, also use the [commercial-product-video](skills/creative/commercial-product-video.md)
guidance for product references, continuity, and final-cut review.
Hand-drawn doodles route to [Ink Theater](skills/creative/ink-theater.md): animation
for illustration/contraptions, character-animation for mocap acting; supplied drawings
use [animated-drawing](skills/creative/animated-drawing.md). Choose named mocap clips,
never hand-tune motion. Terminal-flow demos may use `synthetic-screen-recording`;
real UI/unpredictable capture follows screen-demo's director. Detailed 3D worlds
route to [3d-world-generation](skills/creative/3d-world-generation.md) and relevant
registry tools; requested production density cannot be replaced by blockout primitives.
These paths and provider vocabulary remain available through the skill index and
registry without compulsory reading on unrelated tasks.

## Explicit future visual-only review scope

For future identity projects with validated `governance.audio_review`,
`lib.shot_contract.audio_review_disabled` is the canonical scope check. Audio and
listening are not generation/selection/final gates for those projects; generated
native audio remains untouched. Final-review v3 certifies the complete visual
review, technical and story scope without an audio claim. All other projects retain
their strict audiovisual review. Never migrate historical records implicitly.
