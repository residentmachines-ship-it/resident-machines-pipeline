import React from "react";
import { interpolate, useCurrentFrame, useVideoConfig } from "remotion";
import { INK, WHITE, easeBack, prog, useZone } from "../lib";
import type { KitProps } from "../SceneRouter";
import { BigWords, CartoonStyle, Machine, Mood, Pill, Stage, Toon, camera, toneOf } from "./toon/parts";

// Cartoon mix, comparison topics only (hook_type: comparison): two machines side by side on two colours,
// a big "VS" badge that pops in, then 1 to 3 short facts under each side as the voice says them.
export type VersusSide = { machine: Machine; label: string; t: number; lines?: { text: string; t: number }[]; moods?: { mood: Mood; t: number }[] };
const VS_SCALE = 0.8;

export type VersusSpec = { left: VersusSide; right: VersusSide; vs_t: number; style?: CartoonStyle; words?: { text: string; t: number }[]; beats?: number[] };

const Side: React.FC<{ side: VersusSide; x: number; w: number; top: number; s: number; frame: number; fps: number; seed: string; face?: CartoonStyle["face"] }> = ({
  side,
  x,
  w,
  top,
  s,
  frame,
  fps,
  seed,
  face,
}) => {
  const p = prog(frame, fps, side.t, side.t + 0.45, easeBack);
  const lines = side.lines ?? [];
  const scale = VS_SCALE;
  const cy = top + 250 * scale + 30;
  return (
    <>
      <svg width={x + w} height={cy + 300} style={{ position: "absolute", left: 0, top: 0, overflow: "visible" }}>
        <Toon machine={side.machine} cx={x + w / 2} cy={cy} scale={scale} s={s} fps={fps} frame={frame} moods={side.moods ?? [{ mood: "calm", t: 0 }]}
          seed={seed} enter={side.t} face={face} />
      </svg>
      <div style={{ position: "absolute", left: x, width: w, top: cy + 250 * scale + 40, textAlign: "center", opacity: p,
        scale: interpolate(p, [0, 1], [0.7, 1]) }}>
        <span style={{ display: "inline-block", background: WHITE, color: INK, border: `7px solid ${INK}`, borderRadius: 22, padding: "8px 26px",
          fontWeight: 800, fontSize: 56 }}>
          {side.label}
        </span>
      </div>
      {lines.map((ln, i) => {
        const q = prog(frame, fps, ln.t, ln.t + 0.35, easeBack);
        if (q <= 0) return null;
        return (
          <div key={i} style={{ position: "absolute", left: x + 10, width: w - 20, top: cy + 250 * scale + 140 + i * 70, textAlign: "center",
            opacity: q, translate: `0px ${interpolate(q, [0, 1], [24, 0])}px`, color: INK, fontWeight: 800, fontSize: 40, lineHeight: 1.1 }}>
            <span style={{ background: "rgba(255,255,255,0.85)", borderRadius: 16, padding: "6px 14px", boxDecorationBreak: "clone" }}>{ln.text}</span>
          </div>
        );
      })}
    </>
  );
};

export const VersusScene: React.FC<KitProps<VersusSpec>> = ({ pillar, seed, spec }) => {
  const frame = useCurrentFrame();
  const { fps } = useVideoConfig();
  const z = useZone();
  const s = frame / fps;
  const words = spec.words ?? [];
  const top = words.length ? z.y0 + 220 : z.y0 + 40;
  const mid = (z.x0 + z.x1) / 2;
  const half = (z.x1 - z.x0) / 2;
  const slot = spec.style?.slot ?? 0;
  const right = toneOf(spec.style?.palette, slot + 1);
  const vs = prog(frame, fps, spec.vs_t, spec.vs_t + 0.45, easeBack);
  const cam = camera(s, [], spec.beats ?? []);
  const wobble = Math.sin(s * 5) * 4;
  return (
    <Stage palette={spec.style?.palette} slot={slot} transition={spec.style?.transition} s={s}>
      <svg width={z.w} height={z.h} style={{ position: "absolute", inset: 0 }}>
        <polygon points={`${mid + 60},0 ${z.w},0 ${z.w},${z.h} ${mid - 60},${z.h}`} fill={right.fill} />
        <line x1={mid + 60} y1={0} x2={mid - 60} y2={z.h} stroke={INK} strokeWidth={12} />
      </svg>
      <div style={{ position: "absolute", inset: 0, scale: cam.k, transformOrigin: `${mid}px ${(top + z.y1) / 2}px` }}>
        <Side side={spec.left} x={z.x0 - 10} w={half} top={top} s={s} frame={frame} fps={fps} seed={`${seed}:L`} face={spec.style?.face} />
        <Side side={spec.right} x={mid + 10} w={half} top={top} s={s} frame={frame} fps={fps} seed={`${seed}:R`} face={spec.style?.face} />
        {vs > 0 ? (
          <div style={{ position: "absolute", left: mid - 95, top: top + 250 * VS_SCALE + 30 - 95, width: 190, height: 190, borderRadius: "50%", background: INK,
            border: `10px solid ${WHITE}`, color: WHITE, fontWeight: 800, fontSize: 92, display: "flex", alignItems: "center", justifyContent: "center",
            scale: interpolate(vs, [0, 1], [0.2, 1]), rotate: `${-8 + wobble}deg` }}>
            VS
          </div>
        ) : null}
      </div>
      <Pill pillar={pillar} x={z.x0} y={z.y0 - 60} w={z.w} />
      {words.length ? <BigWords words={words} s={s} frame={frame} fps={fps} x={z.x0} y={z.y0 + 30} w={z.x1 - z.x0} /> : null}
    </Stage>
  );
};

