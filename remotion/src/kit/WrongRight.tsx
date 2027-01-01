import React from "react";
import { interpolate, useCurrentFrame, useVideoConfig } from "remotion";
import { Header, INK, MINT, WHITE, easeBack, prog, useZone } from "../lib";
import type { KitProps } from "../SceneRouter";
import { BigWords, CORAL, CartoonStyle, Machine, Mood, Pill, Stage, Toon, camera } from "./toon/parts";

// Cartoon mix: the wrong way, then the right way. The machine looks worried at the wrong way and
// happy at the right way; the wrong panel is crossed out when the right one arrives.
// Layout A: machine on top, panels stacked below. Layout B: machine on the left, panels on the right.
export type WrongRightSpec = {
  machine: Machine;
  style?: CartoonStyle;
  words?: { text: string; t: number }[];
  beats?: number[];
  title?: string;
  title_t?: number;
  wrong: { text: string; t: number };
  right: { text: string; t: number };
};

const Panel: React.FC<{ x: number; y: number; w: number; text: string; ok: boolean; p: number; dim: number; cross: number; size: number }> = ({
  x,
  y,
  w,
  text,
  ok,
  p,
  dim,
  cross,
  size,
}) => {
  const c = ok ? MINT : CORAL;
  return (
    <div style={{ position: "absolute", left: x, top: y, width: w, opacity: p * (1 - 0.5 * dim), translate: `0px ${interpolate(p, [0, 1], [30, 0])}px`,
      scale: interpolate(p, [0, 1], [0.9, 1]) }}>
      <div style={{ display: "flex", alignItems: "center", gap: 24, background: WHITE, border: `8px solid ${INK}`, borderRadius: 28,
        padding: "22px 26px", boxShadow: `0 10px 0 ${INK}` }}>
        <div style={{ flex: "0 0 auto", width: 84, height: 84, borderRadius: "50%", background: c, color: INK, fontWeight: 800, fontSize: 56,
          border: `6px solid ${INK}`,
          display: "flex", alignItems: "center", justifyContent: "center" }}>
          {ok ? "✓" : "✗"}
        </div>
        <div style={{ color: INK, fontWeight: 800, fontSize: size, lineHeight: 1.12, textDecorationLine: cross > 0.5 ? "line-through" : "none",
          textDecorationColor: CORAL, textDecorationThickness: 7 }}>
          {text}
        </div>
      </div>
    </div>
  );
};

export const WrongRightScene: React.FC<KitProps<WrongRightSpec>> = ({ layout, pillar, seed, spec }) => {
  const frame = useCurrentFrame();
  const { fps } = useVideoConfig();
  const z = useZone();
  const s = frame / fps;
  const words = spec.words ?? [];
  const top = words.length ? z.y0 + 230 : z.y0 + (spec.title ? z.w * 0.22 : pillar ? z.w * 0.07 : 0);
  const cam = camera(s, [], spec.beats ?? []);
  const moods: { mood: Mood; t: number }[] = [
    { mood: "calm", t: 0 },
    { mood: "worried", t: spec.wrong.t },
    { mood: "happy", t: spec.right.t },
  ];
  const pw = prog(frame, fps, spec.wrong.t, spec.wrong.t + 0.45, easeBack);
  const pr = prog(frame, fps, spec.right.t, spec.right.t + 0.45, easeBack);
  const cross = prog(frame, fps, spec.right.t, spec.right.t + 0.5);
  const B = layout === "B";
  const W = z.x1 - z.x0;
  let machine: React.ReactNode;
  let panels: React.ReactNode;
  if (B) {
    const scale = 0.74;
    machine = <Toon machine={spec.machine} cx={z.x0 + 150} cy={(top + z.y1) / 2 + 40} scale={scale} s={s} fps={fps} frame={frame} moods={moods} seed={seed} face={spec.style?.face} />;
    const px = z.x0 + 310;
    const pwid = z.x1 - px;
    panels = (
      <>
        <Panel x={px} y={top + 90} w={pwid} text={spec.wrong.text} ok={false} p={pw} dim={cross} cross={cross} size={44} />
        <Panel x={px} y={top + 480} w={pwid} text={spec.right.text} ok p={pr} dim={0} cross={0} size={44} />
      </>
    );
  } else {
    const scale = words.length ? 0.6 : 0.78;
    machine = <Toon machine={spec.machine} cx={(z.x0 + z.x1) / 2} cy={top + 250 * scale + 20} scale={scale} s={s} fps={fps} frame={frame} moods={moods}
      seed={seed} face={spec.style?.face} />;
    const py = top + 500 * scale + (words.length ? 40 : 80);
    panels = (
      <>
        <Panel x={z.x0} y={py} w={W} text={spec.wrong.text} ok={false} p={pw} dim={cross} cross={cross} size={46} />
        <Panel x={z.x0} y={py + (words.length ? 200 : 230)} w={W} text={spec.right.text} ok p={pr} dim={0} cross={0} size={46} />
      </>
    );
  }
  return (
    <Stage palette={spec.style?.palette} slot={spec.style?.slot} transition={spec.style?.transition} s={s}>
      <div style={{ position: "absolute", inset: 0, scale: cam.k, transformOrigin: `${z.w / 2}px ${(top + z.y1) / 2}px` }}>
        <svg width={z.w} height={z.h} style={{ position: "absolute", inset: 0 }}>
          {machine}
        </svg>
        {panels}
      </div>
      <Pill pillar={pillar} x={z.x0} y={z.y0 - 60} w={z.w} />
      {words.length ? (
        <BigWords words={words} s={s} frame={frame} fps={fps} x={z.x0} y={z.y0 + 30} w={z.x1 - z.x0} />
      ) : (
        <Header pillar={undefined} title={spec.title} t={spec.title_t ?? 0.1} frame={frame} fps={fps} />
      )}
    </Stage>
  );
};
