---
# TEST ITEM: second cartoon mix sample (no-template rule: a different palette, opening, layouts, pointer,
# face and transition from TEST-SHORT-004). TEST- ids are never written to the calendar and can never be
# published. Every scene keeps a classic visual for when the cartoon mix is off.
id: TEST-SHORT-005
format: short
title: "Most of your washer's power just heats water"
description: |
  When you wash in hot water, most of the power goes into heating it. Cold water cleans everyday
  clothes. Test render for the cartoon mix scenes.
pillar: "60-Second Machine"
tags: [washing machine, how it works, saving energy]
ai_disclosure: true
safety_line: true
music: auto
music_mood: ""
speed: 1.0
cartoon: {palette: ocean, opening: surprising_number, pointer: ring, face: wide, transition: slide}
scenes:
  - narration: "When you wash in hot water, about ninety percent of the power just heats the water."
    visual:
      type: diagram
      parts:
        - {name: "Water heater", at: [0.3, 0.3], hot: true}
        - {name: "Washer", at: [0.7, 0.3]}
      links:
        - {from: "Water heater", to: "Washer", color: amber, cue: "heats the water"}
    remotion:
      scene: tally
      layout: B
      each: "All 10 = all the power it uses"
      words:
        - {text: "Hot wash", cue: "hot water"}
        - {text: "90%", cue: "ninety percent"}
        - {text: "Just heat", cue: "just heats"}
      groups:
        - {value: 9, icon: flame, label: "Heating the water", cue: "ninety percent"}
        - {value: 1, icon: bolt, label: "Everything else", cue: "just heats"}
  - narration: "Most detergents today are made to work in cold water, so everyday clothes still come out clean."
    visual: {type: card, title: "Cold water works", lines: ["Today's detergents", "work in cold water"]}
    remotion:
      scene: toon
      machine: washer
      layout: A
      words:
        - {text: "Cold water", cue: "cold water"}
        - {text: "Still clean", cue: "come out clean"}
      moods:
        - {mood: calm}
        - {mood: happy, cue: "come out clean"}
      points:
        - {part: door, cue: "everyday clothes"}
      effects:
        - {kind: bubbles, cue: "cold water"}
        - {kind: sparkle, cue: "come out clean"}
  - narration: "The wrong habit: hot water for every load. The better habit: cold water for everyday clothes."
    visual: {type: card, title: "Pick cold", lines: ["Hot for every load wastes power", "Cold for everyday clothes"]}
    remotion:
      scene: wrongright
      machine: washer
      layout: A
      words:
        - {text: "Wrong habit", cue: "the wrong habit"}
        - {text: "Better habit", cue: "the better habit"}
      wrong: {text: "Hot water for every load", cue: "the wrong habit"}
      right: {text: "Cold water for everyday clothes", cue: "the better habit"}
  - narration: "So turn the dial to cold for most loads, and keep hot water for tough, greasy stains."
    visual: {type: card, title: "Turn it to cold", lines: ["Keep hot for greasy stains"]}
    remotion:
      scene: toon
      machine: washer
      layout: B
      words:
        - {text: "Turn to cold", cue: "turn the dial"}
        - {text: "Hot for grease", cue: "greasy stains"}
      moods:
        - {mood: happy}
        - {mood: proud, cue: "greasy stains"}
      zoom:
        - {part: knob, cue: "turn the dial"}
      points:
        - {part: knob, cue: "to cold"}
sources:
  - "Test item: sources are checked before any real script (Gate 2)"
---
Second cartoon mix sample. Facts as published by ENERGY STAR and the U.S. Department of Energy: about 90% of
the energy a washer uses goes to heating the water; most detergents work in cold water. The auditor checks
the real scripts' facts; TEST- items are not audited.
