# Script file format

One file per item: `Drive/MediaCEO/Resident Machines/scripts/<ID>.md` (test items: `examples/<ID>.md`).
Markdown with YAML front matter. The pipeline reads only the front matter; the body is free notes.

```yaml
---
id: RM-2027-W02-001            # must match the calendar id and the file name
format: short                  # short (9:16, 1080x1920) or long_video (16:9, 1920x1080)
title: "Your fridge doesn't make cold. It moves heat."   # 100 characters or fewer
description: |                 # YouTube description; sources, safety line and music credit are added for you
  Two or three plain sentences.
pillar: "60-Second Machine"    # series tag shown in mint on cards and thumbnails
tags: [refrigerator, how it works]
playlist: inside-box           # optional YouTube playlist: heat-air, inside-box, power or water (playlists.yaml);
                               # left out, the video goes in the playlist its title and tags match best
ai_disclosure: true            # the AI label is now always on (owner, 19 Dec 2026); kept for the autopilot check
safety_line: true              # required: "This explains how it works. For repairs, call a licensed professional."
                               # goes on every video (description, caption, end card); false is rejected
speed: 1.0                     # voice speed, 0.7 to 1.3
voice: af_heart                # Kokoro voice (optional)
music_mood: ""                 # optional; matches the mood column in sources.csv
music: auto                    # or none for a voice-only video
meta_caption: ""               # optional Facebook/Instagram caption (default: title + first paragraph)
thumbnail: {text: ["Line one", "line two"], scene: 2}   # long videos: two lines of four words or fewer
sting_after_scene: 1           # long videos: the 2-second sting plays after this scene (0 = none)
burn_captions: true
scenes:
  - narration: "Spoken text for this scene."
    visual: {type: flux, style: cutaway, prompt: "a tall two-door refrigerator with the back wall cut away"}
                                                          # FLUX image; prompt = the subject, style adds the look
                                                          # styles: cutaway (default), isometric, exploded, closeup
    on_screen: "Short label"                              # optional text box in the safe zone
    labels:                                               # optional animated callouts (4 per Short, 6 per long video)
      - {text: "Evaporator coils", cue: "thin coils", point: [0.56, 0.36]}
    arrows:                                               # optional, drawn on when the cue is spoken
      - {from: [0.66, 0.60], to: [0.66, 0.38], color: amber, bend: 0.2, cue: "hotter"}
    flow:                                                 # optional moving dots along a path (heat, air, water)
      - {path: [[0.40, 0.56], [0.50, 0.46], [0.56, 0.38]], color: amber, cue: "soaks up heat"}
  - narration: "..."
    visual:                                               # schematic drawn in code: exact, no AI picture
      type: diagram
      parts:                                              # 2 to 6, names 18 characters or fewer
        - {name: "Evaporator", at: [0.30, 0.32], cold: true}      # cold: mint edge, hot: amber edge
        - {name: "Valve", at: [0.30, 0.58], shape: circle}        # shape: box (default) or circle
      links:                                              # pipes with moving dots, from -> to
        - {from: "Valve", to: "Evaporator", color: mint, cue: "turns cold"}   # optional via: [[x, y]] bends
  - narration: "..."
    visual: {type: card, title: "Card title", lines: ["Up to four", "short lines"]}
  - narration: "..."
    visual: {type: card, big: "40%", title: "What the number means"}
  - visual: {type: card, title: "Silent card"}
    hold: 3                                               # seconds, for a scene without narration
sources:
  - "Publisher, page title, year"                         # shown on the source card and in the description
---
```

Cutaway style (labels, arrows, flow, diagrams):
- Points are [x, y] fractions of the frame: [0, 0] top left, [1, 1] bottom right, measured on the picture
  as it first appears. The slow camera move is applied to the points, so labels stay on their part.
- `cue` is a word or phrase from the same scene's narration; the element appears when the voice says it.
  `at: 1.5` (seconds from the start of the scene) works too. With neither, elements come in one by one.
- A label with `point` gets a dot and a leader line; without `point` it joins a list under the heading.
  `side: left|right` forces where the box sits. Label text is 32 characters or fewer.
- Colours: amber = heat or hot, mint = cold or the refrigerant/air path, white = neutral.
- Label boxes stay inside the safe zone and above the captions; keep the part you point at in the
  middle 80% of the frame. Labels, arrows and flow go on flux and diagram scenes, not on cards.
