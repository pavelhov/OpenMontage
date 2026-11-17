# Retaining an approved canonical video cut

This workflow retains an authorized local cut from an existing provider clip.
It keeps the original attempt identity and journals, identifies the cut as a
derived output, and requires a fresh review of the cut and its actual outgoing
frame. It creates no generation authority, repair allowance or review waiver.

Use the registered `video_trimmer` for the cut and registered `frame_sampler`
for outgoing sampling. The existing `record_derived_edit` and `record_selection`
utilities retain and validate the evidence; there is no separate workflow tool.
Read the pipeline's current editing/review instructions and the tools' Layer 3
skills before executing production edits.

## Pacing from observed footage

When the current assignment authorizes local pacing, the same producer inspects
the actual originals and their assembled story context before final handoff.
Use an initial assembly to see how cause, action, response and payoff connect;
a saved unpaced cut is an intermediate artifact. Trim idle holds, repeated looks
and redundant setup where they add no useful meaning. Keep completed actions,
consequential responses and enough time to recognize them. An idle gap between
two useful events should be omitted with separate retained intervals, rather
than merely speeding up the entire span containing that gap.

Author the action for its useful screen time, with full action, dialogue and
recognition, and request the shortest currently supported native duration that
covers it. Discover that duration from the selected route's current capability
contract. A provider minimum does not require stretching a shorter action to
fill the clip; extra tail is expendable coverage for the actual edit.

After choosing the retained intervals, choose each speed from the observed
movement, expression and delivery. Keep 1x where useful; 1.25x and 1.5x are
candidates to assess, not universal dialogue and nonspeaking policies. Preserve
natural motion, pitch and complete words. Do not invent heard words or word
boundaries: use actual audio observations for speech cuts, or retain uncertain
speech conservatively and report the uncertainty under the current review scope.
Inspect the resulting sequence in context and adjust the local edit if needed.
This uses existing edit authority, selection and delivery, without another
generation, creator approval stage or audio certification gate.

## Sequence

1. Identify the exact generated parent attempt, shot and story revision. Obtain
   its bound original output from `load_attempt_result`; verify its current SHA.
   Retain the user's existing local-edit authorization for this exact edit.
2. Execute `registry.get("video_trimmer").execute(inputs)` with explicit cut
   start, end, codec, separate in-project output path and reason. Retain the
   actual `ToolResult` through `dataclasses.asdict`. Its `data.cut_receipt`
   records the input/output hashes, actual command, return code, submitted
   inputs and historical adapter version. Never manufacture this return.
   The Studio `production_entry.py dispatch --execute` route adds `project_dir`
   to the submitted inputs and prints the complete `ToolResult`, including
   `artifacts`. Retain those submitted inputs unchanged. Validation accepts the
   documented cut and sampler keys alone, or those keys plus a `project_dir`
   that resolves to the project being registered. Any other extra key, a
   different project, or stripping `project_dir` from a receipt that recorded
   it is rejected. A thin `success`/`data`/`error` return lacks `artifacts`
   and cannot be registered; rerun the deterministic local cut instead.
3. Retain the typed recipe and execution envelope shown below. Record audio
   evidence for the retained interval. A trimmed AAC stream normally differs
   from the full parent AAC stream; do not claim whole-clip unchanged audio.
4. Compute `trimmed_outgoing_timestamp(output_path)`, then run the registered
   sampler with exactly that timestamp, `strategy="timestamps"` and
   `format="png"`. Retain the actual submitted inputs, sampler result and PNG
   hash. This timestamp comes from the final decoded presentation timestamp,
   normalized to the output seek timeline. `duration - 1 / average_fps` can
   choose an earlier image in a variable-frame-rate clip.
5. Construct the closed derived record. The root's named edit approval must
   bind `_digest(record_without_approval)` and the retained local-edit authority
   evidence. Approval of the original generation or its review alone does not
   approve changed bytes.
6. Call `record_derived_edit(project_dir, record)`. It retains separate preserved
   bytes at `production_derived_edits/<output_sha256>/output.mp4` and the immutable
   `record.json`. Keep native request/result journals unchanged.
