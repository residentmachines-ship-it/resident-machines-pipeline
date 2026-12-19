import React from "react";
import { interpolate, useCurrentFrame, useVideoConfig } from "remotion";
import { AMBER, Background, Header, INK, MINT, PIPE, WHITE, easeOut, prog, useZone } from "../lib";
import type { KitProps } from "../SceneRouter";

// 2 to 5 steps that appear in order as the voice reaches each one.
// Layout A: numbered timeline down the left. Layout B: cards that slide in, the current one lit.
export type StepsSpec = { title?: string; title_t?: number; steps: { text: string; t: number }[] };

export const StepsScene: React.FC<KitProps<StepsSpec>> = ({ layout, pillar, spec }) => {
  const frame = useCurrentFrame();
  const { fps } = useVideoConfig();
  const z = useZone();
  const s = frame / fps;
  const n = spec.steps.length;
  const top = z.y0 + z.w * 0.26;
  const gap = Math.min(200, (z.y1 - 60 - top) / n);
  const current = spec.steps.reduce((k, st, i) => (s >= st.t ? i : k), -1);

  return (
    <Background>
      <Header pillar={pillar} title={spec.title} t={spec.title_t ?? 0.1} frame={frame} fps={fps} />
      {layout === "A" ? (
        <svg width={z.w} height={z.h} style={{ position: "absolute", inset: 0 }}>
          <line x1={z.x0 + 40} x2={z.x0 + 40} y1={top + 40} y2={top + 40 + gap * (n - 1) * prog(frame, fps, spec.steps[0].t, spec.steps[n - 1].t + 0.4)}
            stroke={PIPE} strokeWidth={8} />
        </svg>
      ) : null}
      {spec.steps.map((st, i) => {
        const p = prog(frame, fps, st.t, st.t + 0.5, easeOut);
        const lit = i === current;
        const y = top + i * gap;
        if (layout === "A") {
          return (
            <div key={i} style={{ position: "absolute", left: z.x0, top: y, display: "flex", alignItems: "center", gap: 30, opacity: p,
              translate: `${interpolate(p, [0, 1], [-30, 0])}px 0px` }}>
              <div style={{ width: 80, height: 80, borderRadius: "50%", background: lit ? AMBER : INK, border: `6px solid ${lit ? AMBER : MINT}`,
                color: lit ? INK : WHITE, fontWeight: 800, fontSize: 40, display: "flex", alignItems: "center", justifyContent: "center" }}>
                {i + 1}
              </div>
              <div style={{ color: WHITE, fontWeight: lit ? 800 : 700, fontSize: z.w * (lit ? 0.048 : 0.042), maxWidth: z.x1 - z.x0 - 120, lineHeight: 1.15 }}>
                {st.text}
              </div>
            </div>
          );
        }
        return (
          <div key={i} style={{ position: "absolute", left: z.x0, width: z.x1 - z.x0, top: y, opacity: p * (lit ? 1 : 0.75),
            translate: `${interpolate(p, [0, 1], [i % 2 ? 60 : -60, 0])}px 0px`, background: lit ? "rgba(255,181,71,0.16)" : "rgba(14,23,38,0.85)",
            border: `4px solid ${lit ? AMBER : PIPE}`, borderRadius: 22, padding: "22px 28px", color: WHITE, fontWeight: 700, fontSize: z.w * 0.042,
            lineHeight: 1.15 }}>
            <span style={{ color: lit ? AMBER : MINT, fontWeight: 800, marginRight: 16 }}>{i + 1}</span>
            {st.text}
          </div>
        );
      })}
    </Background>
  );
};
