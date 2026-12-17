# One-shot production factory

This is the compact creator-command path for an identity with an explicitly
authorized standing setup. It reuses the existing OpenMontage project, records,
producer and delivery owners. It does not replace pipeline manifests for other
projects. Generic pipelines keep their own stage, review, approval and route rules.

## Offline inspection

Use `lib.production_execution.preview_offline_step(project_dir)` for a local
read-only rehearsal. It reports a category, kind and SHA-256 of the next
action and never exposes the actual action, payload, host envelope or receipt.
It does not reserve, begin, download or dispatch. Its output is deliberately
invalid as input to `complete_action`. A mechanical step in `advance` may consume
an original begin or perform a transfer. Keep both mutation methods outside
the rehearsal. Any later live route still needs its own admission and account
checks before the actual invocation, including separate transfer controls.

On restart with an unanswered native image, retain its exact receive action.
When no motion is active or the CLI startup is uncertain, that receive comes
before automatically preparing another board. Ready independent motion still
proceeds. During a confirmed pending OpenArt poll, independent board preparation
may overlap. A later reply belongs to its original call ID even if the current
step has changed. Never re-issue a consumed envelope to regain its response.

## Contract

The producer writes one complete plan, prepares its declared images, requests one
video per planned slot, collects those original jobs and assembles the playable
results in story order. Follow the action returned by `make_video`, `advance` or
`complete_action` immediately: once a clip's declared images and applicable starting-image observations are ready, prepare
and dispatch it before unrelated boards, then prepare other images while originals
render. Do not wait for every episode image before the first video request.
Retain each full host response directly with the existing receipt helper; surface
only its ID, saved path and status. Do not print encoded media or repeat full
receipt/status inventories between actions. Save each reply under its attempt ID
and check that the write succeeded before importing it.
Each clip uses every declared supported image input. Adjacent shots
may share prepared boundary-photo bytes when that is what the plan declares; this
does not make an unsupported native frame pin available. Unsupported required
controls block the affected slot before dispatch.

Before image prompt authoring, obtain the exact selected-route answer from
`registry.describe_video_inputs(provider, model=None, mode=None, operation=None)`
or reuse its verified answer while model, mode, operation, connection and relevant
form/adapter are unchanged. Mutable account readiness and applicable quotes still
follow their existing admission/dispatch checks. The read-only answer describes
start/end pins, timed middle frames and untimed references, requiredness, known limits, timing rules and
exact native schema/readiness provenance. Missing maxima remain explicitly unknown.
Declare useful images only; optional capacity is not a requirement to fill.

For one reference-guided whole-story request, author one shot with the route's
supported total duration and the timestamped internal cuts in its action text.
Declare the useful ordered set of `reference_image` consumers; descriptive source
filenames and the actual upload receipt labels retain their identities. Internal
cuts are instructions within this one original, not additional video slots.
Native references guide objects/cast/style rather than pinning exact cut frames.
The optional single-video `quoted_credit_budget` policy retains a creator budget
against an exact host-observed connector quote before scope admission; its shape
and honest price/ceiling distinction are owned by [OPENART_MCP](OPENART_MCP.md).

