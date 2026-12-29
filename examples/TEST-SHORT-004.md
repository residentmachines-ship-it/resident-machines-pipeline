---
# TEST ITEM: cartoon mix check (renderer: mixed + cartoon_scenes: true). TEST- ids are never written to the
# calendar and can never be published. Every scene keeps a classic visual for when the cartoon mix is off.
id: TEST-SHORT-004
format: short
title: "You can skip rinsing your dishes"
description: |
  Rinsing plates before the dishwasher mostly wastes water. Scrape the food off, load, and run it full.
  Test render for the cartoon mix scenes.
pillar: "60-Second Machine"
tags: [dishwasher, how it works, saving water]
ai_disclosure: true
safety_line: true
music: auto
music_mood: ""
speed: 1.0
scenes:
  - narration: "Rinsing dishes before the dishwasher? Most of the time, you can skip it."
    visual:
      type: diagram
      parts:
        - {name: "Dirty plates", at: [0.3, 0.3]}
        - {name: "Dishwasher", at: [0.7, 0.3]}
      links:
        - {from: "Dirty plates", to: "Dishwasher", color: mint, cue: "skip it"}
    remotion:
      scene: toon
      machine: dishwasher
      layout: A
      moods:
        - {mood: calm}
        - {mood: happy, cue: "skip it"}
      say:
        - {text: "Skip the rinse!", cue: "skip it"}
      effects:
        - {kind: sparkle, cue: "skip it"}
  - narration: "Washing a full load by hand can use up to twenty seven gallons. An efficient dishwasher uses three and a half or less."
    visual: {type: card, big: "27 vs 3.5", title: "Gallons per load"}
    remotion:
      scene: tally
      layout: A
      title: "Water for one full load"
      each: "1 jug = 1 gallon"
      groups:
        - {value: 27, icon: jug, label: "By hand", cue: "twenty seven gallons"}
        - {value: 3.5, display: "3.5", icon: jug, label: "Efficient dishwasher", color: mint, cue: "three and a half"}
  - narration: "The wrong way: rinsing every plate under a running tap. The right way: scrape the food into the trash, then load."
    visual: {type: card, title: "Scrape, don't rinse", lines: ["Rinsing every plate wastes water", "Scrape food off, then load"]}
    remotion:
      scene: wrongright
      machine: dishwasher
      layout: B
      wrong: {text: "Rinse every plate under the tap", cue: "the wrong way"}
      right: {text: "Scrape food off, then load", cue: "the right way"}
  - narration: "Many newer dishwashers sense how dirty the water is, and adjust the wash to match."
    visual: {type: card, title: "It checks the water", lines: ["Many newer models sense dirt", "and adjust the wash"]}
    remotion:
      scene: toon
      machine: dishwasher
      layout: B
      moods:
        - {mood: confused}
        - {mood: proud, cue: "adjust the wash"}
      say:
        - {text: "How dirty is this water?", cue: "sense how dirty"}
        - {text: "Wash adjusted.", cue: "adjust the wash"}
      effects:
        - {kind: bubbles, cue: "sense how dirty"}
  - narration: "So scrape, load, and run it full."
    visual: {type: card, title: "Scrape. Load. Run it full."}
    remotion:
      scene: toon
      machine: dishwasher
      moods:
        - {mood: happy}
      say:
        - {text: "Scrape. Load. Run it full.", cue: "scrape"}
      effects:
        - {kind: sparkle, start: 0.2}
sources:
  - "Test item: sources are checked before any real script (Gate 2)"
---
Test script for the cartoon mix scenes (toon, tally, wrongright). Scene text above is all the pipeline reads.
