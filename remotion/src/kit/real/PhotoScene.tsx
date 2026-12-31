import React from "react";
import { useCurrentFrame, useVideoConfig } from "remotion";
import { useZone } from "../../lib";
import type { KitProps } from "../../SceneRouter";
import { Camera, Chip, FocusMark, Glow, GlowKind, Photo, RealPill, RealStage, RealStyle, RealWords } from "./lib";

// Realistic: the scene's own photo-real picture with a real camera move, a focus mark on the part as
// it is named, invisible things glowing on top, and big spoken words.
export type PhotoSpec = {
  image: string;
  dur: number;
  move?: Camera;
  words?: { text: string; t: number }[];
  focus?: { point: [number, number]; size?: number; t: number }[];
  glow?: { kind: GlowKind; path: [number, number][]; t: number }[];
  chips?: { text: string; point: [number, number]; pin?: boolean; side?: "left" | "right"; t: number }[];
  beats?: number[];
  style?: RealStyle;
};

export const PhotoScene: React.FC<KitProps<PhotoSpec>> = ({ pillar, seed, spec }) => {
  const frame = useCurrentFrame();
  const { fps, width: w, height: h } = useVideoConfig();
  const z = useZone();
  const s = frame / fps;
  const st = spec.style;
  const focus = spec.focus ?? [];
  const lit = focus.filter((f) => s >= f.t - 0.2).pop();
  return (
    <RealStage transition={st?.transition} s={s}>
      <Photo src={spec.image} s={s} dur={spec.dur} move={spec.move ?? st?.camera ?? "push_in"} grade={st?.grade} seed={seed} beats={spec.beats}
        focus={lit ? { x: lit.point[0], y: lit.point[1], t: lit.t } : undefined} />
      {(spec.glow ?? []).map((g, i) => (
        <Glow key={i} kind={g.kind} path={g.path} t={g.t} s={s} w={w} h={h} />
      ))}
      {focus.map((f, i) => (
        <FocusMark key={i} x={f.point[0] * w} y={f.point[1] * h} r={(f.size ?? 0.12) * w} t={f.t} s={s} style={st?.focus} w={w} h={h} />
      ))}
      {(spec.chips ?? []).map((c, i) => (
        <Chip key={i} text={c.text} x={c.point[0] * w} y={c.point[1] * h} t={c.t} s={s} pin={c.pin} side={c.side} w={w} h={h} />
      ))}
      <RealPill pillar={pillar} x={z.x0} y={z.y0 - 60} w={z.w} />
      <RealWords words={spec.words ?? []} s={s} frame={frame} fps={fps} x={z.x0} y={z.y0 + 30} w={z.x1 - z.x0} />
    </RealStage>
  );
};