The compact package's `payoff_asset_id` is optional. A reference-guided story can
use only existing character references with `boards: []` and explicit native
consumers; no payoff-design image or image generation is required. Plan useful
missing images eagerly using the existing
[inventory and prompt-pack method](../skills/creative/visual-development.md#current-board-inventory-and-prompt-pack),
within the selected route and current call authority. A deliberately planned
payoff board still keeps its explicit asset binding and story role. If
`payoff_asset_id` is supplied, it must name a declared `payoff_board`.
Generic manifest contracts retain their required payoff bindings.

The compact package supports optional shot `roles` entries with `asset_id`,
canonical `role` (`start_frame`, `end_frame`, `timed_keyframe` or `reference_image`)
and `time_seconds` for a `timed_keyframe`. Explicit roles replace
the default local-board consumers. Reuse an existing asset ID to share a boundary
between shots without a second image generation; a shot consuming existing nodes
may have `boards: []`. A semantic payoff board is a literal end pin only through
an explicit `end_frame` consumer. Source identity references remain distinct from
native reference consumers. `build_video_request_templates(package, settings)`
derives native requests from these bindings and rejects unsupported roles/settings
before image attempts. Keep one authored plan and no duplicate binding manifest.
An omitted compact `motion.frame_input` is derived only from one explicit
effective `start_frame` consumer; ambiguity or a conflicting explicit value is
an error. A source-free outgoing-frame reuse board may omit its administrative
`prompt`; expansion names the declared reuse without requesting an image.
Legacy start-only inputs and retained requests keep their original interpretation
and bytes.

Clients that derive story/command wrappers use `preflight_package(project, package,
package_binding=...)` before publishing them. It runs the same structural core as
`compile_package`, reading actual reference bytes and checking existing output
conflicts. It grants no authority: retained source validation, publication and
live dispatch admission still run normally. New shootable prompts use the neutral
`End of clip:` label; exact historical labels and coverage remain readable.

For a continuous continuation, declare the consumer's source-free `start_frame`
board with `upstream_source: {shot_id: <earlier-shot>, role: outgoing_frame}` and
include that shot in `video_dependencies`. The normal `advance` loop waits for
that exact original, samples its final decoded video frame with the registered
sampler, and binds those bytes to the consumer's first-frame input. It never
requests a new image for this board or uses the authored ending illustration as
if it were the actual outgoing footage. Independent boards and clips remain
eligible while the upstream original runs.

The immutable `factory_outgoing_sampling.json` in the original attempt directory
retains the source video hash, decoded timestamp evidence, exact sampler request,
actual result and frame hash. Interrupted sampling/binding reuses the same
original and retained receipt; publishing the factual selection again adds no
history or generation count. The selection and reused-board observations remain
explicitly `unknown`, never a passing semantic review. Source ancestry describes
only the actual inputs to that original, with no claim that identity or continuity
survived generation. Current source paths/hashes, native roles, authority and
transfer limits still validate normally. Generic manifest selection review gates
remain strict.

A terminal failed upstream original or a retained local sampling failure leaves
its dependent clip missing. The factory assembles other playable originals,
including a playable upstream clip whose frame could not be sampled, and reports
the partial result. It never replaces the original or holds that cut indefinitely
for a dependent image that cannot be produced.

### Input preparation and prompt roles

Initialize a new project through the current client entry before writing its
assets or notes. Check provided images against the exact native dimension limits
before freezing path/hash bindings. When necessary, prepare mechanical resize/pad
copies preserving full-image content, originals and provenance; local input
preparation is not a corrective image generation.

Author against the actual bound role, not just the operation name. A literal
`start_frame` supplies initial composition; an untimed `reference_image` guides
appearance and does not pin the opening. Put static scene facts in a first-frame
board and describe change chronologically in motion, ending with `End of clip:`.
Reference-guided internal cuts instead need their changing poses, possession and
completed states in the timed action text. Source identity references remain
separate from these native consumers.

These brand-neutral examples separate a first-frame scene from its motion:

| Brief | Board establishes | Motion describes |
| --- | --- | --- |
| Product demo | Red latch on a closed silver case; hand beside it; close view | “The hand flips the latch and opens the lid. Locked camera. End of clip: case open, latch attached.” |
| Physical comedy | Performer beside a tiny trolley with one visibly bent wheel; full view | “The performer pushes; the bent wheel jams and the trolley tips. Wide shot. End of clip: performer catches the handle.” |
| Quiet drama | Two people across a table; one blue envelope between them | “One slides the envelope across; the other rests a hand on it. Slow push in. End of clip: both hands still.” |

For recurring appearance, an image node can retain original cast `reference_ids`
and use `image_dependencies` on the first suitable scene board. For example:

```json
[
  {"slot_id": "R1", "reference_ids": ["cast-a", "cast-b"], "image_dependencies": []},
  {"slot_id": "R2", "reference_ids": ["cast-a", "cast-b"], "image_dependencies": ["R1"]},
  {"slot_id": "R3", "reference_ids": ["cast-a", "cast-b"], "image_dependencies": ["R1"]}
]
```

These are image-node excerpts, not another package. R2 and R3 depend on R1,
not each other, and state their own composition. Input ancestry establishes
which images were supplied; it does not prove appearance or motion quality.
An end pin should derive from its own start scene when the intent preserves that
world/camera and changes only the result. Use supported pins selectively; a shared
prepared boundary expresses intended state, whereas the outgoing-frame edge above
binds actual decoded footage. Neither guarantees continuity or carries velocity.
The brief and relevant [creative skills](../skills/INDEX.md) guide action, pacing
and boundary strategy; an identity may supply its own story owner.

### Preparation handoff

Use `draft_motion_preparation(project, action)` for the current `prepare_motion`
action. It supplies the retained prompt/coverage, exact native roles, stable
sidecar IDs and source-transfer arguments. For OpenArt `input_assets` and supported
root frame aliases, it validates and pins existing uploads by receipt SHA; shared boundary bytes are
transferred once. `upload_authority_kwargs.files` contains only missing sources.
Do not copy all `frames` into another upload batch.
Numeric upload snapshot labels such as `0.png` are normal: the compiler adds the exact retained source mapping to the native prompt, so use that emitted prompt unchanged without renaming labels or mutating receipts.

```python
draft = execution.draft_motion_preparation(project, action)
args = draft['upload_authority_kwargs']
if args['files']:
    authority = autonomy.derive_standing_upload_authority(project, **args)
    upload = jobs.prepare_upload(project, files=args['files'],
        billing_declaration={'upload_authorization_id': authority['upload_id']},
        openart_project_id=args['openart_project_id'])
    # Invoke upload['tool'] with upload['arguments'] exactly once in the host.
    # Pass the actual returned structured payload, retaining the raw response.
    jobs.record_upload_receipt(project, upload_id=upload['upload_id'], result=actual_result)
    draft = execution.draft_motion_preparation(project, action)
```

An empty `files` list skips both authority derivation and upload. The helper's
returned key is `upload_id`; the billing declaration's key is
`upload_authorization_id`. Missing receipt cache for a consumed or recorded batch
names its original upload ID and retained batch file; recover that original
instead of transferring the sources again. Root frame inputs retain their
governed path layout and use the existing `image_upload_id`/`end_image_upload_id`
selectors. Only the native control projection converts them into ordered
first/last frame rows. Historical frozen requests remain unchanged.

An authenticated OpenArt MCP standing setup can set `max_batches: null` for
approved source transfers without an episode-wide batch cap. Each transfer
still binds the current approved source bytes, roles, account and Project.
Count and retain all invocations. Positive batch caps in retained setups
continue to apply.

For an actual source-upload HTTP send failure or the exact retained connector
`Transport closed` error, `jobs.retry_upload_after_transport_error`
accepts the retained upload ID and `observed_error={'path': ..., 'sha256': ...}`
binding the saved full host response. It reserves another invocation of the
same source snapshot and Project envelope, checking any finite batch cap.
Invoke that returned envelope once, then record the actual result with the
same upload ID. At most three total transfer
invocations are permitted: a third requires a separately retained full failure
response from the second invocation, matching the same frozen envelope. Both error
bindings remain in the existing retry record and all invocations count. Earlier outcomes stay
uncertain; the successful receipt is labeled a transport retry, with no claim of
backend deduplication. Unbound errors, access/policy denials, standalone one-batch
authority, exhausted allowance, and a fourth invocation remain blocked. This grants
no image or video generation retry.

For a current singleton Grok or OpenArt MCP `prepare_motion` action, complete it with
`outcome={"preparation": {"timing": timing, "review": judgment}}`. The existing
`complete_action` drafts the exact retained inputs, observes the registered Grok
CLI or loads the current supported OpenArt model/mode profile and resolves its
already retained upload receipts, builds the native request, validates the authored timing and exactly bound
judgment, and retains both immutable sidecars before normal scope admission and
dispatch. Supply actual preparation judgment, including unknowns or failures. The
future starting-image check below is a prerequisite for its opted-in runs; other
semantic findings remain report-only in this activated factory. This convenience creates no predicates
or timing estimates and performs no upload. Complete the upload handoff above
first when sources are missing. Modified/stale actions reject, and retrying after dispatch does
not regenerate. Interrupted preparation retains the same IDs and exact records.
Fresh observations at later admission/dispatch boundaries remain required.
Other routes continue with their explicit prepared inputs and provider.

After the actual image judgment, continue the existing upload, preparation and
video actions in the same host execution where possible. Retain and consume exact
JSON results; do not create a separate runner or retype the native request.
Before invoking an upload, inspect its retained original observation/receipt.
Recover a completed or interrupted transfer through the existing upload owner;
never rerun a saved upload envelope merely because a later save/completion failed.
Surface an actual returned error immediately. Follow the evidenced transport
retry for the same approved file, subject to the effective setup and the
same-envelope invocation limit.

Studio's `complete_action` already advances a registered dispatch to its next host
action. For that dispatch, standalone `lib.production_execution.complete_action`
returns a dispatched step first; use its existing `advance` once to obtain the
begin envelope. Once a
completion has returned `host_envelope`, consume that exact envelope with
`consumeNativeHostAction`; advancing again would lose its one invocation handoff.
Use `consumeSavedNativeCompletion` below for an interrupted completion, preserving
its saved JSON and original job. A new actual visual judgment remains an agent
boundary.

The explicit alternative below is for callers supplying prepared inputs, including
other routes; skip it after the `preparation` outcome above. Pass `draft['inputs']`
to `prep_builder(draft['provider'])` with the exact selected profile. Supply the
producer's timing estimate and actual preparation judgment
to `prepare_compiled_request(..., coverage=draft['coverage'], timing=timing,
review=judgment, persist=True)`. This retains both validated sidecars under the
IDs in the inputs using the exclusive immutable writer; exact existing records
are reused, and a conflicting retained record rejects before either publication.
Each file is atomic; an interrupted pair can be completed by repeating the same
preparation without a provider call. Its returned bound review fills the canonical
review ID, subject hash and authenticated generated-carrier membership. The default
`persist=False` remains pure. Do not hand-copy
their binding fields or turn unknown/failed observations into passes. Then
complete the same action with those inputs and provider; Grok also requires the
actual CLI observation as `outcome["observation"]`.

When omitted, the compiler binds action-window source hashes and dialogue text
hashes/word counts from the exact plan. Intervals, rates and rationale remain
authored estimates, and supplied conflicting bindings reject.
Use `margin_seconds: 0` for new preparation timing. Include any intended hold in
the authored beats.

For native image returns, load the existing
[`scripts/native_host_receipt.js`](../scripts/native_host_receipt.js) in the agent
host and use `consumeNativeHostAction` from the outer `functions.exec` in Codex,
with its real `tools` bridge and exact emitted envelope. Pass the actual image
tool call as `nativeTool.invoke`, for example
`args => tools.image_gen__imagegen(args)`. The Node REPL bridge is only for
filesystem receipt RPC; it has no ambient tools and cannot emulate the image
tool. The helper checks that bridge before claiming ownership or observing the
native action. It retains the actual observation before saving/completion. Its
`saveNativeHostReceipt` verifies the local cached image against the original data
URL and writes the full receipt atomically through a small Node RPC. Never embed
the multi-megabyte image data URL in a shell or Node script. Keep the receipt path
fixed per original and carry the helper's exact next action; lost saving or
completion replies recover the retained original without another image call.
Both completion consumers reject empty or malformed step objects. Use
`consumeSavedNativeCompletion` to drain the owned completion command and read its
saved JSON; valid saved state wins over truncated stdout, with exposed initial
and final command diagnostics preserved. A running owned session stays pending.
If a terminated completion lost its unsaved next-image handoff, retain that
evidence through the current `receive_native_image` action's
`completion_handoff_lost` outcome. The call stays consumed with submission unknown;
independent work proceeds and delivery reports the missing original. An absent
caller-selected invocation marker proves nothing. Never rebuild or invoke the
lost envelope; a later authentic original remains collectable.

Map the helper's actual error to the existing outcome as follows. Here
`completionPath` is the same caller-supplied absolute path used by the owned
completion command; `completeAction(outcome)` is the caller's existing bridge to
`complete_action(project_dir, current_receive_action, outcome=outcome)` for that
begun original. Running or unknown completion remains pending: propagate the
error and recover the same completion, without rerunning it.

```javascript
const nextStep = await consumeSavedNativeCompletion(tools, {completion, completionPath})
  .catch(error => {
    if (error.completion_state !== 'terminated'
        || !['missing', 'invalid'].includes(error.saved_step)) throw error;
    return completeAction({completion_handoff_lost: {
      kind: 'unsaved_next_handoff',
      completion_path: completionPath,
      saved_step: error.saved_step,
      diagnostics: error.completion_diagnostics
    }});
  });
```

Pass the exposed initial/final metadata unchanged; do not supply invented exit
codes, timestamps, host results or invocation envelopes.

For bridge diagnosis, optionally pass a synchronous `observeTiming: event => ...`
callback to `consumeNativeHostAction`. It receives local timestamps for native
call/return, retention, returned-result/error-result/exception classification,
same-original observation recovery, receipt preparation, receipt RPC and completion, plus Node
read/hash/write/sync clocks through that same RPC. Keep these observations outside
the canonical receipt. Missing or unmatched clocks remain unknown; RPC wall time
includes host dispatch and return, and clocks do not establish a speed improvement.
Observer exceptions do not change original recovery or completion.

OpenArt `receive_openart_original` and `poll_openart_original` completion accept
the plain typed provider payload or the actual MCP result containing object
`structuredContent` and an absent/false `isError`. Pass `{result: actual_result}`
unchanged through the existing completion callback. The engine normalizes once,
retains the raw response and its digest beside original evidence, and checks the
existing request/account/history bindings. Error results, missing or malformed
identity/status, nested wrappers and conflicting wrapper identity/status are
rejected; display text is never parsed for a history ID or treated as authority.

There are no corrective video takes, video creative revisions or video route
fallbacks in this factory. Future explicitly opted-in runs may correct a failed
starting image within their existing image allowance as described below. The
separate creator-authorized native content-policy fallback remains unchanged. Do not add another producer,
controller, timer, daemon or approval loop. Use the existing producer and current
project pointers. A new creator-command episode starts through the identity's
existing `make video` entry; a resume continues that same project's current state.

## Future starting-image review and correction

Only a future creator-bound `make_video` run command containing
`image_start_review: "current_bytes_v1"` enables this rule. Mutable identity defaults
and prose cannot activate it for an existing project. Retain the actual creator
message authorization with the exact command. Existing setup, image allowance,
source and transfer limits, account, video caps and route remain unchanged.
Historical commands without this term retain their recorded interpretation.
Here, the existing or remaining image allowance means the effective
creator-authorized allowance, including a supported allowance amendment. A
correction covered by the current episode's approved scene, account, route, source
and spending scope does not need a new approval because a planned image count was
reached. Generic accounts keep their binding cap approvals, and any new source,
account, route or spend still needs explicit authority.

The producer actually opens and views **each current starting image** before its
video or dependent generated images. Use the existing `prepare_motion` action's
`inputs.start_image_reviews` paths, hashes and reviewer, and retain the observation
in the existing board review fields. Observe and describe these three critical
predicates, alongside the board's existing required predicates:

- `prop_ownership_count`: who holds/owns each visible prop and the correct count.
- `no_future_beat_state`: no prop, action result or state from a later beat is
  present prematurely.
- `required_framing`: describe the actual authored shot scale and composition,
  required visible subjects/props, essential action/contact surfaces and room for
  the planned movement and requested final export. A deliberate close-up may crop
  a nonessential foot. A full-body foot action, essential grip/contact or other
  required visible detail cropped out of its shot fails. Material cast identity,
  prop count/ownership and essential contact defects require correction before
  video; the board's other required predicates still apply.

Do not claim viewing from a prompt, file existence, generated result or mechanical
`unknown` observation. Load the current shot contract and scene-plan framing;
name concrete observed evidence and honest pass/fail/unknown outcomes. Python
checks exact current image binding, declared reviewer and complete critical
predicates and reports actual encoded `dimensions`. It does not require full
bodies or exact 9:16 input pixels, infer pixel meaning, or relabel an input's ratio.
The producer owns that shot-specific visual judgment, including protection of the
planned action in the requested portrait final export.

The selected route's existing capability contract and normal input validator own
physical support: native image roles, formats, sizes and other supported controls.
Sources outside that selected contract fail preparation before a provider
request; do not invent a native aspect control or broaden a route's accepted inputs. A 768×1344 source
remains 768×1344, whether generated directly or sampled from a proven upstream
original; it needs no model/shape exception when the selected route accepts it.
Retain canonical source/hash/provenance and validate the actual selected route;
unknown native limits remain unknown rather than becoming new shape quotas.

New reviews use `required_framing`; `portrait_full_cast` is retained in historical
observations and remains required when explicitly authored in the existing board
node. Cleanup neither rewrites old records nor removes failed reviews, and an old
full-cast claim does not substitute for a missing current shot-framing observation.

Use `record_board_review` directly and obtain its fresh action with `advance`, or
complete the current action with
`outcome={"board_reviews": [{"asset_id": id, "roles": ["start_frame"],
"review": review}]}`. `review` is the existing shot-contract review shape with
current `story_revision`, `subject_sha256`, a unique `review_id`, designated
`reviewer`, truthful `status` and critical named predicates with observed evidence.
This completion returns the next normal action; complete motion preparation only
when its current starting-image blockers are empty. A changed path/original needs
its own actual review even if the image bytes happen to hash identically.

A failed current starting image can use
`outcome={"image_correction": {"asset_id": id, "prompt": corrected_prompt}}`
on that same action, optionally alongside its actual `board_reviews`. Correct
only the current shot's image prompt, preserving approved scene, sources and
references. The normal image queue reserves and emits its once-only native call,
then imports and promotes that original through the existing receipt path. View
and review the corrected image again before video. No new human approval stage,
producer/controller, timer or background service is introduced.

All earlier prompts, packets, image calls, full bytes, observations, source transfers
and cumulative counters remain retained. A distinct output path and correction
proof bind the failed original, its real review and corrected prompt. A late old
return cannot replace the current correction. Interrupted generation always
collects the same original; pending/uncertain calls, access errors and lost replies
never authorize another call. Native policy refusal uses only the separately
retained content-policy exception below.

Only spare allowance inside the **existing episode image ceiling** can cover a
correction; capacity for still-missing first images stays reserved. Exhaustion
blocks the affected video with the existing allowance blocker. Report it and
continue independent eligible originals; never silently increase allowance or
request a second video. A starting frame sampled from an upstream video still
needs actual review, but this image-only permission does not authorize changing
that video or inventing a replacement continuity source.

## Native images and the policy exception

Use native Codex image generation first. An explicit content-policy refusal may use
one OpenArt image for that same board, prompt and references when the current
creator command retains `image_policy_fallback` and the standing OpenArt account,
source permissions and remaining image allowance cover it. Access errors, 403s,
timeouts, lost replies and unknown failures do not qualify. Both the denied native
call and fallback count; never retry the fallback or change the scene to obtain
another attempt. This is an exception in the existing image journal, not an
alternate production workflow.

`prepare_policy_fallback_image` validates the refusal and returns either the exact
generation envelope or the missing reference uploads. Transfer only missing files
through `derive_standing_upload_authority` and the existing OpenArt upload receipt
helpers with `policy_fallback_call_id`; reuse valid receipts for already uploaded
sources. Keep the original `generate_image` return with `import_native_image`.
For an asynchronous result, retain the actual status of that same `historyId`
and collect its downloaded image through `record_openart_image_collection`.
Resume the existing producer to promote the board and prepare its video. Never
rewrite a pending generation return as a completed return.

Retain model forms once in the authorized command; native-success runs need no
extra fallback discovery or approval. The ordinary path remains native boards,
one original video per clip, then assembly and factual issue disclosure.

## Original jobs and delivery

One narrow exception permits a separate take on a new `autonomous-*`
standing run for `thisaccountisawarcrime` with bound `supplemental_take_v1`.
`lib.autonomous_take.begin` requires a verified collected original, an unsuccessful
edit, two independent failing story reviews bound to that attempt and byte hash,
and a fresh matching included OpenArt quote. Under the project lock it debits
the separate episode fix allowance (at most 100 quoted credits) and consumes
one claim per shot. Only the claiming call can begin a new single-output scope
with the same native request. Interrupted claims never authorize another begin.
Recover each job separately. Both count. Only a passing review of the new
bytes selects the take for composition, with the superseded original and
failing reviews in the disclosure. Existing runs and ordinary factory limits
are unchanged.

After interruption, inspect and recover the original job using its retained request,
receipt and count. Job status alone never authorizes a replacement.
Do not resubmit an uncertain envelope. The existing `advance` / `complete_action`
loop returns the applicable same-job recovery action, including
`poll_openart_original`, `download_openart_original`, `collect_grok_original` or
`collect_openart_original`; complete it with the actual host result. Continue
independent eligible slots within the existing account, source, route and generation
limits.

For OpenArt, `receive_openart_original` accepts either the exact original host
result or a bound `history_evidence` file under the existing
[MCP recovery contract](OPENART_MCP.md). Full actual same-account/project history
must positively match every frozen submitted native control and ordered source
binding to one unique creation; incomplete settings or pagination remain unknown.
Immutable history evidence and match proof precede receipt promotion. Recovery
keeps the original transport error, request, consumed begin and cumulative
allowances, then uses the existing same-ID poll/download/collect path. An HTTP
gateway error, empty history, missing marker or thrown entered callback never
proves non-submission and never authorizes another generation.

Independent staged shots are the default for cutaways, reactions and later
moments. Shared identity references preserve identity without creating a video
dependency. Declare an outgoing-frame dependency only for genuine continuous
action; an illustration of an intended endpoint is not an outgoing video frame.

For a new cast member introduced in a starting frame, a later identity image
may be generated from that exact reviewed frame. Current original-image
provenance establishes the direction of that dependency. When the shot already
uses its supplied identity anchors for all affected cast, an unrelated same-run
identity image does not need to be an input. Explicit cast and source locks still
apply.
The existing producer dispatches eligible independent originals while others
render and after an unrelated original fails. Do not infer dependencies merely
from chronological story order or rewrite frozen historical requests.
Load the task's selected current owners/brief once and reuse that context;
reopen changed relevant inputs or missing facts rather than all legacy stages.
Dispatch ready independent shots through the normal returned actions. Between
preparation actions, at a safe boundary after image import/review and with no
unused generation handoff held, inspect at most one older original with
`resume_original_attempt(root, attempt_id, request_sha256=exact_digest)`. An exact
retained nonterminal original may expose a bound poll `action`; not every
inspection returns one. Invoke that actual host poll once, retain its full result
and complete it through the account client's `complete_action` (with
`defer_finalization=True` on the identity client for intermediate saves), then
obey the fresh normal returned action, including any original download/collect.
Never side-poll while holding an unused once-only generation envelope. This adds
no poll loop, controller, timer, selector-priority change or new attempt/scope.

