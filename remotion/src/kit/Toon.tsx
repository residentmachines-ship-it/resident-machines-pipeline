import React from "react";
import { useCurrentFrame, useVideoConfig } from "remotion";
import { AMBER, Header, prog, useZone } from "../lib";
import type { KitProps } from "../SceneRouter";
import { BigWords, CartoonStyle, Effect, Effects, Machine, Mood, PARTS, Pill, Pointer, SpeechBubble, Stage, Toon, camera, current } from "./toon/parts";

// Cartoon mix: one machine with a face that reacts as the voice speaks, on one bright colour.
// Big words change with the voice, a pointer taps each part as it is named, the camera zooms onto a
// part, and a small punch-in lands on every beat, so something new happens every 1 to 2 seconds.
// Layout A: machine centred. Layout B: machine to the right.
export type ToonSpec = {
  machine: Machine;
  style?: CartoonStyle;
  title?: string;
  title_t?: number;
  words?: { text: string; t: number }[];
  moods: { mood: Mood; t: number }[];
  say?: { text: string; t: number }[];
  effects?: { kind: Effect; t: number }[];
  points?: { part: string; t: number }[];
  zoom?: { part: string; t: number }[];
  beats?: number[];
  spin?: boolean;
};

export const ToonScene: React.FC<KitProps<ToonSpec>> = ({ layout, pillar, seed, spec }) => {
  const frame = useCurrentFrame();
  const { fps } = useVideoConfig();
  const z = useZone();
  const s = frame / fps;
  const say = spec.say ?? [];
  const fx = spec.effects ?? [];
  const words = spec.words ?? [];
  const glowOn = fx.find((e) => e.kind === "glow");
  const glow = glowOn ? prog(frame, fps, glowOn.t, glowOn.t + 0.6) : 0;
  const B = layout === "B";
  const hasWords = words.length > 0;
  const scale = hasWords ? (B ? 1.0 : 1.1) : B ? 1.12 : 1.28;
  const cx = B ? z.x0 + (z.x1 - z.x0) * 0.6 : (z.x0 + z.x1) / 2;
  const cy = z.y1 - 260 * scale - 30;
  const top = hasWords ? z.y0 + 250 : z.y0 + (spec.title ? z.w * 0.22 : pillar ? z.w * 0.07 : 0);
  const bubble = say.length ? current(say, s) : null;
  const bw = B ? (z.x1 - z.x0) * 0.82 : (z.x1 - z.x0) * 0.9;
  const bx = B ? z.x0 : (z.x0 + z.x1) / 2 - bw / 2;
  const bp = bubble && s >= bubble.item.t ? prog(frame, fps, bubble.item.t, bubble.item.t + 0.35) : 0;
  const spin = spec.spin || fx.some((e) => e.kind === "air" || e.kind === "bubbles");
  const at = (part: string): [number, number] => {
    const p = PARTS[spec.machine]?.[part] ?? [0, 0];
    return [cx + p[0] * scale, cy + p[1] * scale];
  };
  const cam = camera(s, (spec.zoom ?? []).map((q) => ({ x: at(q.part)[0], y: at(q.part)[1], t: q.t })), spec.beats ?? []);
  return (
    <Stage palette={spec.style?.palette} slot={spec.style?.slot} transition={spec.style?.transition} s={s}>
      <div style={{ position: "absolute", inset: 0, scale: cam.k, transformOrigin: `${cam.fx}px ${cam.fy}px` }}>
        <svg width={z.w} height={z.h} style={{ position: "absolute", inset: 0 }}>
          {glow > 0 && spec.machine !== "bulb" ? <circle cx={cx} cy={cy} r={300 * scale} fill={AMBER} opacity={0.25 * glow} /> : null}
          <Toon machine={spec.machine} cx={cx} cy={cy} scale={scale} s={s} fps={fps} frame={frame} moods={spec.moods} seed={seed} spin={spin}
            glow={glow} face={spec.style?.face} />
          <Effects list={fx} s={s} cx={cx} cy={cy} hw={200 * scale} hh={250 * scale} seed={seed} />
          {(spec.points ?? []).map((q, i) => {
            const [x, y] = at(q.part);
            return <Pointer key={i} x={x} y={y} t={q.t} s={s} style={spec.style?.pointer} />;
          })}
        </svg>
        {bubble && bp > 0 ? (
          <SpeechBubble key={bubble.index} x={bx} y={top + 10} w={bw} text={bubble.item.text} p={bp} tailX={cx + (B ? -60 : 40)}
            tailY={cy - 250 * scale - 30} />
        ) : null}
      </div>
      <Pill pillar={pillar} x={z.x0} y={z.y0 - 60} w={z.w} />
      {hasWords ? (
        <BigWords words={words} s={s} frame={frame} fps={fps} x={z.x0} y={z.y0 + 30} w={z.x1 - z.x0} />
      ) : (
        <Header pillar={undefined} title={spec.title} t={spec.title_t ?? 0.1} frame={frame} fps={fps} />
      )}
    </Stage>
  );
};