7. View the cut and actual outgoing image under the project's current review
   scope. Listen to retained audio when that scope requires listening; report
   unavailable or unperformed observations honestly. Author a fresh review of
   the exact derived selection. Then call
   `record_selection(project_dir, shot_id, selection)`. All existing required
   semantic/audio predicates remain in force for generic manifest pipelines.
   The activated one-shot factory retains truthful unknown/failed observations
   as described below. The original attempt's review is stale for the cut.

## Exact recipe and execution envelope

The example below illustrates the existing Python utility boundary. Supply
real project identifiers, the existing authorization binding, and fresh unique
artifact/output paths. `bind(path)` means `{path: absolute_path, sha256:
file_sha256(path)}`. Save each JSON artifact before binding it; retain the actual
returns unchanged.

```python
from dataclasses import asdict
from lib.production_execution import _digest, load_attempt_result, record_derived_edit
from lib.production_provenance import _aac_sha256, trimmed_outgoing_timestamp
from lib.shot_contract import file_sha256
from tools.tool_registry import registry

registry.discover()
parent = load_attempt_result(root, parent_attempt_id)["output"]
inputs = {
    "operation": "cut", "input_path": parent["path"],
    "output_path": str(output_path), "start_seconds": 0, "end_seconds": 3.5,
    "codec": "libx264", "reason": "Retain reviewed completed action; remove late defect.",
}
cut = registry.get("video_trimmer").execute(inputs)
assert cut.success, cut.error
output = {"path": str(output_path), "sha256": file_sha256(output_path)}
recipe = {
    "version": "1.0", "operation": "canonical_video_trimmer_cut",
    "input": parent, "output_path": str(output_path),
    "submitted_inputs": inputs, "reason": inputs["reason"],
}
# Save recipe, then bind(recipe_path).
audio = {
    "mode": "retained_interval_aac_reencode",  # copy: retained_interval_stream_copy
    "input_sha256": _aac_sha256(parent["path"]),
    "output_sha256": _aac_sha256(output_path),
    "retained_interval_seconds": [inputs["start_seconds"], inputs["end_seconds"]],
}
execution_receipt = {
    "tool": "video_trimmer", "provider": "ffmpeg", "canonical_registry_used": True,
    "success": True, "generation": False, "input": parent,
    "recipe": bind(recipe_path), "output": output,
    "audio": audio, "tool_result": asdict(cut),
}
# Save execution_receipt, then bind(execution_receipt_path).
sample_inputs = {
    "input_path": str(output_path), "strategy": "timestamps",
    "timestamps": [trimmed_outgoing_timestamp(output_path)],
    "format": "png", "output_dir": str(outgoing_directory),
}
sample = registry.get("frame_sampler").execute(sample_inputs)
assert sample.success and len(sample.data["frames"]) == 1, sample.error
outgoing = bind(sample.data["frames"][0]["path"])
sampling_receipt = {
    "tool": "frame_sampler", "provider": "ffmpeg", "input": output,
    "submitted_inputs": sample_inputs, "outgoing_frame": outgoing,
    "tool_result": asdict(sample),
}
# Save sampling_receipt, then bind(sampling_receipt_path).
record = {
    "version": "1.0", "project_id": project_id, "story_revision": story_revision,
    "shot_id": shot_id, "parent_attempt_id": parent_attempt_id, "parent_output": parent,
    "recipe": bind(recipe_path), "execution_receipt": bind(execution_receipt_path),
    "output": output,
    "preserved_output": {
        "path": str(root / "production_derived_edits" / output["sha256"] / "output.mp4"),
        "sha256": output["sha256"],
    },
    "outgoing_frame": outgoing, "outgoing_receipt": bind(sampling_receipt_path),
}
root_approval = {
    "status": "approved", "approved_by": named_root_reviewer,
    "derived_edit_sha256": _digest(record), "authorization": existing_local_edit_authority,
}
# Root supplies approval; save it, then bind(root_approval_path).
record["approval"] = {"approved_by": named_root_reviewer, "evidence": bind(root_approval_path)}
checked = record_derived_edit(root, record)
```