`resume_original_attempt` also collects an exact Grok CLI native download transport
failure when the retained failed update binds one original `vidgen.x.ai` video URL
to the frozen call, arguments and session. Dry-run validates that evidence without
network access. Collection performs only a direct GET of that original resource,
validates the native media contract and retains an immutable download receipt.
Original failure records and session logs stay unchanged; repeated resume revalidates
the collected bytes without another GET or generation. If source publication was
interrupted before its receipt, recovery repeats only the same original GET and
requires the orphan bytes to match that newly validated download. Foreign/ambiguous URLs,
changed evidence, incomplete sessions and other native failures remain blocked.

Once originals are collected, assemble every technically playable clip in planned
order, including semantically poor footage. Report the affected shot, observed
defect, missing coverage and actual duration. Missing or corrupt footage produces
an honest partial cut; no usable clip produces an incomplete result. Findings are
disclosures, not acceptance or repair gates. Preserve original media, rejected or
superseded historical media, records and derived edits.

A saved partial is an early recovery artifact, not completion of the assignment.
Continue all recoverable originals and eligible unattempted shots. Saving or
copying an export cannot end that work; normal resume still chooses eligible
preparation, dispatch and same-original collection before its saved-cut state.
Before final handoff, the same producer compares actual current footage with the
essential story cause, consequential action and payoff. Keep its three named
observations in the existing exact-cut disclosure: optional `name` is `cause`,
`consequential_action` or `payoff`, paired with `status` `pass`, `fail` or `unknown`.
Use the ordinary viewing/basis fields for actual observed evidence and
defect/proposed fields for precise missing beats and the concrete blocker.
Unobserved beats never receive a fabricated pass. This is producer judgment and
outcome reporting, not another reviewer, blocking pipeline, creator approval or
audio gate; no judgment grants a replacement generation or certification.

