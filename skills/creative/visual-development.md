# Visual Development — Dramaturgy, References, and Motion Handoff

> **Attribution:** Materially adapted on 2026-09-01 from Visual Skills by Serge
> Shima (<https://github.com/smixs/visual-skills/tree/3c554715b5eb30f54de78fac3c0df4a7105e4955>),
> © 2026 Serge Shima, licensed CC BY 4.0. This adaptation is not endorsed by
> the author. See `THIRD_PARTY_NOTICES.md` and `licenses/visual-skills-CC-BY-4.0.txt`.

## When to Use

Use this shared Layer-2 skill before scene planning for narrative/camera-led
generated visuals, reference-led work, continuity-sensitive clips, keyframe
handoffs, or controlled image/video edits. It is not a stage director and does
not add a pipeline stage. Pair it with the selected provider's Layer-3 skill:
this skill establishes what must be shown; the provider skill establishes how
that provider expresses it.

## Start With a Filmable Dramatic Job

Choose one route before drafting a prompt:

- **Narrative/camera-led:** state the five items below. A scene without these
  answers may be decorative, but it is not ready for this route.
- **Deterministic/data/text:** do not invent desire, obstacles, body acting, or
  camera drama. Record the canonical `information_role`, focal hierarchy,
  transition intent, and any explicit N/A rationale instead.

1. **Desire:** What does the subject/viewer need right now?
2. **Obstacle or pressure:** What visibly prevents, threatens, complicates, or
   resists that desire?
3. **Spatial geometry:** Where are the subject, pressure, key object, and exit
   or resolution in the frame? Preserve screen direction across adjacent clips.
4. **Controlled gaze:** What receives the eye first, second, and last? Use
   contrast, blocking, focus, motion, or a cut deliberately.
5. **Edit rhythm:** Why does this shot last this long, and what changes at the
   cut? Let rhythm serve emotion and comprehension before speed.

Every narrative/camera-led shot should change emotion, advance action/information, or increase
pressure. Delete a shot with none of those jobs. Give a moving camera a stated
reason—the change it reveals or the pressure it follows—or keep it static.
Describe physical evidence rather than labels: an environmental pressure, a
micro-action, and a sound anchor or recurring visual motif are more useful than
words such as “cinematic,” “epic,” or “moody.”

## Prospective Factory Action Timing

For a new `shot_local_v1` package using `prompt_compiler: shootable_v1`,
author rough clip-relative ranges in the existing `action` text. Separate beats
with semicolons or newlines and give each a range and physical action, for example
`0–1.5s: grab the rail; 1.5–6.3s: tumble through the open door`.
ASCII hyphens and en/em dashes are accepted. Existing `motion.dialogue` entries
retain their explicit `start_seconds` and `end_seconds`.

Begin the physical action at zero. When dialogue is present, put the first line
within the first second unless the brief explicitly calls for another rhythm.
Use fast, motivated camera movement for kinetic work. Do not add slow, calm,
tense or lingering pacing as default prompt language. Preserve explicitly
intentional nonkinetic work and time its actual visible beat in the same fields.

Choose duration after the action and dialogue are timed. Take the latest action
or dialogue end, add 0.5 seconds, then round upward to the shortest supported
whole second from `registry.describe_video_inputs` for the exact selected route.
Honor its native minimum, maximum, enum and step choices within the branch
matching the selected roles, resolution, aspect ratio and native controls. A 6.3-second action
needs 7 seconds on a route accepting that value. A three-second action uses
5 seconds when that route's minimum is 5. The default shown by the route is
only a form default.

`build_video_request_templates` rejects missing/invalid timing and any authored
duration differing from that calculation before image work. Fresh standing-run
activation repeats the check for clients supplying their own templates. Reauthor
the plan using the recommended duration before freezing it. Neither check
rewrites frozen planning. Generic packages outside this prospective shootable
scope and already retained standing-run replay keep their existing behavior.

If the completed beat plus its tail cannot fit the selected native choices,
split it before generation. Rebase every new clip's action and dialogue intervals
to that clip's zero, carry the physical transition through the cut, and recompute
each duration. For example, a 17-second beat exceeds a 15-second route maximum.
Keep the revised shot count and source transfers inside existing run authority
and caps. A split instruction grants no extra generation allowance.

## Sidecars, Not Closed Artifact Items

`scene_plan.scenes[]` and `asset_manifest.assets[]` are closed schemas. Keep
their canonical fields unchanged. Store rich visual-development data only in
the artifact's existing top-level `metadata` object, keyed by existing IDs:

```json
{
  "scene_plan": {
    "metadata": {
      "visual_development": {
        "shot_cards": { "scene-03": { "scene_id": "scene-03", "dramaturgy": {}, "reference_requirements": [] } },
        "continuity_ledger": { "scene-03": { "scene_id": "scene-03", "entry_state": {}, "exit_state": {} } },
        "animatic_keyframes": { "scene-03": { "scene_id": "scene-03", "keyframe_requirements": [] } }
      }
    }
  },
  "asset_manifest": {
    "metadata": {
      "reference_assets": { "asset-17": { "asset_id": "asset-17", "roles": ["look", "composition"] } },
      "motion_handoffs": { "asset-17": { "asset_id": "asset-17", "approved": true } },
      "edit_attempts": { "edit-attempt-01": { "edit_attempt_id": "edit-attempt-01", "source_master_asset_id": "asset-17" } },
      "edit_contracts": { "asset-18": { "asset_id": "asset-18", "source_master_asset_id": "asset-17" } }
    }
  }
}
```

ID-keyed production sidecars must already exist in their owning canonical
collection: scene-keyed maps use existing `scene_plan.scenes[].id` values and
asset-keyed maps use existing `asset_manifest.assets[].id` values. The explicit
exception is an attempt/history map such as `prompt_attempts[attempt_id]` or
`edit_attempts[edit_attempt_id]`: its stable unique attempt ID is audit identity
and must never masquerade as an asset ID. Do not invent future asset IDs during scene planning; describe the
requirement, then bind the real ID after the Asset Director creates the
canonical asset record. The sidecars
clarify and cross-reference; they never replace `description`,
`required_assets`, `prompt`, or a tool contract. Do not add arbitrary keys to
individual scene or asset objects.

## Shot-Card Sidecars

Create `scene_plan.metadata.visual_development.shot_cards[scene_id]` for each
narrative/camera-led or otherwise high-stakes scene. Deterministic/data/text
scenes use a minimal sidecar only when needed: `mode: deterministic`, canonical
`information_role`, focal hierarchy, transition intent, and explicit N/A
rationale. This is an extension/derived review view, not a
second scene ontology. Canonical scene fields remain authoritative for type,
description, timing, framing, movement, transitions, `overlay_notes`,
`shot_language`, shot/information/narrative intent, hero status, and required
assets. A sidecar may point to or summarize those values but must not redefine
them; resolve any conflict in favor of the canonical scene item.

A practical sidecar records only missing structured direction:

| Field | Direction to capture |
|---|---|
| `dramaturgy` | desire, obstacle/pressure, and visible change; map the shot job to canonical `shot_intent`, `narrative_role`, and `information_role` |
| `spatial_relationships` | power/threat/escape relationships and screen-direction continuity not already explicit in canonical framing/shot language |
| `gaze_path` | first/second/final attention target and the mechanism that controls each |
| `physical_details` | environmental pressure, body micro-action, sound anchor or motif |
| `movement_reason` | what changed to motivate the canonical camera movement, or why the shot remains static |
| `cut_reason` | eye-trace and state change motivating canonical timing/transitions |
| `structured_overlays` | exact content/placement extending canonical `overlay_notes` |
| `reference_requirements` | needed role, subject binding, inherit/ignore rules, scope, and provider capability; realized asset IDs are bound later in the asset manifest |
| `constraints` | approved non-negotiables, including exact text or safety/brand constraints |

The card may mark an item `not_applicable` when the scene is deterministic
motion graphics or a diagram. Explain why rather than silently omitting it.

## Provider-Neutral Reference Roles

References are evidence with a declared job, not a pile of images. Scene-plan
shot cards declare stable reference requirement IDs. After the Asset Director
creates or inventories the real reference asset, record it under
`asset_manifest.metadata.reference_assets[asset_id]` and bind that record back
to the requirement ID and scene ID. Assign one or more roles:

- `identity` — repeatable person, character, product, or object traits.
- `look` — palette, material, lighting, texture, or grade.
- `composition` — framing, geometry, and eye path.
- `location` — place, architecture, spatial layout, or environmental facts.
- `motion` — action cadence, camera logic, or transition behavior.
- `end_state` — target final frame for a clip boundary or extension.
- `audio` — rhythm, sound cue, or dialogue-performance reference.

The reference record must say what to preserve, what to change, and which
provider capability accepts it. Check the selected tool's real support envelope
and Layer-3 syntax before passing any reference; a role does not imply that a
provider can ingest that media type. Each record should include the canonical
`asset_id`, media type, role(s), subject or object binding, attributes to
inherit, attributes/background/people to ignore, scene or time-range scope,
priority, and temporal use (`first_frame`, `last_frame`, `key_state`, or
`style_only`) when relevant.

For the one-shot factory, query `registry.describe_video_inputs` for the exact
provider/model/mode/operation before choosing image roles. Bind literal openings
to `start_frame`, required endings to `end_frame`, supported intermediate states
to `timed_keyframe` with their times, and untimed appearance/action guidance to
ordered `reference_image` consumers. A semantic role such as `payoff_board` is
not a native pin. Grok CLI's `first_last_frame` route currently supports up to
four middle frames and fourteen references alongside its endpoints; use those
controls when they help the action. Seedance OpenArt `element2video` accepts
untimed `visualReferences`; its separate `image2video` start/end controls do not
turn element references into timed frames. Recheck the current route capability
answer and Layer 3 guidance; missing limits stay unknown, and capacity is never
a quota to fill. Declare every useful supported input in the existing shot
roles so native compilation preserves its role, order and time. Explicit required
controls remain requirements when an unsupported route cannot carry them.

## Prepare References for the Selected Video Route

Plan for the strongest useful visual evidence within the current image/source
authority. Do not optimize preparation for the fewest cheap images or fill every
available slot. Reuse clean references when they cover the shot; author additional
views or action states when they resolve a real ambiguity in silhouette, prop
construction, contact, orientation, grip, scale or free movement path. Stage the
weakest physical relationship clearly; extra images should resolve that specific
uncertainty. A character sheet, a composed opening
and an ending image have different jobs even when they share source artwork.

For recurring cast, the creator-selected actual source outranks a regenerated
master or its lineage. Choose a clean isolated appearance anchor matching that
source's face, body, material and rendering style, and reuse it for every scene.
Compare a reusable generated anchor directly to the selected original, not merely
to its own later boards; repeated reinterpretation is not source fidelity.
Reuse suitable existing assets; create a useful missing view only within current
image authority, depicting the same individual. Keep each scene's prop inventory
and ownership explicit and local. Inherit only named attributes from earlier
images; do not copy a global prop list or the old location's palette into a new
setting. Each image prompt and its `preserve` clauses describe only the current
state: concise count/owner and distinctive color/material, with only important
absences. Put changes only in their action. Exclude a stale reference prop when
needed, rather than copying the past/future inventory or long preserve walls.
Remove nonessential competing props/handling before adding constraints. Use an isolated prop
reference when a persistent design or its construction needs one. Bind boards for
a recurring story-critical prop to the same clean design, matching its silhouette,
material and visible attachments in any reverse or detail view. Retain the
common clean cast anchors for appearance. Do not daisy-chain changing appearances
or override that anchor with a new scene interpretation.

Use the existing inventory, shot roles and prompt pack; this guidance adds no
artifact, mandatory payoff field, generation allowance or approval boundary.
Choose between these treatments using the exact route's current capability
answer and the selected model's Layer-3 skill:

| Treatment | Preparation and actual video inputs |
| --- | --- |
| **Separate references consumed by video** — for example Seedance 2.5 reference mode | Supply the useful character, prop and setting references directly to the supported reference inputs. Add an action-staging image when it clarifies a difficult pose, contact or spatial relationship. Label each input's narrow job, what it preserves and which subjects it represents. Keep reference order bound to the prompt. These are untimed references unless the exact route independently exposes native timed controls. |
| **Composed starting image consumed by video** — for example H3 Max Turbo image mode | Supply the useful character, prop, setting and staging references to IMAGEGEN to construct one consistent, filmable opening. The video model receives that actual starting image, plus an ending image only when useful and supported. It does not receive the separate identity references merely because IMAGEGEN used them. |

For the composed-image route, fast briefs open on an active visible problem or
the last instant before its decisive change, rather than a neutral portrait.
Set one early observable progression target
suited to the brief, without demanding precise micro-deadlines. Define what becomes
newly visible as the action changes the situation. For a reveal, stage credible
occlusion before that change; a clue or partial view is useful when the later
reveal remains distinct. An immediate absurdity may be fully visible from the
opening. Include only the on-screen cast needed for the event, with clear actor
identifiers. Keep a necessary
bystander outside the active footprint, with visible floor/support separation.
The relevant hands/contacts read. Stage decisive grips, snags, choices and losses
before completion so the motion can show their cause; match expressions to the
character's current knowledge and emotional progression. If a reveal or reversal
requires a new actor position and camera setup, stage the resulting picture as
its own start. Connect the two readable states with a cut where the intervening
movement adds no story information. For a vertical 9:16
brief, explicitly say **vertical 9:16** in every starting-image prompt. Choose the
shot scale the action needs and keep that shot's essential bodies, props and
contacts inside the frame; a deliberate close or medium shot may crop what does
not matter, so full bodies are not a universal requirement. The selected route's
actual input contract governs pixel size and ratio mechanics; do not demand an
exact input ratio it does not require. Protect the critical action in the requested
portrait export. Avoid “wider” directions that can imply another aspect ratio. Compose the intended
movement envelope with margin around critical edges, rather than fitting only
the starting pose. Inspect
the image itself for identity, relative scale, possession, geometry, occlusion and
screen direction; compare face, head silhouette, proportions, base hue and material
with the common appearance anchor during that existing inspection. A static-camera
request does not guarantee a fixed frame.
Source ancestry records how the image was made; only the actual native input
binding establishes what the video model receives.

By default, plan clips as independently staged starts from the same appearance
anchors and an explicit current state (positions, possession, pose), so they can
be prepared in parallel and the story does not depend on one upstream job. Use an
actual outgoing frame only for genuinely continuous action, and never present a
planned illustration as an actual outgoing frame. When location, action geometry
or the dominant task materially changes, prepare a useful fresh start rather than
relying on a later internal angle to invent that staging. A few related internal shots can
efficiently share a request when their changing states remain legible. On a
start-frame-plus-text route, image-generation sources do not separately guide
identity in later internal views. Keep viewpoints purposeful and limited; prepare
a fresh start when an important new view needs its own composition or identity
evidence. Choose coverage for the brief and actual native inputs, without a
blanket single-shot rule or fixed count of starts or cuts.

For fast physical action, use concise action windows: one dominant physical event,
its visible consequence, then a brief purposeful decision or visible realization.
For a critical action, name the single observable state change in the clip's
action text and give it a readable before and after.
Place short dialogue during one simple reaction as the event lands, without
competing gestures or an idle late speaking window. Timed windows express intent,
not frame locks; keep the joke visually readable if speech timing drifts. Time
competing device effects before or after critical lines in the sound direction.
When speaker attribution is fragile, frame only the current speaker's mouth.
Cut to the next speaker for a reply, or carry the reply offscreen over a story
detail or a reaction framed clear of other mouths.
In canonical shot fields,
keep exact spoken words in dialogue, nonverbal sounds in sound direction and
motion in action; do not repeat the line in each. Preserve required source
coverage and every intended utterance, then use the compiler's prompt unchanged.
Let the actual frame carry detailed appearance. Keep concise, hard-to-infer
identity, silhouette, body mechanics and prop construction or ownership locks in
existing invariants (`shots[].preserve` for shootable packages). Match them to the
selected anchor and frame. These clauses reach the motion prompt, so author them
per shot. Omit unused cast and props from the shot cast, board and invariants.
Retain required voice-only cast bindings and mark their dialogue offscreen.
Carry consequential traits across necessary internal cuts. Avoid needless angle
reversals, close-ups and headwear handling while preserving story-relevant cuts.
Describe the relevant body/material mechanic and choose compatible poses: a
single rigid face-and-torso form rotates as one piece, with limbs moving at its
existing joints; it cannot stay horizontal while independently raising its face.
Simplify contradictory pose instructions rather than adding a negative-prompt
wall. A fluid, by contrast, may break into droplets.
Stage the actual grip and contact surface while keeping distinctive prop edges
and silhouette visible. For a push/pull, one continuous contact causes movement,
followed by visible release/separation and rest. For a flexible prop contacting a
face, a short clear path and brief contact may preserve the joke without demanding
wrapping or face-conforming deformation. These are staging options, not prop or
genre bans. Keep dependent movements few and contacts reachable.
For an important ownership change, stage the hand already near the correct
object, then show transfer and readable new ownership as the dominant action;
keep other props still and cut between distinct exchanges. Stage an essential
payoff close to contact and request contact → consequence alone. Put approach
errands, other grabs, dialogue and victorious eating in adjacent coverage.
Choose short shots for those causal boundaries within retained caps and native
roles, not a fixed image/group count. Simplify overload without erasing kinetic
comedy or changing the cast's construction; no allowance or gate is added.
For a short single-event test, simplify the mechanism while preserving its
observable consequence or consequential response. A natural expression or return
action can carry that meaning; inferred intention alone cannot replace it.
Omit needless taps, regrips, distances, gestures and camera shifts. Keep the camera
stable or describe one useful move separately from subject motion, with readable
silhouettes and prop edges. Longer stories earn time through causal escalation or
purposeful coverage rather than stretching a gesture. Plan useful finished events
before grouping them into valid native generation durations: a two-second beat may
require a five-second request, without stretching its action, speech or reaction
or adding filler. The brief determines the desired pace. Under existing edit
authority, edit observed useful intervals across the sequence, including clean
footage with dead space, while preserving completed contact, consequential
responses and recognition. Retain originals and derived provenance; disclose
unknown audio without adding an audio gate. Never cut blindly at a planned
timestamp or use a blanket speed multiplier to force the intended pace. Beat
windows express intent, not frame-accurate guarantees.

When an ending image helps, derive it from the actual starting image and the same
relevant identity/prop references, preserving the scene, geometry, camera, scale,
light and object construction while changing the intended action state. An endpoint
anchors the final arrangement, not transient contact geometry or impact timing.
Do not independently invent two attractive but incompatible endpoints. An ending used
only as planning evidence is not a last-frame pin; declare a native end consumer
only when the chosen treatment supports it. If the brief requires an exact native
endpoint, retain that requirement under the existing pinned-frame owner below.

For either treatment, the motion text carries the ordered change over time,
subject/object bindings, causal contacts, camera behavior and final observable
state. An image of a later state can guide untimed reference generation but
cannot schedule that state at a second. Keep useful time ranges in the shot text
without describing them as native timed image pins. Use provider-supported labels
and syntax; a website's `@Image` convention does not establish MCP token support.

**Same simple action, two handoffs.** A small courier places a red parcel on a
counter and releases it, leaving the parcel standing upright.

- **Reference mode:** send a courier identity view, a parcel construction view
  and the counter/room reference directly; include a contact/staging view if the
  courier-to-parcel scale or grip is ambiguous. Assign each a precise role. The
  text stages the courier screen-left and clear counter space screen-right,
  then gives the approach, parcel-base contact, release and held finish in order.
- **Image mode:** IMAGEGEN consumes those same useful references to build the
  actual opening: courier screen-left holding the parcel above the visible
  counter, correct scale and clear landing space. Video receives this composed
  opening and the placement/release instructions. If the upright final geometry
  needs an endpoint, derive it in the same scene and bind it to the supported
  native end input; otherwise the final state stays in the motion text.

This is an illustrative planning example, not an observed successful generation
or a guarantee of physical correctness. Review the returned action honestly.
The one-shot factory keeps its once-only video attempts and same-original
recovery. Only future creator-bound `image_start_review: "current_bytes_v1"`
runs permit starting-image corrections under the
[starting-image contract](../../docs/production-factory.md#future-starting-image-review-and-correction)
within remaining image authority. Historical runs retain report-only findings.
Generic manifest pipelines keep their existing authority and review requirements.

**Story fit and cost snapshot — 2026-10-15, America/New_York.** A bounded product
interaction or reaction can suit H3 Max Turbo when a strong opening carries the
needed identity and geometry; that route is not automatically lower quality.
A story that needs 20–30 seconds in one generation or several separately supplied
visual elements can fit Seedance 2.5 reference mode. H3's observed one-generation
maximum is 15 seconds; its image form supplies one required start and an optional
end, with no aspect-ratio or audio switch. Seedance's observed reference form
allows 4–30 seconds, including 1080p, and an audio switch. Recheck current forms
and eligible authority before selecting either treatment.

| Read-only OpenArt quote | Credits |
| --- | ---: |
| H3 Max Turbo, `image2video`, 10s, `768P`, one video | 200 |
| H3 Max Turbo, `image2video`, 15s, `768P`, one video | 300 |
| Seedance 2.5, `element2video`, 10s, `720p`, 9:16, audio on, one video | 1300 |
| Seedance 2.5, `element2video`, 20s, `720p`, 9:16, audio on, one video | 2605 |

These are dated connector estimates, not a price guarantee or a like-for-like
quality test: resolution and exposed audio controls differ. The quotes omit
specific reference assets and image-generation costs; changed settings can change
the charge. Do not convert these credits into invented dollar prices or treat
the snapshot as dispatch authority. Use the current quote/account bindings under
[OPENART_MCP](../../docs/OPENART_MCP.md). Provider details belong in
[Seedance 2.5](../../.agents/skills/seedance-2-5/SKILL.md) and
[MiniMax H3](../../.agents/skills/minimax-h3/SKILL.md); the Seedance owner links
official model guidance, worked vendor demos and prompt recipes separately from
empirical evidence.

## Continuity Ledger for Clip Boundaries

For a sequence of clips, maintain
`scene_plan.metadata.visual_development.continuity_ledger[scene_id]`. Each
entry owns an `entry_state` and `exit_state` with the observable facts the next
clip needs: identity/costume, pose and hand/object state, screen direction,
camera position and lens impression, lighting/weather/time, background
landmarks, palette/grade, and sound/rhythm. Include `previous_scene_id`,
`next_scene_id`, `match_strategy`, and `boundary_risk`.

During preparation, compare the immediately preceding clip's planned exit state
with the next clip's planned entry state. In the existing edit, compare the
actual last retained frame of the preceding clip with the first retained frame
of the next clip. Match consequential states for actual continuation.
For a hard-to-stage physical transition, cut from a readable initiation to a
clear completed state when the intervening motion adds no story information.
Match position and direction so the viewer can follow what changed.
For a fresh vignette, explicitly declare the reset rather than carrying unrelated
pose, possession or contact forward. State any editorial bridge (cutaway, match
cut, dissolve, reset or visible transition); do not disguise an uncontrolled
discontinuity as style.

Shot-local preparation and review may overlap only under the fixed-plan
boundary described in [`../meta/shot-preparation-overlap.md`](../meta/shot-preparation-overlap.md).
This does not waive the target's dependency closure or shared reviews. A
dependent shot must use the selected upstream attempt and observed outgoing
frame, with required continuity review; a planned or prepared board cannot
substitute for that evidence.

For fresh H3 shootable packages, the existing compiler renders the native prompt
from the same canonical fields. Write visible/audible meaning in action, dialogue,
sound, initial/end state and invariants; `script.text` is unspoken story context.
The H3 projection leaves that context and `hard_cut` bookkeeping in their bound
records rather than sending them as motion instructions. Other transition
rationales, including continuous movement, retain literal coverage. Do not repeat
invariants inside action merely because they also appear in the native prompt,
or manually paste a second H3 prompt. Actual first/last inputs determine picture
alignment; a semantic payoff asset does not create a frame pin. This prospective
projection preserves originals and makes no live quality claim.

## Current Board Inventory and Prompt Pack

Prepare one current cast/prop inventory and all board text before generating
new images. Each reused reference keeps exact current bytes, story/role
applicability and its original observation. One image can serve multiple roles
when the observation covers each state. Explicit missing slots stay unresolved;
a pre-board packet is not a reviewed-motion packet.

For the one-shot factory, make the useful-image decisions while authoring that
same inventory and prompt pack. Inspect the actual existing references against
the complete brief: character silhouette/views, prop construction, environment,
critical contact or action states, and the completed payoff when its geometry
needs visual design. Author missing useful images eagerly within the selected
route and existing image authority; zero new images is valid when clean existing
references already cover the brief. Do not invent a payoff image to satisfy a
field or minimize useful preparation to a fixed image count. Choose the images
for the story and model, without an arbitrary minimum or quality ceiling.

Each image prompt states its current visible geometry, prop presence/count,
possession/contact and important absences, with only the named attributes inherited
from its source; its intended role does not prove those facts. Inspect generated
bytes before using them and retain the actual observation. A board showing wrong
physics must not be passed as the required action state merely because its label
says “payoff.” For future creator-bound `image_start_review: "current_bytes_v1"`
factory runs, before video uses a starting image, view its actual bytes and record
the real current-SHA review through the
[starting-image contract](../../docs/production-factory.md#future-starting-image-review-and-correction).
Correct a materially wrong starting prompt and regenerate only through that
existing image flow within the run's effective image allowance (including a
supported amendment under the episode's approved scope), then review the
replacement. Retain superseded originals and node journals; never replay an
uncertain request. This grants no extra video attempt, expanded cap, account or
fallback route, and adds no creator approval stage. Native content-policy fallback
keeps its separate authority. Historical factory runs retain report-only findings;
manifest pipelines keep their existing reviewed preparation gates below.

Schedule image dependencies separately: an end-from-start image needs the
actual imported start image, while unrelated prompts/nodes can proceed. Shared
cast and payoff boards receive priority by their shot unblock count. Prepared
frame pairs do not require prior video outputs unless the authored motion plan
explicitly declares an actual outgoing-frame dependency. Required native frame
pins still need matching exact route support; an intended ending board alone
adds no native control.

Use the canonical image lifecycle described in
[`../meta/shot-preparation-overlap.md`](../meta/shot-preparation-overlap.md), then
retain one persistent reviewer's role observation. Preserve cosmetic warnings
and continue; target only essential cast/story/staging corrections within the
existing image scope and allowance. Transfer the same observation to applicable
project/delivery records instead of repeating the pixel review. Changed promoted
bytes stale affected packets/bindings/reviews; unchanged applicable roles carry.
Run the fresh exact canonical motion dry-run before existing governed dispatch.

## Animatic and Approved-Keyframe-to-Motion Handoff

Use `scene_plan.metadata.visual_development.animatic_keyframes[scene_id]` to
hold the small, reviewable plan before costly motion: beat timing, framing,
keyframe requirements, focal shift, action path, and transition intent. Do not
assign a future asset ID here. Once the Asset Director creates the keyframe,
its canonical `asset_manifest.assets[].id` becomes the stable binding. A
keyframe is ready to animate only after its dramatic job, geometry, gaze, and
continuity state are approved.

For each planned panel capture: panel/timecode and hold duration, story beat and
function, one focal anchor, foreground/midground/background jobs, implied
camera movement, emotion translated into an object or physical state, motion
shown as a frozen consequence (trajectory, differential blur, residue, or
deliberate stillness), lighting/palette, sound beneath the hold, and a
continuity/production note.

For every approved keyframe that becomes motion, create
`asset_manifest.metadata.motion_handoffs[keyframe_asset_id]` containing:

- `asset_id` and `scene_id` (existing IDs), approval status and reviewer note;
- `preserve`: identity, composition anchors, lighting/grade, and entry state;
- `change`: ordered action, camera behavior, and time-bounded evolution;
- `constraints`: duration, aspect ratio, prohibited changes, exact text, and
  provider/tool capability limits;
- `end_state` plus the next scene ID or final-frame intent.

Write motion instructions as **Change / Preserve / Constraints**, not as a
second image prompt. This gives the motion provider a stable starting frame and
prevents it from reinventing the scene.

## Required Pinned Final Frames

A described `end_state` is creative intent. When the ending image itself is a
hard requirement, record a machine-readable requirement before asset work:

```json
{
  "metadata": {
    "visual_development": {
      "shot_cards": {
        "scene-03": {
          "scene_id": "scene-03",
          "pinned_final_frame": {
            "required": true,
            "requirement_id": "door-closed-ending",
            "end_state": "The door is shut and the subject stands outside."
          }
        }
      }
    }
  }
}
```

This is a `scene_plan` excerpt; `scene-03` must already exist in `scenes`.
Describe the ending in canonical `required_assets` too. Do not invent a future
image asset ID. Once first and ending images exist and are approved, inventory
both in `asset_manifest.assets` as `type: image` with project-relative `path`,
`source_tool`, and matching `scene_id`. Bind the ending in the existing handoff:

```json
{
  "metadata": {
    "reference_assets": {
      "ending-image": {
        "asset_id": "ending-image",
        "scene_id": "scene-03",
        "requirement_id": "door-closed-ending",
        "roles": ["end_state"],
        "temporal_use": "last_frame"
      }
    },
    "motion_handoffs": {
      "starting-image": {
        "asset_id": "starting-image",
        "scene_id": "scene-03",
        "approved": true,
        "pinned_final_frame": {
          "requirement_id": "door-closed-ending",
          "asset_id": "ending-image",
          "approved": true
        }
      }
    }
  }
}
```

Keep Change / Preserve / Constraints alongside this binding. `approved: false`
can record an unfinished ending-image review; it blocks motion dispatch.
Use `lib.pinned_final_frame.pinned_final_frame_params` to validate and translate
the approved artifacts. It returns selector parameters; it does not generate
media, authorize spending, or choose a replacement route:

```python
from lib.pinned_final_frame import pinned_final_frame_params

params = pinned_final_frame_params(
    scene_plan, asset_manifest,
    scene_id="scene-03", keyframe_asset_id="starting-image",
    provider="grok", model="grok-imagine-video-1.5",
    project_dir="projects/door-scene",
)
# The explicit approved route and resolved image paths accompany:
# operation="first_last_frame", endpoint_requirement_id="door-closed-ending"
params.update(prompt="The subject exits and gently closes the door.",
              duration=6, resolution="720p",
              output_path="projects/door-scene/assets/video/scene-03.mp4")
```

Before dispatch, use the registry support envelope and selector rank preflight
with `operation: rank`, `target_operation: first_last_frame`, and these exact
endpoint/model/provider inputs. Use `provider_menu_summary().pinned_final_frame_routes` for the compact
endpoint capability menu, and `provider_menu()` for route detail. Show credential
availability and estimated cost for the approved route. A CLI route without endpoint support is a blocker;
never omit the endpoint or silently switch to paid REST. Surface the supported
alternative with its separate credentials and billing, then obtain approval for
any route change. Read the selected provider skill before generation.

On success, retain the returned `endpoint_conditioning` record in
`asset_manifest.metadata.prompt_audits[output_asset_id]`, together with
`endpoint_requirement_id`, first/last asset IDs, actual provider/model, and
request ID. Keep failures in `prompt_attempts[attempt_id]`; do not fabricate an
output asset. Do not copy credentials, authorization headers, base64 images, or
signed URL query strings into provenance.

Review the generated first and final frames against the approved references,
and review the motion between them. Endpoint conditioning constrains the
boundaries; it does not guarantee physical correctness, exact pixel matches,
or a seamless loop. The same approved image can occupy both endpoint slots for
a loop, but seam motion and audio still require inspection.

## Edit Contract

For image or video edit operations, allocate a stable `edit_attempt_id` before
the call and create `asset_manifest.metadata.edit_attempts[edit_attempt_id]`.
Name the existing `source_master_asset_id`, exactly one concrete change for the
pass, the complete preserve list, catch-all constraints for all unmentioned
material, provider/model operation, and planned output path. Keep blocked or
failed attempts here without fabricating an output asset.

On success, create the canonical output asset record and finalize the same
contract under `asset_manifest.metadata.edit_contracts[output_asset_id]`,
retaining `edit_attempt_id` plus source/output revision lineage. Never overwrite
the source master or treat a re-roll as a controlled edit.

## Readiness Check

Before a generation request leaves the assets stage, verify:

- narrative/camera-led work has concrete dramaturgy, physical details, and
  reasons to move/cut; deterministic work has information role, focal hierarchy,
  transition intent, and honest N/A fields instead;
- reference roles are complete for the intended use and supported by the tool;
- neighboring clip states either match or have an explicit bridge;
- any approved keyframe has a Change / Preserve / Constraints motion handoff;
- any image/video edit has a pre-call `edit_attempts` record and, on success, a
  finalized contract with one change, repeated preserve list, constraints, and
  explicit source/output asset lineage;
- all rich records live in top-level metadata sidecars keyed by existing IDs.

## OpenArt request preparation (conditional)

Apply this only after the approved route explicitly selects `openart_cli_video`.
The CLI route's qualified controls and billing remain separate from other providers.
A reviewed ending board expresses the completed state; it does not imply that a
native ending-frame pin is supported. Required ending pins, audio inputs and rich
reference controls block an unsupported OpenArt route; prompt wording cannot
replace them. Image-to-video carries one approved start-board upload. Its cast
identity and ending-state suitability still require named semantic review. Current
`params.image` handling is an observed qualification requirement, not a claim of
live compatibility from offline fixtures.

Authoring order, without a digest cycle:

1. Complete `artifacts/shot_contract.json` with reviewed start and end boards.
   Map each existing scene to an existing script section with `script_section_id`.
   Preserve every dialogue occurrence, including repeated identical utterances,
   with its speaker, visible/offscreen source and approved interval.
2. Call `lib.production_request.compile_prompt(project_dir, shot_id)` to build a
   readable literal prompt and source coverage for the generic workflow. For a
   governed Auto-continue request, use
   `lib.production_request.compile_provider_prompt(project_dir, shot_id, provider=...)`
   with the selected provider and, for OpenArt MCP, the selected `model`. Build the
   native request from its exact returned `prompt` and use its returned `coverage`
   unchanged. Provider guidance must fit the supported canonical authoring fields;
   do not append or rewrite instructions after compilation. Script context is
   labeled apart from spoken dialogue. Agents remain responsible for story and visual meaning;
   structural span checks do not establish semantic understanding. Review any
   intended paraphrase separately; this compiler currently requires literal source
   fragments and does not silently accept paraphrases.
3. Before a nonspending reference upload, retain
   `artifacts/upload_approval-<upload_id>.json` with exactly `version: "1.0"`,
   `upload_id`, `asset_id`, `shot_id`, `source_sha256`, `source_binding` (from
   `source_packet`), `approved_by`, `evidence_path`, and `evidence_sha256`.
   The installed upload lookup checks current reviewed reference roles, cast,
   bytes, contract planning and upstream evidence. This preliminary approval does
   not depend on a post-upload native preview or compilation review.
4. Set explicit duration, aspect ratio, resolution and qualified model/mode;
   capture and retain the actual private CLI native dry-run preview through the
   existing read-only account workflow. Pass its opaque receipt ID and SHA.
5. Call `prepare_compiled_request(inputs, native, profile, coverage=..., timing=...)`.
   Retain its closed v1 sidecar at `artifacts/compiled_request-<id>.json`. Timing
   declares language, safety margin, source-bound dominant-action and completion
   windows, and an explicit serial/parallel overlap judgment. For every utterance,
   declare language, word count, speech rate, pauses and rationale, or use approved
   measured audio with a bound measurement and approval covering every exact
   dialogue/speaker/source occurrence. No default language or rate is inferred.
6. A named reviewer examines the actual prompt/body, boards, references,
   continuity and timing. Retain `artifacts/preparation_review-<id>.json` with
   `version: "1.0"`, matching `review_id`, `reviewer`, `subject_sha256` (the
   compiled sidecar's `production_request.digest`), `status`, `evidence_kind`
   (`reviewed`, or `fixture_only` for offline tests), and exactly the five critical
   predicates: `coverage`, `reference_suitability`, `native_compatibility`,
   `continuity`, `feasibility`. Each has `status`, `severity: "critical"` and
   concrete `evidence`. Every predicate must pass; unknowns remain blocking.
7. Inputs select `compiled_request_id` and `preparation_review_id`. Those two
   IDs are governance metadata, excluded from native controls and the planned
   request digest. Obtain the exact scope/attempt approval using the existing
   digest or explicit `$upstream` template. Preflight is pure and spends nothing.

Changes to prompt, body, controls, native defaults, CLI version, account tier,
form, reference bytes/reviews, current upstream selections/reviews or timing
invalidate preparation. Rebuild the native request and compiled sidecar and obtain
a fresh named preparation review bound to the new compiled digest; preserve prior
sidecars and reviews. Dispatch rechecks and privately freezes the complete
compiled request, named review, full scope and approval evidence. Public attempt
records contain opaque IDs, hashes and redacted counterparts. No signed URLs,
tokens, native argv or private receipt paths belong in public production notes.
Offline synthetic evidence never establishes live provider compatibility.
