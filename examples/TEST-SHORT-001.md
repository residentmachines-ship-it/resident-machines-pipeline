---
# TEST ITEM: render-only pipeline check. TEST- ids are never written to the calendar and can never be published.
id: TEST-SHORT-001
format: short
title: "Your fridge doesn't make cold. It moves heat."
description: |
  A refrigerator never creates cold. It pumps heat out of the box and into your kitchen.
  Test render for the Resident Machines pipeline.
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
    visual: {type: flux, prompt: "cutaway of a refrigerator showing thin evaporator coils at the back of the food compartment"}
    on_screen: "1. Evaporator soaks up heat"
  - narration: "The compressor squeezes that warm gas, which makes it even hotter."
    visual: {type: flux, prompt: "close view of a black refrigerator compressor at the bottom rear of a fridge"}
    on_screen: "2. Compressor squeezes the gas"
  - narration: "Coils on the outside let that heat escape into the room. That's why the back of a fridge feels warm."
    visual: {type: card, title: "Where the heat goes", lines: ["Coils outside the box", "Heat spreads into the room", "The back feels warm"]}
  - narration: "Then the refrigerant passes a tiny valve, drops in pressure, turns cold, and the loop starts again."
    visual: {type: flux, prompt: "simple loop diagram style illustration of refrigerant flowing through pipes in a circle"}
    on_screen: "3. Valve drops the pressure"
sources:
  - "Test item: sources are checked before any real script (Gate 2)"
---
Test script for the render workflow. Scene text above is all the pipeline reads.