- FLUX pictures can't be predicted, so points on them are first guesses. After the first render, open
  label_check.jpg in the preview folder: it shows each picture with a 10% grid and every point (L1, A1).
  Fix the numbers in the script and render again; the same id and prompt give the same picture.
  When the part can't be pointed at reliably, use a label without a point, or a diagram scene.

Rules the pipeline checks: required fields, title length, visual types, label/arrow/flow limits, cue words
spoken in the scene, points between 0 and 1, diagram parts in the safe zone, card text fitting the safe
zone, at least one narrated scene, Short length (60 s or less with music on YouTube, 90 s or less on
Reels), loudness -14 LUFS, true peak below -1 dBTP. No photo-real people in prompts (brand rule).

## How a Short starts and ends (autopilot intake checks)

Most viewers decide in the first seconds, so an autopilot Short is sent back unless:
- scene 1 is the answer picture: a narrated `flux` or `diagram` scene, never a card, and its `on_screen`
  text is not just the title (no title card). Say the answer, the number or the surprise in scene 1;
- the first line is 20 words or fewer;
- the whole narration is 100 words or fewer. Aim for 65 to 90 words, about 30 to 40 seconds with the
  3-second source card;
- nothing asks for comments, likes, shares or tags, or tells people to "wait for it" (engagement bait).

Pointing to a long video (optional): when a long video that is already live covers the same subject, add
`related_long: RM-L003` and make the last narrated scene, about the last 5 seconds, say in plain words what
that video covers, for example "Why do breakers trip? Our eight-minute video on Resident Machines walks
through all four causes." Say only what that video really shows in its first minute. Intake checks that
the id is a long video that is PUBLISHED; anything else sends the Short back.

## Plain words for every viewer (writer rule, auditor check 9)

The owner's goal: someone with no technical knowledge understands the whole video, with nothing confusing
or open to two readings. The auditor fails a script that breaks the first four rules below; the rest are
notes. There is no code check: whether a word is clear needs a reader, so the auditor is that reader.

1. Everyday words. A technical word (refrigerant, compressor, thermostat, anode, sediment, voltage,
   circuit, GFCI, BTU, efficiency rating, "less noble metal") is explained in plain words in the same
   sentence the first time it is said, or left out. After that it can be used on its own.
   Good: "a long pipe inside the tank, called the dip tube, carries the cold water down to the bottom".
   Fails: "it's made of a less noble metal than the steel of the tank" (never says what that means).
   Abbreviations are said in full first: "a GFCI, a ground fault outlet that cuts power in a split second".
2. One name per part. Once a part has a name, narration, labels and cards use that same name every time
   (not "vent pipe", then "flue", then "exhaust pipe").
3. Numbers are shown. Every number said in a scene also appears on screen in that scene, on a card,
   a label, `on_screen` text or a Remotion block. A number not worth showing is left out.