`checked["selected_output"]` and `checked["selected_outgoing_frame"]` identify
the derived bytes. `checked["derived_timing"]` contains actual video
`duration_seconds`, `fps` and `final_frame_timestamp_seconds`. The retained
native result still describes the full original clip. For strict selection,
construct `{attempt_id: parent_attempt_id, output: output, outgoing_frame:
outgoing}` and add a fresh reviewer-authored review bound to
`selection_digest(selection)` and the current story revision before calling
`record_selection`. The example supplies no automatic passing review.

## Existing factory delivery

For an activated standing `make_video` project whose parent attempt retains its
standing factory authority, use the same `record_derived_edit` and
`record_selection` calls. A fresh named review must bind `selection_digest` and
the current story revision, include each required predicate once, and retain
actual `unknown` or `fail` observations. Required predicates cannot be marked
cosmetic. The factory accepts those findings for this registered local edit
without a semantic approval loop; generic manifest selection remains strict.
A claimed `pass` still follows the strict passing-selection checks.

The selected cut becomes the existing `first_cut_candidates` row with its actual
derived duration and `strict_selected=False` for an unknown/failed review. Then
use `deliver_standalone(project)` or the existing Studio delivery entry. The
standard final cut, per-clip disclosure and Studio handoff use those derived
bytes; no separate manual short-cut export or additional generation is needed.
Repeated selection and delivery of the same bytes reuse existing records and
cut operation. An existing operation ID bound to different clips still rejects.
If the normal entry has already saved the initial assembly, register the paced
selections and resume that same delivery path before final handoff; its current
candidate bindings pick up the changed bytes and duration.

This remains an editorial selection, not audiovisual certification or publishing
authority. Exact current parent, output, approval, outgoing frame, native and
local-tool provenance remain mandatory on registration and read. A changed or
stale derived selection cannot silently retain its eligibility; an intact
original may remain available under the factory's existing candidate rules.

When the current delivery brief requires original, speed-only and paced
comparisons, retain them in that order through this same selection/delivery
method. Save the full-original 1x assembly before selecting speed-only edits;
save the speed-only assembly before selecting the paced candidate. Bind every
edit directly to its retained original parent, rather than retiming an already
retimed comparison. Speed-only interval maps cover the entire parent, in order
without gaps; the paced edit may omit observed idle intervals. Retain each saved
export's exact path/hash, measured duration and existing source/edit provenance
before changing selections. Compare the actual A (original), B (speed-only) and
C (trim plus speed) exports against the brief and creator preference; any of
them may be the best primary. C is a candidate, not an automatic winner. Trim
only observed dead time; useful coverage and 1x delivery may win. Do not
manufacture edits merely to make the variants different. After preserving the
required comparisons, leave the chosen primary selected last for final delivery
through the same normal path.
Use descriptive comparison copies in the registered delivery folder so a later
delivery cannot overwrite them. This adds no generation run, policy, approval
stage or alternate renderer; the identity brief owns which exports are required.
Each variant keeps current exact-byte bindings and checks specific to its changed
intervals, rates, audio mapping and selection. Reuse unchanged applicable source
facts rather than repeating their whole analysis, without applying an old verdict
to changed media. After all variants and the chosen primary are saved, complete
the account's shared still archive, final episode report and backup once; a client
with a documented deferred-closeout option may use it for intermediate saves.
That account option is not a new `record_derived_edit` or engine-delivery flag.

## Audio and cut boundaries

AAC parents use the elementary AAC hashes above, even when the retained output
was re-encoded. For `codec="copy"`, use `retained_interval_stream_copy`; the
canonical command copies the retained interval's audio. For other codecs, the
canonical tool re-encodes audio to AAC and the mode is
`retained_interval_aac_reencode`.

If probes establish that both parent and cut have no audio track, the exact
audio evidence is:

```json
{
  "mode": "no_audio",
  "input_has_audio": false,
  "output_has_audio": false,
  "retained_interval_seconds": [0, 3.5]
}
```

The validator independently probes both files. Dropping existing source audio
or adding audio to a silent parent fails. Do not convert a failed AAC hash probe
into a no-audio claim: non-AAC source audio is outside this adapter's current
boundary and fails explicitly. Obtain appropriate authorization and a supported
workflow rather than inventing receipts or removing required dialogue.