New public delivery/advance results use `status: cut_saved` and retain media
coverage in `cut_status`. One separate `task_status` reports `in_progress` while
eligible or recoverable work remains, `needs_story_assessment` when essential
story evidence is absent/unknown, `incomplete` for missing essential events or no
playable export, and `completed` only with explicit current visual evidence of
all three essential events and no remaining eligible/recoverable work. Optional
missing coverage can remain disclosed if the essential story is complete.
Unknown audio quality stays unknown and does not create another gate. Legacy
serialized cut statuses and old `complete` actions remain readable; no historical
records or media are migrated.

When existing local-edit authority covers shortening dead space, review actual
useful intervals across the whole sequence, including otherwise clean clips, and
use the registered `video_trimmer` with explicit retained intervals and reasons
before final assembly. Native duration supplies footage; the authored finished events
and observed completion determine screen time. Author useful action time and
request the shortest currently supported native duration covering the full action,
dialogue and recognition. Author any needed hold on the timed action track.
The duration calculation rounds the last authored beat up to the next supported
whole-second request. Discover supported durations from the selected route.
Keep the action at its useful pace when the route sets a longer minimum.
Keep completed action, consequential responses and enough recognition time;
never remove a fixed head interval or
blindly cut at the planned completion time. Retiming, where separately supported
by the existing tool and edit authority, must suit the actual movement and audio;
a blanket multiplier does not replace an edit.
Retain full originals and [canonical derived provenance](PRODUCTION_DERIVED_EDITS.md)
under the project's existing edit and review/audio scope. When the assignment
authorizes local pacing, the same producer follows that editing owner before
final handoff: inspect actual footage in assembled context, trim empty intervals,
then choose selective explicit rates, retaining 1x where useful. A cut already
saved by the normal entry supplies that context; register paced selections and
resume the same delivery path rather than treating the unpaced save as finished.
Register the edit with `record_derived_edit`, then retain its fresh exact-byte named observations with
`record_selection`. For this activated factory and its standing-authorized parent,
unknown/failed findings may select the registered cut without a strict pass. The
existing candidates, `deliver_standalone` cut and Studio delivery then use that
cut's actual duration and disclose its findings. `strict_selected` stays false
for unknown/failed observations; certification remains separate. Repeating the
same selection/cut is idempotent. Generic manifest selection gates remain strict.
This adds no generation attempt, repair authority or review gate.

