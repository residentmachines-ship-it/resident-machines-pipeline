# Cutaway style: picture prompts and scene recipes

> **Shorts with the realistic look.** When config.yaml has `realistic_scenes: true` (the realistic mix Balu
> approved on Jan 1, 2027), Shorts use photo-real pictures of the real machines and parts instead of this
> style: picture styles `photo`, `macro` and `studio`, with labels, glow and words drawn on top
> (SCRIPT_FORMAT.md, "Realistic look scenes"). This file still covers long videos, and Shorts while that
> switch is off. The brand bans hold in both styles: no photo-real people, fake damage, shocked faces or
> live electrical or gas work.

Resident Machines pictures are clean technical cutaways on the navy blueprint background, with the
labels, arrows and moving dots added in code (pipeline/motion.py). FLUX draws the machine; code draws
every word, so text in a picture is never AI-made and labels are always spelled right.

## How a prompt is built

The script's `prompt` is only the **subject**. images.py wraps it in the template for `visual.style`
and adds the shared ending: one object centred with empty space around it, navy blueprint background,
amber and mint accents, no text, no logos, no people. A leading "cutaway of" in older scripts is removed
so it isn't said twice.

| style | Use for | Template start |
|---|---|---|
| `cutaway` (default) | The whole machine with its casing opened | technical cutaway illustration of {subject}, cross-section with the casing cut open to show the parts inside, clean white line art with soft flat shading, three-quarter view |
| `isometric` | Where a machine sits in a home: closet, garage, outside wall | isometric 3D illustration of {subject}, matte clay-like flat shading, simple geometric forms, part of the casing removed to show the inside |
| `exploded` | How parts stack or fit together | exploded view technical illustration of {subject}, parts separated along one axis and evenly spaced |
| `closeup` | One part: a compressor, a breaker, a heating element | close-up cutaway illustration of {subject}, one part filling the middle of the frame |

## Writing the subject

- Name the machine, the view and the part to show: "a tall two-door refrigerator with the back wall of
  the food compartment cut away to show thin evaporator coils".
- Name the same kind of machine the narration names, in full, in every prompt of the video: "a tall round
  tank water heater", not "a water heater" (that can come out as a tankless box or a boiler). A scene on
  one part still names the machine it sits in.
- Don't count on position or direction words. FLUX often ignores "hanging from the top", "at the bottom"
  or "running down", so when the scene's point is where a part is or which way something moves, use a
  diagram (or a card) and keep the flux picture for what the part looks like.
- One machine per picture. Two machines or a whole room make labels hard to place.
- Plain physical words: copper pipes, fan blades, coiled wire, metal fins. No brand names, no model numbers.
- No people, hands or faces (brand rule), no text, no warning signs (FLUX writes gibberish letters).
- Nothing that looks like a repair in progress: no open live panels with tools, no exposed mains wiring
  being touched. The channel explains how things work; it never shows how to fix them.

## Which scene type to use

| Need | Scene |
|---|---|
| Show what the machine looks like inside | `flux` + `style: cutaway`, 1 to 3 labels |
| Show one part and what it does | `flux` + `style: closeup`, 1 label + 1 arrow |
| Show a cycle or a path (refrigerant loop, airflow, circuit) | `diagram` with links: exact, no AI |
| Show where a part sits or which way something moves (top or bottom, in or out) | `diagram`: AI pictures get positions wrong |
| A number or a myth | `card` |

Diagrams are the safe choice for anything where a wrong arrow would teach the wrong thing.

## Recipes

Refrigerator, how the cold is made:
```yaml
- narration: "Inside, refrigerant flows through thin coils. As it boils, it soaks up heat from your food."
  visual: {type: flux, style: cutaway, prompt: "a tall two-door refrigerator with the back wall of the food compartment cut away to show thin evaporator coils"}
  labels:
    - {text: "Evaporator coils", cue: "thin coils", point: [0.56, 0.36]}
  flow:
    - {path: [[0.40, 0.56], [0.50, 0.46], [0.56, 0.38]], color: amber, cue: "soaks up heat"}
```

Heat pump, where it lives:
```yaml
- narration: "The outdoor unit pulls heat from the winter air, even when it's freezing."
  visual: {type: flux, style: isometric, prompt: "a small house with a heat pump outdoor unit beside the wall and a pipe running inside"}
  labels:
    - {text: "Outdoor unit", cue: "outdoor unit"}
```

Breaker, one part:
```yaml
- narration: "A breaker has a strip of two metals. When too much current flows, it heats, bends and trips."
  visual: {type: flux, style: closeup, prompt: "a household circuit breaker with its plastic case cut open showing a bimetal strip and a spring latch"}
  labels:
    - {text: "Bimetal strip", cue: "two metals", point: [0.48, 0.50]}
  arrows:
    - {from: [0.40, 0.62], to: [0.56, 0.44], color: amber, bend: 0.25, cue: "bends"}
```

## Timing guide

- One label every 1.5 seconds at most; a Short scene carries 1 to 3.
- Cue the noun the label names, so the box lands as the word is said.
- Flow starts on the verb ("flows", "soaks up", "escapes").