Both nonzero starts and variable frame rate are supported. Stream-copy cuts
can have keyframe limitations; validation checks the observed video duration
against the requested interval within one output frame. If a copy cut is
inaccurate, report that fact and use an authorized re-encoding cut when suitable.
Review the actual visual/audio endpoints; byte provenance does not judge story
completion or dialogue completeness.

## Verification cost and limits

Canonical-cut validation, including disk-loaded selection, checks current bytes
and bindings; registration history alone cannot prove derivation. Local cut and
outgoing-sampling replay normally re-encode or remux, and final-PTS probing
decodes the selected video. Within a bounded current read/serialized delivery,
an unchanged factual subprocess result may be reused only while physical inputs,
recipes, receipts, helpers, resolved tools and environment still match. Changes
invalidate the affected facts. Eligibility, authority and current selection
checks are never cached; registration/outside that scope uses fresh validation.
There is no persistent proof cache or signing system, and no measured live-speed
improvement is claimed by this reuse.

Exact-byte replay uses the installed FFmpeg environment and may fail closed
after an encoder/environment change. A historical tool adapter version remains
a retained fact and does not need to equal today's tool version. Missing,
changed, imprecise or unsupported evidence remains a reported failure. Do not
rewrite native journals, authority or an immutable derived record to force a
passing selection.

The parent must pass its existing native-parent provenance adapter, including
OpenArt MCP's original connector proof. MCP cut bounds use the hash-bound
original's probed duration, since requested duration is not observed media timing.
No new provider adapter or non-AAC audio adapter is introduced.

## Multi-interval retiming

The registered `video_trimmer` and derived-edit sequence also support
`operation="retime"`. Supply explicit `input_path`, separate `output_path`,
re-encoding `codec`, `reason` and ordered `intervals`. Each interval has
`start_seconds`, `end_seconds`, `content` and optional `speed`. Content is
`dialogue` or `nonspeaking`. For compatibility, omitting `speed` selects the
tool defaults of 1.25 and 1.5 respectively; those API defaults are not an editing
policy. Supply explicit observed speeds, including 1.0 where appropriate.
An explicit speed between 0.5 and 4 overrides the default.
Intervals must be finite, inside the actual source and non-overlapping in
source order. Gaps between retained intervals are omitted.

```python
inputs = {
    "operation": "retime", "input_path": parent["path"],
    "output_path": str(output_path), "codec": "libx264",
    "reason": "Keep observed delivery at 1x; omit the idle gap, then tighten the observed reaction.",
    "intervals": [
        {"start_seconds": 0.4, "end_seconds": 3.2, "content": "dialogue", "speed": 1.0},
        {"start_seconds": 4.0, "end_seconds": 5.5, "content": "nonspeaking", "speed": 1.25},
    ],
}
result = registry.get("video_trimmer").execute(inputs)
assert result.success, result.error
time_map = result.data["intervals"]
```

Use recipe operation `canonical_video_trimmer_retime`, retaining those exact
submitted inputs and the actual `ToolResult` containing `data.retime_receipt`.
The execution envelope otherwise follows the cut example above. For a source
with audio, its audio evidence has mode
`retimed_intervals_pitch_preserved_aac`, elementary AAC `input_sha256` and
`output_sha256`, and `intervals=time_map`. Silent sources use `mode="no_audio"`,
`input_has_audio=False`, `output_has_audio=False` and `intervals=time_map`.

The map records each source interval, content and resolved speed, plus its
`output_start_seconds` and `output_end_seconds`. Video uses `setpts` and audio
uses pitch-preserving `atempo` per retained interval before concatenation.
Validation recomputes the map from the current parent, checks the exact command
and audio evidence, replays the edit and checks the output hash. Actual video
duration may round at interval frame boundaries and is checked within
`(interval_count + 1) / output_fps + 0.0001` seconds. The map retains the ideal
interval clock. `derived_timing.duration_seconds` retains measured video
duration, and outgoing sampling still uses the actual final decoded frame.

Keep the original, authorization, approval, fresh selection review and outgoing
sampling under the same sequence above. Existing canonical-cut and legacy
local-edit records retain their validation paths. Exact replay has the same
local encode cost and FFmpeg environment dependency described above.