When the account brief requires comparison exports, bind and check each actual
variant's current bytes, intervals/rates and disclosures. Reuse only unchanged
applicable source facts; changed selections/bytes/inputs require the affected
checks. Save all variants and the chosen primary before one shared account
archive/report/backup closeout. Where the account client supports deferring that
closeout, use its documented option; do not infer such a flag on engine APIs.
Per-variant export/copy/provenance work remains required. This guidance promises
no measured runtime improvement or waiver of original/input validation.
The engine's optional `reuse_matching_export=True` on `compose_first_cut` or
`deliver_standalone` reuses intact prior encoded bytes only for card-free cuts
from the registered composer, with matching retained `render_binding_sha256`
proof of resolved profile values, composer/helper implementation, resolved FFmpeg
path/bytes and environment. The same project, story/contract, native audio and
current clip bytes/timings must also match. Legacy cuts without that proof,
custom composers and title-card cuts use the ordinary render path; old records
are not rewritten to enable reuse.
It still validates current authority, provenance, findings and technical facts,
checks the copied SHA and appends a new current cut record; it does not rewrite
the earlier version. The default is false; no eligible exact match uses the
ordinary render path. This engine option is distinct from account deferred closeout.

Ready independent originals can dispatch concurrently. Before final assembly,
collect each exact CLI original: a qualified nonterminal stream returns bounded
`pending` with the same collection action, while an interrupted terminal result
is recovered without another generation. Nonterminal evidence alone does not
prove a worker is still running. Terminal failure requires the existing strict
native failure evidence; uncertainty is never relabeled as failure. If an older
partial cut's missing-shot disposition changes while its placed media stays the
same, `first_cut_missing_status` supplies current disclosure rows without
reencoding the export; the retained cut remains the record at render time.

