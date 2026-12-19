---
# TEST ITEM: Remotion kit check (renderer: mixed). TEST- ids are never written to the calendar and can never be published.
# Every scene keeps its classic visual; the remotion: block is used only when the renderer is mixed.
id: TEST-SHORT-003
format: short
title: "Your fridge moves heat. Here's the loop."
description: |
  A refrigerator never creates cold. It pumps heat out of the box and into your kitchen.
  Test render for the Remotion scene kit.
pillar: "60-Second Machine"
tags: [refrigerator, how it works, home appliances]
ai_disclosure: true
music_mood: ""
speed: 1.0
safety_line: true
scenes:
  - narration: "Your fridge keeps food below forty degrees, inside a seventy degree kitchen. It doesn't make cold. It moves heat out."
    visual: {type: card, big: "Below 40°F", title: "Inside a 70°F kitchen"}
    remotion:
      scene: thermo
      layout: A
      title: "It moves heat out"
      min: 0
      max: 100
      items:
        - {label: "Inside the fridge", temp: 38, display: "Below 40°F", color: ice, cue: "below forty degrees"}
        - {label: "Your kitchen", temp: 70, display: "70°F", color: amber, cue: "seventy degree kitchen"}
  - narration: "Inside, refrigerant flows through thin coils. As it boils, it soaks up heat from your food."
    visual: {type: flux, prompt: "cutaway of a refrigerator showing thin evaporator coils at the back of the food compartment"}
    remotion:
      scene: reveal
      highlights:
        - {point: [0.5, 0.4], text: "Evaporator coils", color: ice, cue: "thin coils"}
  - narration: "A compressor squeezes the warm gas. Coils outside let the heat escape. A valve drops the pressure, and the loop starts again."
    visual:
      type: diagram
      parts:
        - {name: "Evaporator", at: [0.3, 0.3], cold: true}
        - {name: "Compressor", at: [0.7, 0.3]}
        - {name: "Outside coils", at: [0.7, 0.55], hot: true}
        - {name: "Valve", at: [0.3, 0.55], shape: circle}
      links:
        - {from: "Evaporator", to: "Compressor", color: mint}
        - {from: "Compressor", to: "Outside coils", color: amber, cue: "squeezes"}
        - {from: "Outside coils", to: "Valve", color: amber, cue: "heat escape"}
        - {from: "Valve", to: "Evaporator", color: mint, cue: "drops the pressure"}
    remotion:
      scene: cycle
      title: "The loop"
      parts:
        - {name: "Evaporator", at: [0.3, 0.3], cold: true, start: 0.2}
        - {name: "Compressor", at: [0.7, 0.3], cue: "compressor"}
        - {name: "Outside coils", at: [0.7, 0.55], hot: true, cue: "coils outside"}
        - {name: "Valve", at: [0.3, 0.55], shape: circle, cue: "a valve"}
      links:
        - {from: "Evaporator", to: "Compressor", color: mint, cue: "compressor"}
        - {from: "Compressor", to: "Outside coils", color: amber, cue: "squeezes"}
        - {from: "Outside coils", to: "Valve", color: amber, cue: "heat escape"}
        - {from: "Valve", to: "Evaporator", color: mint, cue: "drops the pressure"}
  - narration: "That's where the heat goes. Coils outside the box, heat spreads into the room, and the back of the fridge feels warm."
    visual: {type: card, title: "Where the heat goes", lines: ["Coils outside the box", "Heat spreads into the room", "The back feels warm"]}
    remotion:
      scene: steps
      layout: B
      title: "Where the heat goes"
      steps:
        - {text: "Coils outside the box", cue: "coils outside the box"}
        - {text: "Heat spreads into the room", cue: "heat spreads"}
        - {text: "The back feels warm", cue: "feels warm"}
  - narration: "So keep the fridge at forty degrees or below, and give those coils room to breathe."
    visual: {type: card, big: "40°F", title: "Or below"}
    remotion:
      scene: number
      layout: B
      value: "40°F"
      count: {from: 70, to: 40, suffix: "°F"}
      title: "Keep it at or below"
      note: "Give the coils room to breathe"
      cue: "forty degrees"
sources:
  - "Test item: sources are checked before any real script (Gate 2)"
---
Test script for the Remotion scene kit. Scene text above is all the pipeline reads.
