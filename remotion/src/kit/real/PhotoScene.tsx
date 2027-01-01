import React from "react";
import { Easing, interpolate, useCurrentFrame, useVideoConfig } from "remotion";
import { useZone } from "../../lib";
import type { KitProps } from "../../SceneRouter";
import { Camera, Chip, FocusMark, Glow, GlowKind, Photo, RealPill, RealStage, RealStyle, RealWords, clamp } from "./lib";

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
  // pull-apart depth view: the outside photo opens in two halves at t and shows this scene's inside photo
  apart?: { image: string; t: number; secs?: number };
};

/** The outside photo split down the middle; its halves slide apart and back into depth. */
const Apart: React.FC<{ src: string; t: number; secs: number; s: number; dur: number; seed: string; style?: RealStyle; w: number; h: number }> = ({ src, t, secs, s, dur, seed, style, w, h }) => {
  // eases in and out, so the opening is seen for the whole hold, not mostly in its first moment
  const p = interpolate(s, [t, t + secs], [0, 1], { ...clamp, easing: Easing.inOut(Easing.cubic) });
  if (p >= 1) return null;
  const half = (left: boolean) => (
    <div style={{ position: "absolute", top: 0, left: left ? 0 : w / 2, width: w / 2, height: h, overflow: "hidden",
      translate: `${(left ? -1 : 1) * p * w * 0.62}px 0px`, scale: 1 - 0.12 * p, opacity: p < 0.6 ? 1 : 1 - (p - 0.6) / 0.4,
      boxShadow: p > 0 ? "0 0 60px rgba(0,0,0,0.65)" : undefined }}>
      <div style={{ position: "absolute", top: 0, left: left ? 0 : -w / 2, width: w, height: h }}>
        <Photo src={src} s={Math.min(s, t)} dur={dur} move="push_in" grade={style?.grade} seed={seed} />
      </div>
    </div>
  );
  return (
    <>
      {half(true)}
      {half(false)}
      {p > 0 ? <div style={{ position: "absolute", top: 0, bottom: 0, left: w / 2 - 3 + 0 * p, width: 6, opacity: 1 - p,
        background: "linear-gradient(180deg, transparent, rgba(127,211,255,0.9), transparent)", filter: "blur(2px)" }} /> : null}
    </>
  );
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
        focus={lit ? { x: lit.point[0], y: lit.point[1], t: lit.t } : undefined}
        blur={spec.apart ? interpolate(s, [spec.apart.t, spec.apart.t + (spec.apart.secs ?? 1.1)], [10, 0], clamp) : 0}
        dim={spec.apart ? interpolate(s, [spec.apart.t, spec.apart.t + (spec.apart.secs ?? 1.1)], [0.45, 0], clamp) : 0} />
      {spec.apart ? <Apart src={spec.apart.image} t={spec.apart.t} secs={spec.apart.secs ?? 1.1} s={s} dur={spec.dur} seed={seed} style={st} w={w} h={h} /> : null}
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
