---
# TEST ITEM: 10-second realistic preview (Balu, Dec 31: "can you give me small sample like 5 to 10 sec").
# realistic_scenes look: photo-real FLUX picture with a real camera move, a realistic count over the blurred
# photo, amber word box captions. TEST- ids are never written to the calendar and can never be published.
id: TEST-SHORT-007
format: short
title: "You can skip rinsing your dishes"
description: |
  Rinsing plates before the dishwasher mostly wastes water. Realistic-look preview.
pillar: "60-Second Machine"
tags: [dishwasher, how it works, saving water]
ai_disclosure: true
safety_line: true
music: auto
music_mood: ""
speed: 1.0
look: {mode: realistic, grade: warm, opening: question, focus: ring, camera: push_in, transition: pop}
scenes:
  - narration: "Rinsing dishes first? Most of the time, you can skip it."
    visual: {type: flux, style: photo, prompt: "a modern stainless steel dishwasher with its door open and the lower rack pulled out holding clean white plates, built into a bright home kitchen, soft morning daylight"}
    remotion:
      scene: photo
      words:
        - {text: "Rinse first?"}
        - {text: "Skip it!", cue: "skip it"}
      focus:
        - {point: [0.5, 0.6], size: 0.24, cue: "skip it"}
  - narration: "Efficient dishwashers use three and a half gallons or less."
    visual: {type: card, big: "3.5 gallons", title: "or less per load"}
    remotion:
      scene: tally
      backdrop: 1
      each: "1 jug = 1 gallon"
      words:
        - {text: "Efficient", cue: "efficient dishwashers"}
        - {text: "3.5 gallons", cue: "three and a half"}
      groups:
        - {value: 3.5, display: "3.5", icon: jug, label: "gallons per load", cue: "three and a half"}
sources:
  - "Test item: sources are checked before any real script (Gate 2)"
---
Realistic preview. Fact as published by ENERGY STAR: certified standard dishwashers use 3.5 gallons or less a cycle.