This factory adds no background music and has no audio-review gate. Keep returned
provider audio as produced. The producer may state “no background music” in the
prompt and disclose an observed mismatch, but must not claim listening or audio
review that did not occur. Optional visual observations and any separate
certification claim follow the identity's QC document; neither gates this cut's
delivery.

## Authority and boundaries

The standing setup and exact creator command bind identity, source and rights,
accounts, routes, transfer limits and generation caps. The existing
`validate_standing_setup` check validates current bindings before new dispatch.
Missing authority or readiness blocks new work; configuration changes do not
prevent collection of already-authorized original jobs. Unknown cost
or quota stays unknown. This document grants no purchase, top-up, expanded source,
account or route authority.

Keep existing historical projects byte-for-byte. Read their saved requests,
receipts, outputs and records through the source-only recovery/collection path;
do not migrate their policies, counters, approvals or media, and do not generate
for them as part of documentation cleanup. Historical evidence remains useful but
does not act as a current instruction.

The factory saves a cut and reports evidence. It does not publish or schedule.
Account delivery, still attribution, backup and publishing confirmation remain
with the identity's delivery owner and Studio policy. The existing
`deliver_standalone` path handles delivery; a queued backup is not a verified
backup. Retained cut records and public `cut_status` use `complete`, `partial`,
`incomplete` or `render_failed`; the public saved-artifact state is `cut_saved`,
with the separate producer story/task outcome described above.

