---
# TEST ITEM: cutaway style check (labels, arrows, flow, diagram). TEST- ids never reach the calendar.
id: TEST-SHORT-002
format: short
title: "Your fridge doesn't make cold. It moves heat."
description: |
  A refrigerator never creates cold. It pumps heat out of the box and into your kitchen.
  Test render for the Resident Machines cutaway style.
pillar: "60-Second Machine"
tags: [refrigerator, how it works, home appliances]
ai_disclosure: false
music_mood: ""
speed: 1.0
safety_line: true
scenes:
  - narration: "Your fridge doesn't make cold. It moves heat out of the box, and dumps it into your kitchen."
    visual: {type: card, big: "0 cold made", title: "It moves heat instead"}
  - narration: "Inside, a liquid called refrigerant flows through thin coils. As it boils, it soaks up heat from your food."
    visual: {type: flux, style: cutaway, prompt: "a tall two-door refrigerator with the back wall of the food compartment cut away to show thin evaporator coils"}
    on_screen: "1. Evaporator soaks up heat"
    labels:
      - {text: "Evaporator coils", cue: "thin coils", point: [0.56, 0.36]}
      - {text: "Your food", cue: "your food", point: [0.40, 0.52]}
    flow:
      - {path: [[0.40, 0.56], [0.50, 0.46], [0.56, 0.38]], color: amber, cue: "soaks up heat"}
  - narration: "The compressor squeezes that warm gas, which makes it even hotter."
    visual: {type: flux, style: closeup, prompt: "a black refrigerator compressor at the bottom rear of a fridge, copper pipes attached"}
    on_screen: "2. Compressor squeezes the gas"
    labels:
      - {text: "Compressor", cue: "compressor", point: [0.50, 0.52]}
    arrows:
      - {from: [0.66, 0.60], to: [0.66, 0.38], color: amber, bend: 0.2, cue: "even hotter"}
  - narration: "Coils on the outside let that heat escape into the room. Then a tiny valve drops the pressure, the refrigerant turns cold, and the loop starts again."
    visual:
      type: diagram
      parts:
        - {name: "Evaporator", at: [0.30, 0.32], cold: true}
        - {name: "Compressor", at: [0.66, 0.32]}
        - {name: "Condenser coils", at: [0.66, 0.58], hot: true}
        - {name: "Valve", at: [0.30, 0.58], shape: circle}
      links:
        - {from: "Evaporator", to: "Compressor", color: mint}
        - {from: "Compressor", to: "Condenser coils", color: amber}
        - {from: "Condenser coils", to: "Valve", color: amber, cue: "escape into the room"}
        - {from: "Valve", to: "Evaporator", color: mint, cue: "turns cold"}
    on_screen: "3. Heat out, then round again"
sources:
  - "Test item: sources are checked before any real script (Gate 2)"
---
Cutaway style test. Scene 2 and 3 points are first guesses: after the first render, read the right
[x, y] off label_check.jpg in the preview folder and fix them here. The same prompt and id give the
same picture next time, so the corrected points stay right.
