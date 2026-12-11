---
# TEST ITEM: render-only pipeline check, deliberately shorter than a real 6-10 minute video.
id: TEST-LONG-001
format: long_video
title: "How a Washing Machine Knows When to Stop Filling"
description: |
  Most washers sense the water level with a simple air tube and a pressure switch.
  Test render for the Resident Machines pipeline.
pillar: "Inside the Box"
tags: [washing machine, pressure switch, how it works]
ai_disclosure: false
safety_line: true
thumbnail: {text: ["How it knows", "when to stop"], scene: 2}
scenes:
  - narration: "Your washing machine fills to the right level every time, but there is no float and no camera inside. So how does it know when to stop?"
    visual: {type: card, title: "How does a washer know when to stop filling?"}
  - narration: "The answer is a thin plastic tube connected near the bottom of the tub. As water rises, it traps air in that tube and squeezes it."
    visual: {type: flux, prompt: "cutaway of a front loading washing machine drum with a thin clear air tube running from the bottom of the tub upward"}
    on_screen: "A tube of trapped air"
  - narration: "At the top of the tube sits a pressure switch. When the air pressure reaches a set point, a small diaphragm pushes a contact, and the controller closes the water valve."
    visual: {type: flux, prompt: "small round plastic pressure switch with a hose connector, mounted on the side panel of an appliance"}
    on_screen: "The pressure switch"
  - narration: "Many newer machines use an electronic pressure sensor instead, so the controller can read the exact level and choose how much water each load needs."
    visual: {type: card, title: "Old and new", lines: ["Switch: on or off at one level", "Sensor: reads the exact level", "Both use trapped air pressure"]}
  - narration: "If the tube gets blocked or kinked, the machine can overfill or keep filling, which is why a technician checks it first."
    visual: {type: card, big: "1 tube", title: "One small part does the measuring"}
sources:
  - "Test item: sources are checked before any real script (Gate 2)"
---
Test script for the render workflow.