For the Studio entry and identity-owned authority, see the video production
factory guide in the Social Studio workspace. For a concrete identity, follow its `AGENTS.md`,
`AUTOPILOT.md`, consent, semantic-QC and delivery owners. For any other production
request, follow Rule Zero in [`AGENT_GUIDE.md`](../AGENT_GUIDE.md) and the selected
pipeline.

## Editorial cards and separately authorized completion clips

`compose_first_cut` and `deliver_standalone` accept `title_cards` on the normal
factory delivery path. Each card has exactly `before_shot_id`, `text` and
`duration_seconds`. The shot must be placed in this cut, the text must contain
1–120 characters, and duration must be greater than zero and at most three
seconds. At most one card precedes each shot. Cards render as silent white text
on black at the delivery geometry and pass through normal `VideoCompose`.
The retained card records bind the requested duration, measured
`rendered_duration_seconds`, output hash and actual placement. All subsequent
clip placements and expected total duration include the measured card duration.
Frame boundaries can make a very short requested card longer than requested.

Omitting `title_cards` or supplying `None` reuses the latest cut's specifications.
An empty list removes all cards, and a nonempty list replaces the specifications.
Replaying the unchanged latest delivery returns its existing record. Explicitly
returning to an older specification creates a new current cut sequence while
preserving all earlier cuts and their cards. Changed retained card bytes invalidate
currency and require a fresh local delivery record.

