---
# TEST ITEM: 10-second realistic preview (Balu, Dec 31). Realism check: every scene is a photo-real picture;
# only chips, glow, big words and subtitles are drawn, on top. TEST- ids never reach the calendar or a platform.
# A: studio hero turn. B: real kitchen photo with a "Spray arm" chip and glowing water. C: close-up of the
# small pool of water at the bottom, glowing.
id: TEST-SHORT-007
format: short
title: "What really cleans your dishes"
description: |
  A spray arm shoots hot water at every plate, and a small pool of water at the bottom is reused again and
  again. Realistic-look preview.
pillar: "60-Second Machine"
tags: [dishwasher, how it works]
ai_disclosure: true
safety_line: true
music: auto
music_mood: ""
speed: 1.0
look: {mode: realistic, grade: warm, opening: close_up, focus: ring, camera: push_in, transition: pop}
scenes:
  - narration: "Here's what really cleans your dishes."
    visual: {type: flux, style: studio, light: "soft warm amber", prompt: "a modern stainless steel built-in dishwasher with the door closed, seen from the front and slightly to the side"}
    remotion:
      scene: photo
      move: turn
      words:
        - {text: "What cleans?"}
  - narration: "A spinning spray arm shoots hot water up at every plate."
    visual: {type: flux, style: photo, prompt: "looking down into an open dishwasher with the lower rack pulled out and no dishes, the long plastic spray arm on the bottom of the tub clearly visible, jets of water spraying upward from the spray arm"}
    remotion:
      scene: photo
      move: push_in
      words:
        - {text: "Hot water", cue: "hot water"}
      chips:
        - {text: "Spray arm", point: [0.5, 0.7], pin: true, cue: "spray arm"}
      glow:
        - {kind: water, path: [[0.35, 0.78], [0.38, 0.6], [0.42, 0.42]], cue: "shoots hot water"}
        - {kind: water, path: [[0.65, 0.78], [0.62, 0.6], [0.58, 0.42]], cue: "every plate"}
  - narration: "Underneath, a small pool of water gets used again and again."
    visual: {type: flux, style: macro, prompt: "the bottom of an empty dishwasher tub with a small shallow pool of clean water around the round metal filter, water droplets on stainless steel"}
    remotion:
      scene: photo
      move: pull_out
      words:
        - {text: "Small pool", cue: "small pool"}
        - {text: "Used again", cue: "again and again"}
      glow:
        - {kind: water, path: [[0.3, 0.52], [0.5, 0.45], [0.7, 0.52]], cue: "small pool"}
sources:
  - "Test item: sources are checked before any real script (Gate 2)"
---
Realistic preview. Plain facts: a dishwasher's spray arms spin and spray water up at the dishes; a small amount
of water collects at the bottom (the sump) and the pump sends it round again during each wash.
