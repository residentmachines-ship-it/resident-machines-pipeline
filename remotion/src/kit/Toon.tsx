import React from "react";
import { useCurrentFrame, useVideoConfig } from "remotion";
import { AMBER, Background, Header, prog, useZone } from "../lib";
import type { KitProps } from "../SceneRouter";
import { Effect, Effects, Machine, Mood, SpeechBubble, Toon, current } from "./toon/parts";

// Cartoon mix: one machine with a face that reacts as the voice speaks. Moods change on cues, a short
// speech bubble says the point in plain words, and simple effects (heat, cold, water...) show what happens.
// Layout A: machine centred, bubble above it. Layout B: machine lower right, bubble upper left.
export type ToonSpec = {
  machine: Machine;
  title?: string;
  title_t?: number;
  moods: { mood: Mood; t: number }[];
  say?: { text: string; t: number }[];
  effects?: { kind: Effect; t: number }[];
  spin?: boolean;
};

export const ToonScene: React.FC<KitProps<ToonSpec>> = ({ layout, pillar, seed, spec }) => {
  const frame = useCurrentFrame();
  const { fps } = useVideoConfig();
  const z = useZone();
  const s = frame / fps;
  const say = spec.say ?? [];
  const fx = spec.effects ?? [];
  const glowOn = fx.find((e) => e.kind === "glow");
  const glow = glowOn ? prog(frame, fps, glowOn.t, glowOn.t + 0.6) : 0;
  const top = z.y0 + (spec.title ? z.w * 0.22 : pillar ? z.w * 0.07 : 0);
  const B = layout === "B";
  const scale = B ? 1.12 : 1.28;
  const cx = B ? z.x0 + (z.x1 - z.x0) * 0.6 : (z.x0 + z.x1) / 2;
  const cy = z.y1 - 260 * scale - 30;
  const bubble = say.length ? current(say, s) : null;
  const bw = B ? (z.x1 - z.x0) * 0.82 : (z.x1 - z.x0) * 0.9;
  const bx = B ? z.x0 : (z.x0 + z.x1) / 2 - bw / 2;
  const by = top + 10;
  const bp = bubble && s >= bubble.item.t ? prog(frame, fps, bubble.item.t, bubble.item.t + 0.35) : 0;
  const spin = spec.spin || fx.some((e) => e.kind === "air" || e.kind === "bubbles");
  return (
    <Background>
      <Header pillar={pillar} title={spec.title} t={spec.title_t ?? 0.1} frame={frame} fps={fps} />
      <svg width={z.w} height={z.h} style={{ position: "absolute", inset: 0 }}>
        {glow > 0 && spec.machine !== "bulb" ? <circle cx={cx} cy={cy} r={300 * scale} fill={AMBER} opacity={0.14 * glow} /> : null}
        <Toon machine={spec.machine} cx={cx} cy={cy} scale={scale} s={s} fps={fps} frame={frame} moods={spec.moods} seed={seed} spin={spin}
          glow={glow} />
        <Effects list={fx} s={s} cx={cx} cy={cy} hw={200 * scale} hh={250 * scale} seed={seed} />
      </svg>
      {bubble && bp > 0 ? (
        <SpeechBubble key={bubble.index} x={bx} y={by} w={bw} text={bubble.item.text} p={bp} tailX={cx + (B ? -60 : 40)} tailY={cy - 250 * scale - 30} />
      ) : null}
    </Background>
  );
};