For separately authorized footage already generated in another project, supply
`source_clips` rows with `shot_id`, absolute `project_dir`, `attempt_id` and
`output={"path": relative_source_path, "sha256": exact_sha256}`. Optional
`source_shot_id` maps a differently named source shot. The destination shot must
exist and have no playable own clip. Source media must pass the source project's
current candidate/provenance checks, which continue to bind its original attempt,
story revision, findings and any registered derivative. Source transfer authority
remains with the existing creator setup and exact production authorization.

The engine retains a verified byte copy at
`production_source_clips/<sha256>/output.mp4` and an immutable registration history.
Interrupted copies can retry without publishing partial final bytes. A changed
final copy or a different project, source shot or native parent attempt fails,
preserving the existing file.
Identical registration revalidates the copy and current source provenance.
Delivery maps and current review disclosures include `source_project` attribution.
The source project and its current-byte provenance remain required on later reads.
A playable own clip takes precedence if it subsequently becomes available.
These delivery options create no provider generation or new source authority.

An explicit `source_clips` update may select a validated derived output from the
same source project, story revision, source shot and native parent attempt. The
source project must already have registered and selected that exact derivative
with its required current review. The engine validates both retained source
provenances and requires identical native parent path and hash. A playable own
clip still prevents replacement. Returning to a different native original or
changing the source project, shot or parent attempt remains refused.

Each binding is retained under
`production_source_clips/registrations/<shot_id>/<registration_digest>.json`.
The existing `production_source_clips/<shot_id>.json` remains the current binding
and changes atomically only after both registrations and verified media copies
are retained. Interrupted updates preserve a complete old or new current binding
and can retry. Earlier cuts continue to bind their original source records and
media copies. Omitting `source_clips` reads the current binding, and an exact
repeat revalidates it without creating another registration or delivery cut.

To open with a misleading excerpt and reveal the same event later, supply an
`opening_excerpt` with `shot_id` and `end_seconds` on the existing first-cut
compose or delivery call. The engine places the first part of that current
clip at time zero and plays the full clip later in the planned order by default.
To skip the replayed portion, also supply `reveal_start_seconds` as an absolute
timestamp in that same candidate. After rounding to milliseconds, the reveal
must start at or after the opener's endpoint and leave visible footage through
the end of the clip. A title card for the shot still appears before its planned
placement. The retained cut binds both source intervals to the same output hash
and preserves the source audio. Choose both endpoints after examining the footage
and pass the choice to each comparison export that uses it.

Use `cutaway` with `shot_id`, `insert_shot_id`, and `at_seconds` to place a
current insert between the two portions of a continuous performance. Choose
the split from the actual footage. The cut records both intervals and their
common source. These edits can use a validated existing compilation source.
