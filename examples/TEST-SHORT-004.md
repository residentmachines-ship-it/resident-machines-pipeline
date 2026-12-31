---
# TEST ITEM: cartoon mix check (renderer: mixed + cartoon_scenes: true). TEST- ids are never written to the
# calendar and can never be published. Every scene keeps a classic visual for when the cartoon mix is off.
# Plain-words pass (Dec 31): everyday words, no technical terms, one idea per scene, every number on screen.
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
cartoon: {palette: sunny, opening: question, pointer: arrow, face: round, transition: pop}   # this video's look
scenes:
  - narration: "Do you rinse dishes before the dishwasher? Most of the time, you can skip that."
    visual:
      type: diagram
      parts:
        - {name: "Dirty plates", at: [0.3, 0.3]}
        - {name: "Dishwasher", at: [0.7, 0.3]}
      links:
        - {from: "Dirty plates", to: "Dishwasher", color: mint, cue: "skip that"}
    remotion:
      scene: toon
      machine: dishwasher
      layout: A
      words:
        - {text: "Rinse first?"}
        - {text: "Skip it!", cue: "skip that"}
      moods:
        - {mood: calm}
        - {mood: happy, cue: "skip that"}
      points:
        - {part: door, cue: "the dishwasher"}
      effects:
        - {kind: sparkle, cue: "skip that"}
  - narration: "Washing one full load by hand, with the water running, can use up to twenty seven gallons. A water saving dishwasher uses three and a half gallons or less."
    visual: {type: card, big: "27 vs 3.5", title: "Gallons for one full load"}
    remotion:
      scene: tally
      layout: A
      each: "1 jug = 1 gallon"
      words:
        - {text: "By hand", cue: "by hand"}
        - {text: "27 gallons", cue: "twenty seven gallons"}
        - {text: "Dishwasher", cue: "water saving dishwasher"}
        - {text: "3.5 gallons", cue: "three and a half"}
      groups:
        - {value: 27, icon: jug, label: "By hand, water running", cue: "twenty seven gallons"}
        - {value: 3.5, display: "3.5", icon: jug, label: "Water saving dishwasher", color: mint, cue: "three and a half"}
  - narration: "The wrong way: rinsing every plate under running water. The right way: scrape the food into the trash, then load the plates."
    visual: {type: card, title: "Scrape, don't rinse", lines: ["Rinsing every plate wastes water", "Scrape food off, then load"]}
    remotion:
      scene: wrongright
      machine: dishwasher
      layout: B
      words:
        - {text: "Wrong way", cue: "the wrong way"}
        - {text: "Right way", cue: "the right way"}
      wrong: {text: "Rinse every plate under running water", cue: "the wrong way"}
      right: {text: "Scrape food into the trash, then load", cue: "the right way"}
  - narration: "Many newer dishwashers check how dirty the water is, then wash longer or shorter to match."
    visual: {type: card, title: "It checks the water", lines: ["Many newer dishwashers", "check how dirty the water is"]}
    remotion:
      scene: toon
      machine: dishwasher
      layout: B
      words:
        - {text: "It checks", cue: "check how dirty"}
        - {text: "Dirty water?", cue: "the water is"}
        - {text: "Washes to match", cue: "to match"}
      moods:
        - {mood: confused}
        - {mood: proud, cue: "to match"}
      zoom:
        - {part: display, cue: "check how dirty"}
      points:
        - {part: buttons, cue: "wash longer"}
      effects:
        - {kind: bubbles, cue: "the water is"}
  - narration: "So scrape the plates, load them, and run it full."
    visual: {type: card, title: "Scrape. Load. Run it full."}
    remotion:
      scene: toon
      machine: dishwasher
      words:
        - {text: "Scrape", cue: "scrape"}
        - {text: "Load", cue: "load them"}
        - {text: "Run it full", cue: "run it full"}
      moods:
        - {mood: happy}
      points:
        - {part: handle, cue: "load them"}
      effects:
        - {kind: sparkle, cue: "run it full"}
sources:
  - "Test item: sources are checked before any real script (Gate 2)"
---
Test script for the cartoon mix scenes (toon, tally, wrongright). Scene text above is all the pipeline reads.
Facts as in ai-employe's sample (ENERGY STAR): hand washing with the water running up to 27 gallons a load;
ENERGY STAR standard dishwashers 3.5 gallons or less a cycle; many newer models adjust the wash to how dirty
the water is.
