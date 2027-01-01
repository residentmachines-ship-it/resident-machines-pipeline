---
# TEST ITEM: full realistic comparison sample, fuse vs breaker (Balu, Jan 1: realistic base mixed with the
# reference videos and the cartoon samples). Every scene is a photo-real picture; VS opening only because this is a
# comparison topic. Glowing dots for electricity, pinned labels, a pull-apart into the fuse. 4 FLUX photos.
# TEST- ids never reach the calendar or a platform.
id: TEST-SHORT-009
format: short
title: "Fuse or breaker: what's the difference?"
description: |
  A fuse and a breaker do the same job. A fuse melts and has to be replaced; a breaker flips off and can
  be switched back on. Realistic-look sample.
pillar: "60-Second Machine"
tags: [fuse, circuit breaker, how it works, home electricity]
hook_type: comparison
ai_disclosure: true
safety_line: true
music: auto
music_mood: ""
speed: 1.0
look: {mode: realistic, grade: cool, opening: versus, focus: bracket, camera: tilt, transition: wipe}
scenes:
  - narration: "A fuse and a breaker do the same job. They cut the power when a wire carries too much."
    visual: {type: flux, style: macro, prompt: "a single old screw-in glass household plug fuse with a metal base and a thin metal strip visible through its glass window, on a plain dark grey surface"}
    remotion:
      scene: photovs
      right_scene: 4
      vs_cue: "breaker"
      left: {label: "Fuse", cue: "a fuse"}
      right: {label: "Breaker", cue: "a breaker"}
  - narration: "When too much electricity flows through a wire, the wire gets hot."
    visual: {type: flux, style: macro, prompt: "a short length of household copper electrical cable with the insulation stripped back at one end, on a plain workbench"}
    remotion:
      scene: photo
      move: tilt
      words:
        - {text: "Too much", cue: "too much electricity"}
        - {text: "Wire gets hot", cue: "gets hot"}
      glow:
        - {kind: current, path: [[0.08, 0.33], [0.22, 0.42], [0.37, 0.5], [0.5, 0.55]], cue: "too much electricity"}
        - {kind: heat, path: [[0.48, 0.54]], cue: "gets hot"}
  - narration: "Inside a fuse, a thin strip of metal melts and breaks the path. Then the fuse has to be replaced."
    visual: {type: flux, style: macro, prompt: "extreme close-up of the thin flat metal strip inside a household fuse, the strip melted and broken in the middle with a small dark burn mark, glass and metal around it"}
    remotion:
      scene: photo
      move: push_in
      apart: {from_scene: 1, cue: "inside a fuse", secs: 2}
      words:
        - {text: "Strip melts", cue: "melts"}
        - {text: "Replace it", cue: "replaced"}
      chips:
        - {text: "Metal strip", point: [0.5, 0.55], pin: true, cue: "thin strip"}
      glow:
        - {kind: heat, path: [[0.5, 0.55]], cue: "melts"}
  - narration: "A breaker has a switch that flips off instead. Once the problem is fixed, it can be switched back on."
    visual: {type: flux, style: macro, prompt: "a row of plain black home circuit breakers with blank unmarked switches in an open electrical panel, one breaker switch flipped to the off position", sharp: [0.31, 0.43, 0.61, 0.76], blur: [[0.42, 0.58, 0.6, 0.67], [0.31, 0.67, 0.49, 0.76], [0.6, 0.53, 0.86, 0.74], [0.32, 0.36, 0.5, 0.44]]}
    remotion:
      scene: photo
      move: push_in
      words:
        - {text: "Flips off", cue: "flips off"}
        - {text: "Back on", cue: "switched back on"}
      chips:
        - {text: "Switch", point: [0.5, 0.48], pin: true, cue: "a switch"}
  - narration: "So a fuse works once. A breaker works again and again."
    visual: {type: flux, style: macro, prompt: "a single old screw-in glass household plug fuse with a metal base and a thin metal strip visible through its glass window, on a plain dark grey surface"}
    remotion:
      scene: photovs
      from_scene: 1
      right_scene: 4
      left: {label: "Fuse", cue: "a fuse", lines: [{text: "Works once", cue: "works once"}]}
      right: {label: "Breaker", cue: "a breaker", lines: [{text: "Again and again", cue: "again and again"}]}
sources:
  - "Test item: sources are checked before any real script (Gate 2)"
---
Realistic comparison sample. Same facts as TEST-SHORT-006. Electricity scenes carry the safety line.
