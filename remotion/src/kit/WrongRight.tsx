import React from "react";
import { interpolate, useCurrentFrame, useVideoConfig } from "remotion";
import { Background, Header, INK, MINT, WHITE, easeBack, prog, useZone } from "../lib";
import type { KitProps } from "../SceneRouter";
import { CORAL, Machine, Mood, Toon } from "./toon/parts";

// Cartoon mix: the wrong way, then the right way. The machine looks worried at the wrong way and
// happy at the right way; the wrong panel is crossed out when the right one arrives.
// Layout A: machine on top, panels stacked below. Layout B: machine on the left, panels on the right.
export type WrongRightSpec = {
  machine: Machine;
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
      <div style={{ display: "flex", alignItems: "center", gap: 24, background: "rgba(14,23,38,0.92)", border: `6px solid ${c}`, borderRadius: 28,
        padding: "22px 26px" }}>
        <div style={{ flex: "0 0 auto", width: 84, height: 84, borderRadius: "50%", background: c, color: INK, fontWeight: 800, fontSize: 56,
          display: "flex", alignItems: "center", justifyContent: "center" }}>
          {ok ? "✓" : "✗"}
        </div>
        <div style={{ color: WHITE, fontWeight: 800, fontSize: size, lineHeight: 1.12, position: "relative" }}>
          {text}
          {cross > 0 ? (
            <div style={{ position: "absolute", left: 0, top: "50%", height: 8, borderRadius: 4, width: `${cross * 100}%`, background: CORAL }} />
          ) : null}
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
  const top = z.y0 + (spec.title || pillar ? z.w * 0.22 : 0);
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
    const scale = 0.62;
    machine = <Toon machine={spec.machine} cx={z.x0 + 130} cy={(top + z.y1) / 2 + 40} scale={scale} s={s} fps={fps} frame={frame} moods={moods} seed={seed} />;
    const px = z.x0 + 280;
    const pwid = z.x1 - px;
    panels = (
      <>
        <Panel x={px} y={top + 120} w={pwid} text={spec.wrong.text} ok={false} p={pw} dim={cross} cross={cross} size={42} />
        <Panel x={px} y={top + 470} w={pwid} text={spec.right.text} ok p={pr} dim={0} cross={0} size={42} />
      </>
    );
  } else {
    const scale = 0.66;
    machine = <Toon machine={spec.machine} cx={(z.x0 + z.x1) / 2} cy={top + 250 * scale + 20} scale={scale} s={s} fps={fps} frame={frame} moods={moods}
      seed={seed} />;
    const py = top + 500 * scale + 80;
    panels = (
      <>
        <Panel x={z.x0} y={py} w={W} text={spec.wrong.text} ok={false} p={pw} dim={cross} cross={cross} size={46} />
        <Panel x={z.x0} y={py + 230} w={W} text={spec.right.text} ok p={pr} dim={0} cross={0} size={46} />
      </>
    );
  }
  return (
    <Background>
      <Header pillar={pillar} title={spec.title} t={spec.title_t ?? 0.1} frame={frame} fps={fps} />
      <svg width={z.w} height={z.h} style={{ position: "absolute", inset: 0 }}>
        {machine}
      </svg>
      {panels}
    </Background>
  );
};