4. The picture matches the words. Each scene's picture shows the machine and the part its narration
   talks about:
   - a `flux` prompt names the same kind of machine the narration names, in full ("a tall round tank
     water heater", not "a water heater"), and the part the scene is about;
   - when the point of a scene is where a part sits or which way something moves (top or bottom, up or
     down, in or out, the path of water, air or heat), use a `diagram` scene, or a `card`. AI pictures
     often ignore position words ("hanging down from the top" came out as a pipe running sideways), so a
     flux picture alone never carries a position or a direction;
   - labels, cards and `on_screen` text say the same thing as the narration, in the same words.
5. One idea per scene (a FAIL only when one scene makes two points that would need two different
   pictures, such as how the elements heat the water and what an electric heater costs to install).
   A long-video scene may still run 40 to 90 words of one idea; use more scenes, not fewer words.
6. Short sentences, about 20 words or fewer, and "it" or "this" only when just one thing can be meant.
   (Note, not a FAIL.)

These sit beside every other rule: the 8-minute long video, the safety line, the look-alike gate and the
opening checks are unchanged. A Short's first line can still be 20 words when it explains a term, for
example "Your fridge doesn't make cold; a gas called refrigerant carries heat out of the box."

## Remotion kit scenes (optional, `renderer: mixed`)

A scene can carry a `remotion:` block beside its `visual:`. With `renderer: mixed` in config.yaml (default
`classic`), Shorts draw that scene with the Remotion kit in `remotion/`; long videos, `renderer: classic`
and any Remotion problem fall back to the scene's normal `visual:`, so every scene still needs one.
Times: `cue` (words spoken in the same scene) or `start` (seconds from the scene start); with neither,
elements come in one by one. `layout: A|B` picks the look; left out, the video id picks it, so videos differ.

```yaml
    remotion: {scene: number, value: "40°F", count: {from: 70, to: 40, suffix: "°F"}, title: "Keep it at or below",
               note: "Give the coils room", cue: "forty degrees", layout: B}       # count-up instead of a still card
    remotion: {scene: bars, title: "Heat out per unit in", unit: "units",
               bars: [{label: "Mild air", value: 3.7, cue: "mild"}, {label: "18°F air", value: 1.1, color: ice, cue: "eighteen"}]}
    remotion: {scene: thermo, min: -70, max: 40, items: [{label: "Outdoor air", temp: 20, display: "20°F", cue: "twenty"},
               {label: "Refrigerant", temp: -61, color: ice, cue: "minus sixty one"}]}
    remotion: {scene: cycle, title: "The loop", parts: [{name: "Compressor", at: [0.7, 0.3], cue: "compressor"}, ...],
               links: [{from: "Compressor", to: "Indoor coil", color: amber, cue: "hot"}]}   # same parts/links as a diagram
    remotion: {scene: steps, title: "Where the heat goes", steps: [{text: "Coils outside", cue: "coils"}, ...]}  # 2 to 5
    remotion: {scene: reveal, highlights: [{point: [0.5, 0.4], text: "Evaporator coils", cue: "thin coils"}]}  # flux scenes only
```

Limits the pipeline checks: bars 2 to 4, thermo items 1 to 3 (temps between min and max), cycle parts 2 to 6
(names 18 characters, `at` between 0.12 and 0.88, at most 0.58 down on a Short so the captions stay clear),
steps 2 to 5 (44 characters), reveal highlights 1 to 3 on a `flux` scene, cues spoken in the scene.
Reveal points are guesses on an AI picture, like label points: check them on the first render.
`examples/TEST-SHORT-003.md` uses all six; render it with test mode and `remotion_test` ticked.

## Autopilot scripts (PHASE1_OPERATIONS)

Scripts written by the weekly writer routine go to `autopilot/batches/<BATCH>__<ID>.md` in Drive, never
straight into `scripts/`. `pipeline/autopilot.py` moves them to `scripts/<ID>.md` only after every check
below passes. Ids are new each time: `RM-S012`, `RM-L004` (S = Short, L = long video). A held or
rejected video is never edited in place; a later batch writes a new id with `replaces: RM-S009`.

Extra front-matter fields (required on autopilot scripts):

```yaml
angle: "What this video adds that the usual videos on this topic don't (40+ characters)."
hook_type: question            # question, surprise, scenario, myth, number, comparison or story
replaces: RM-S009              # optional: the held video this one stands in for
ai_disclosure: true            # always true on autopilot videos (AI label on every upload)
sources:                       # at least 3 with links, from 2+ sites, 1+ primary (government,
  - "U.S. Department of Energy, Refrigerators - https://www.energy.gov/..."   # standards body, university or maker)
```

Body: a fact-check table, one row per claim, with the source for each:

```
| Claim | Source |
|---|---|
| A fridge moves heat out of the box; it doesn't make cold | energy.gov page on refrigerators |
```

Hard gate (pipeline/originality.py, cannot be overridden by a routine): narration, opening line,
closing line, title, thumbnail text and scene layout are compared with every earlier video and with the
rest of the batch; too close sends the item back. A batch also needs varied hook types (3 or fewer of one
kind), varied Short layouts (2 or fewer the same) and 3+ pillars when it has 5+ Shorts. Long videos need
1,350+ narration words (about 8.4 minutes; qc.py still fails anything under 8:00).

## How a long video starts (autopilot intake checks)

Viewers who arrive from a Short expect the answer that Short promised, straight away. An autopilot long
video is sent back unless:
- scene 1 is a narrated `flux` or `diagram` scene that shows and says the answer, never a card;
- scene 1's narration is 28 words or fewer, about the first 10 seconds read aloud;
- the first two scenes have no slow intro: no greeting, no "in this video", no "before we start",
  no list of words to learn first, no ask to subscribe (an ask at the very end is fine);
- `sting_after_scene` is 0 (no sting) or 3 or later;
- nothing asks for comments, likes, shares or tags.
After the opening, build the full explanation as before: 1,350+ narration words, 8 minutes minimum.
