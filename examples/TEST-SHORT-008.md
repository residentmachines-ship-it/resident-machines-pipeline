---
# TEST ITEM: full realistic sample, dishwasher (Balu, Jan 1: realistic base mixed with the reference videos and
# the cartoon samples). Every scene is a photo-real picture; only chips, glow, glass cards, the coral cross, big
# words and subtitles are drawn on top. Studio turn + question opening, wrong way then right way, pinned label,
# pull-apart into the inside with glowing water. 4 FLUX photos for 6 scenes (scenes 3 and 6 reuse 2 and 1).
# 5 FLUX photos for 6 scenes: the last scene shows the studio hero again. TEST- ids never reach a platform.
id: TEST-SHORT-008
format: short
title: "You can skip rinsing your dishes"
description: |
  Rinsing plates under a running tap wastes water. Scrape the food off, load the plates and run the
  dishwasher full. Realistic-look sample.
pillar: "60-Second Machine"
tags: [dishwasher, save water, how it works]
ai_disclosure: true
safety_line: true
music: auto
music_mood: ""
speed: 1.0
look: {mode: realistic, grade: daylight, opening: question, focus: spotlight, camera: pan, transition: slide}
scenes:
  - narration: "Do you rinse dishes before the dishwasher? Most of the time, you can skip that."
    visual: {type: flux, style: studio, light: "soft cool daylight blue", prompt: "a modern stainless steel built-in dishwasher with the door closed, seen from the front and slightly to the side"}
    remotion:
      scene: photo
      move: turn
      words:
        - {text: "Skip the rinse?", cue: "rinse dishes"}
  - narration: "Washing one full load by hand, with the water running, can use up to twenty seven gallons. A water saving dishwasher uses three and a half gallons or less."
    visual: {type: flux, style: photo, prompt: "a kitchen sink with the tap running, a stack of dirty plates under the stream of water"}
    remotion:
      scene: photo
      move: push_in
      words:
        - {text: "27 gallons", cue: "twenty seven gallons"}
        - {text: "3.5 gallons", cue: "three and a half"}
      glow:
        - {kind: water, path: [[0.65, 0.16], [0.63, 0.32], [0.62, 0.48]], cue: "water running"}
  - narration: "The wrong way: rinsing every plate under running water. The right way: scrape the food into the trash, then load the plates."
    visual: {type: flux, style: photo, prompt: "a kitchen sink with the tap running, a stack of dirty plates under the stream of water"}
    remotion:
      scene: wrongright
      from_scene: 2
      layout: A
      wrong: {text: "Rinse every plate", cue: "rinsing every plate", point: [0.63, 0.3]}
      right: {text: "Scrape, then load", cue: "scrape the food"}
  - narration: "A spinning arm under the rack sprays hot water up at the plates."
    visual: {type: flux, style: studio, light: "soft cool daylight blue", prompt: "a single dishwasher spray arm on its own, a long flat grey plastic bar with a row of small holes along its top and a round hub in the middle, lying flat, seen from slightly above"}
    remotion:
      scene: photo
      move: push_in
      words:
        - {text: "Hot water", cue: "hot water"}
      chips:
        - {text: "Spray arm", point: [0.5, 0.52], pin: true, cue: "spinning arm"}
      glow:
        - {kind: water, path: [[0.35, 0.5], [0.35, 0.36], [0.35, 0.22]], cue: "sprays hot water"}
        - {kind: water, path: [[0.65, 0.5], [0.65, 0.36], [0.65, 0.22]], cue: "up at the plates"}
  - narration: "Many newer dishwashers check how dirty the water is, then wash longer or shorter to match."
    visual: {type: flux, style: macro, prompt: "the bottom of an empty dishwasher tub with a small shallow pool of clean water around the round metal filter, water droplets on stainless steel"}
    remotion:
      scene: photo
      move: push_in
      apart: {from_scene: 1, cue: "many newer dishwashers"}
      words:
        - {text: "Checks the water", cue: "how dirty the water"}
        - {text: "Longer or shorter", cue: "longer or shorter"}
      glow:
        - {kind: water, path: [[0.3, 0.52], [0.5, 0.45], [0.7, 0.52]], cue: "check how dirty"}
  - narration: "So scrape the plates, load them, and run it full."
    visual: {type: flux, style: studio, light: "soft cool daylight blue", prompt: "a modern stainless steel built-in dishwasher with the door closed, seen from the front and slightly to the side"}
    remotion:
      scene: photo
      from_scene: 1
      move: pull_out
      words:
        - {text: "Scrape", cue: "scrape"}
        - {text: "Load", cue: "load them"}
        - {text: "Run it full", cue: "run it full"}
sources:
  - "Test item: sources are checked before any real script (Gate 2)"
---
Realistic sample. Facts as in TEST-SHORT-004 (ENERGY STAR: hand washing a full load can use up to 27 gallons;
an ENERGY STAR dishwasher uses 3.5 gallons or less per cycle; many newer machines have soil sensors).
