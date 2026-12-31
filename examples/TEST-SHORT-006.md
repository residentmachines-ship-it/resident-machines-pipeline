---
# TEST ITEM: comparison sample for the cartoon mix (versus scene, no-template look different from
# TEST-SHORT-004). TEST- ids are never written to the calendar and can never be published.
# Every scene keeps a classic visual for when the cartoon mix is off.
id: TEST-SHORT-006
format: short
title: "Fuse or breaker: what's the difference?"
description: |
  A fuse and a breaker do the same job. A fuse melts and has to be replaced; a breaker flips off and can
  be switched back on. Test render for the cartoon mix scenes.
pillar: "60-Second Machine"
tags: [fuse, circuit breaker, how it works, home electricity]
hook_type: comparison
ai_disclosure: true
safety_line: true
music: auto
music_mood: ""
speed: 1.0
cartoon: {palette: citrus, opening: versus, pointer: wand, face: dots, transition: wipe}
scenes:
  - narration: "A fuse and a breaker do the same job. They cut the power when a wire carries too much."
    visual:
      type: diagram
      parts:
        - {name: "Fuse", at: [0.3, 0.3]}
        - {name: "Breaker", at: [0.7, 0.3]}
      links:
        - {from: "Fuse", to: "Breaker", color: amber, cue: "the same job"}
    remotion:
      scene: versus
      vs_cue: "and a breaker"
      words:
        - {text: "Same job", cue: "the same job"}
        - {text: "Cut the power", cue: "cut the power"}
      left: {machine: fuse_box, label: "Fuse", cue: "a fuse",
             lines: [{text: "Cuts the power", cue: "cut the power"}]}
      right: {machine: panel, label: "Breaker", cue: "a breaker",
              lines: [{text: "Cuts the power", cue: "cut the power"}]}
  - narration: "When too much electricity flows through a wire, the wire gets hot."
    visual: {type: card, title: "Too much flow", lines: ["Too much electricity", "makes a wire hot"]}
    remotion:
      scene: toon
      machine: fuse_box
      layout: B
      words:
        - {text: "Too much", cue: "too much electricity"}
        - {text: "Wire gets hot", cue: "gets hot"}
      moods:
        - {mood: calm}
        - {mood: worried, cue: "gets hot"}
      effects:
        - {kind: current, cue: "flows through"}
        - {kind: heat, cue: "gets hot"}
  - narration: "Inside a fuse, a thin strip of metal melts and breaks the path. Then the fuse has to be replaced."
    visual: {type: card, title: "A fuse melts", lines: ["A thin metal strip melts", "The fuse has to be replaced"]}
    remotion:
      scene: toon
      machine: fuse_box
      layout: A
      words:
        - {text: "It melts", cue: "melts"}
        - {text: "Replace it", cue: "has to be replaced"}
      moods:
        - {mood: worried}
        - {mood: tired, cue: "has to be replaced"}
      zoom:
        - {part: fuses, cue: "thin strip"}
      points:
        - {part: fuses, cue: "melts"}
  - narration: "A breaker has a switch that flips off instead. Once the problem is fixed, it can be switched back on."
    visual: {type: card, title: "A breaker flips off", lines: ["It flips off", "and can be switched back on"]}
    remotion:
      scene: toon
      machine: panel
      layout: B
      words:
        - {text: "Flips off", cue: "flips off"}
        - {text: "Back on", cue: "switched back on"}
      moods:
        - {mood: confused}
        - {mood: happy, cue: "switched back on"}
      points:
        - {part: switch, cue: "flips off"}
        - {part: switch, cue: "switched back on"}
      effects:
        - {kind: glow, cue: "switched back on"}
  - narration: "So a fuse works once. A breaker works again and again."
    visual: {type: card, title: "Fuse: once. Breaker: again and again."}
    remotion:
      scene: versus
      vs_cue: "so a fuse"
      words:
        - {text: "Works once", cue: "works once"}
        - {text: "Again and again", cue: "again and again"}
      left: {machine: fuse_box, label: "Fuse", start: 0.1, moods: [{mood: tired}],
             lines: [{text: "Works once", cue: "works once"}]}
      right: {machine: panel, label: "Breaker", start: 0.2, moods: [{mood: calm}, {mood: proud, cue: "again and again"}],
              lines: [{text: "Again and again", cue: "again and again"}]}
sources:
  - "Test item: sources are checked before any real script (Gate 2)"
---
Comparison sample. Plain facts: a fuse and a circuit breaker both stop the flow of electricity when a circuit
carries too much current; a fuse's metal strip melts and the fuse must be replaced, a breaker trips and can be
reset. The video shows no repair steps; the safety line goes on as on every video.
