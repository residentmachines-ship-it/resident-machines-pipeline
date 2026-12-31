import React from "react";
import { BarsScene, BarsSpec } from "./kit/Bars";
import { CycleScene, CycleSpec } from "./kit/Cycle";
import { NumberScene, NumberSpec } from "./kit/Number";
import { RevealScene, RevealSpec } from "./kit/Reveal";
import { StepsScene, StepsSpec } from "./kit/Steps";
import { ThermoScene, ThermoSpec } from "./kit/Thermo";
import { TallyScene, TallySpec } from "./kit/Tally";
import { ToonScene, ToonSpec } from "./kit/Toon";
import { VersusScene, VersusSpec } from "./kit/Versus";
import { WrongRightScene, WrongRightSpec } from "./kit/WrongRight";
import { InsideScene, InsideSpec } from "./kit/real/Inside";
import { PhotoScene, PhotoSpec } from "./kit/real/PhotoScene";
import { PhotoVsScene, PhotoVsSpec } from "./kit/real/PhotoVs";
import { RealTallyScene, RealTallySpec } from "./kit/real/RealTally";
import { RealWrongRightScene, RealWrongRightSpec } from "./kit/real/RealWrongRight";

// Times in every spec (t, title_t, ...) are seconds from the scene start, already resolved
// from the narration's word timings by pipeline/remotion_scenes.py.
export type SceneProps =
  | Base<"number", NumberSpec>
  | Base<"bars", BarsSpec>
  | Base<"thermo", ThermoSpec>
  | Base<"cycle", CycleSpec>
  | Base<"steps", StepsSpec>
  | Base<"reveal", RevealSpec>
  // cartoon mix (config.yaml cartoon_scenes: true)
  | Base<"toon", ToonSpec>
  | Base<"wrongright", WrongRightSpec>
  | Base<"tally", TallySpec>
  | Base<"versus", VersusSpec>
  // realistic look (config.yaml realistic_scenes: true)
  | Base<"photo", PhotoSpec>
  | Base<"photovs", PhotoVsSpec>
  | Base<"inside", InsideSpec>
  | Base<"rtally", RealTallySpec>
  | Base<"rwrongright", RealWrongRightSpec>;

type Base<K extends string, S> = {
  kind: K;
  layout: "A" | "B";
  width: number;
  height: number;
  frames: number;
  seed: string;
  pillar?: string;
  spec: S;
};

export type KitProps<S> = { layout: "A" | "B"; seed: string; pillar?: string; spec: S };

export const SceneRouter: React.FC<SceneProps> = (p) => {
  switch (p.kind) {
    case "number":
      return <NumberScene {...p} />;
    case "bars":
      return <BarsScene {...p} />;
    case "thermo":
      return <ThermoScene {...p} />;
    case "cycle":
      return <CycleScene {...p} />;
    case "steps":
      return <StepsScene {...p} />;
    case "reveal":
      return <RevealScene {...p} />;
    case "toon":
      return <ToonScene {...p} />;
    case "wrongright":
      return <WrongRightScene {...p} />;
    case "tally":
      return <TallyScene {...p} />;
    case "versus":
      return <VersusScene {...p} />;
    case "photo":
      return <PhotoScene {...p} />;
    case "photovs":
      return <PhotoVsScene {...p} />;
    case "inside":
      return <InsideScene {...p} />;
    case "rtally":
      return <RealTallyScene {...p} />;
    case "rwrongright":
      return <RealWrongRightScene {...p} />;
  }
};
