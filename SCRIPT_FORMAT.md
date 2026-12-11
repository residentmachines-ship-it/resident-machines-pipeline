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
ai_disclosure: true            # YouTube containsSyntheticMedia + Meta is_ai_generated (calendar column wins)
safety_line: true              # adds "This explains how it works. For repairs, call a licensed professional."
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
    visual: {type: flux, prompt: "cutaway of ..."}        # FLUX image; style words are added for you
    on_screen: "Short label"                              # optional text box in the safe zone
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

Rules the pipeline checks: required fields, title length, visual types, card text fitting the safe
zone, at least one narrated scene, Short length (60 s or less with music on YouTube, 90 s or less on
Reels), loudness -14 LUFS, true peak below -1 dBTP. No photo-real people in prompts (brand rule).
