# Edit Director - Cinematic Pipeline

## When To Use

This stage turns the beat map into a paced cinematic timeline. Rhythm and restraint matter more than effect count.

## Prerequisites

| Layer | Resource | Purpose |
|-------|----------|---------|
| Schema | `schemas/artifacts/edit_decisions.schema.json` | Artifact validation |
| Prior artifacts | `state.artifacts["assets"]["asset_manifest"]`, `state.artifacts["scene_plan"]["scene_plan"]`, `state.artifacts["script"]["script"]` | Assets, hero frames, beat map |
| Playbook | Active style playbook | Typography and transition consistency |

## Process

### 1. Cut By Emotion First

Inspect the actual footage and assembled story context. Under existing local-edit
authority, trim idle holds, repeated looks and redundant setup before choosing
selective retiming. Shorten entrances and repeated movement once the viewer can
read who is acting and what has changed. Use separate retained intervals to
remove empty gaps between useful events.

Cuts should follow:

- emotional emphasis,
- reveal timing,
- musical turns,
- visual contrast.

Do not optimize only for information density.

### 2. Protect Strong Moments

If a look, line, or gesture is doing the work, let it live. Do not over-cover it with extra inserts.
Give the reveal time to register, then cut to the consequence or next decision.
Let a confession or meaningful silence play at its natural pace.
Keep a line and its immediate reaction in one performance. If the payoff
depends on small physical evidence, stage it clearly and use a brief insert.
Return to the same performance for the response. For a replay, use the exact
earlier frames so the edit itself tells the viewer what changed.
Keep each important ownership transfer readable through its completed new owner,
and preserve the physical payoff's contact → consequence before cutting to the
reaction or victory. Editing cannot imply a missing transfer or contact happened;
disclose absent footage rather than hiding it under a line, bite or cutaway.
Keep 1x when it serves the moment. Treat 1.25x and 1.5x as candidates judged from
actual motion and delivery, with pitch-preserving audio and complete words.
Do not invent heard words or speech-boundary timestamps. Retain uncertain speech
conservatively and keep observations honest under the current review scope.
Use [canonical derived edits](../../../docs/PRODUCTION_DERIVED_EDITS.md) to retain
authorized cuts and retimes, then inspect the resulting sequence before handoff.

### 3. Use Sound To Push The Edit

Use impacts, dropouts and only the ambience/music the current brief permits to
shape momentum. For a no-BGM native-dialogue/SFX brief, retain the named physical
sounds and otherwise silence through words, pauses and transitions; add no
musical bed or sting. This changes no audio-review or generation authority.

### 4. Use Metadata For Timing Logic

Recommended metadata keys:

- `beat_timing`
- `audio_turns`
- `title_card_windows`
- `reframe_notes`

### 5. Quality Gate

- the emotional arc is intact,
- reveals land clearly,
- title cards are sparse and timed with intent,
- strong moments are not buried under coverage.

## Common Pitfalls

- Overcutting emotional material.
- Using speed ramps or flashy transitions by default.
- Letting title cards replace editorial clarity.
