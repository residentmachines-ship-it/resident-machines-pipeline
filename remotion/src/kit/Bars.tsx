import React from "react";
import { interpolate, useCurrentFrame, useVideoConfig } from "remotion";
import { AMBER, Background, Header, INK, PIPE, WHITE, col, easeOut, prog, useZone } from "../lib";
import type { KitProps } from "../SceneRouter";

// 2 to 4 bars that grow when the voice names them. Layout A: vertical. Layout B: horizontal.
export type BarsSpec = {
  title?: string;
  title_t?: number;
  unit?: string;
  max?: number;
  bars: { label: string; value: number; display?: string; color?: string; t: number }[];
};

export const BarsScene: React.FC<KitProps<BarsSpec>> = ({ layout, pillar, spec }) => {
  const frame = useCurrentFrame();
  const { fps } = useVideoConfig();
  const z = useZone();
  const max = spec.max ?? Math.max(...spec.bars.map((b) => b.value)) * 1.15;
  const n = spec.bars.length;
  const top = z.y0 + z.w * 0.24;
  const bottom = z.y1 - 90;
  const txt = (b: BarsSpec["bars"][number]) => b.display ?? `${b.value}${spec.unit ? " " + spec.unit : ""}`;

  return (
    <Background>
      <Header pillar={pillar} title={spec.title} t={spec.title_t ?? 0.1} frame={frame} fps={fps} />
      {layout === "B" ? (
        spec.bars.map((b, i) => {
          const g = prog(frame, fps, b.t, b.t + 0.8, easeOut);
          const rowH = (bottom - top) / n;
          const y = top + i * rowH + rowH * 0.25;
          const full = (z.x1 - z.x0) * 0.78;
          const len = full * (b.value / max) * g;
          const c = col(b.color, AMBER);
          return (
            <div key={i} style={{ position: "absolute", left: z.x0, top: y, opacity: prog(frame, fps, b.t - 0.15, b.t + 0.2) }}>
              <div style={{ color: WHITE, fontWeight: 700, fontSize: z.w * 0.04, marginBottom: 12 }}>{b.label}</div>
              <div style={{ display: "flex", alignItems: "center", gap: 18 }}>
                <div style={{ width: len, height: rowH * 0.32, background: c, borderRadius: 12 }} />
                <div style={{ color: c, fontWeight: 800, fontSize: z.w * 0.05, opacity: g }}>{txt(b)}</div>
              </div>
            </div>
          );
        })
      ) : (
        <svg width={z.w} height={z.h} style={{ position: "absolute", inset: 0 }}>
          <line x1={z.x0} x2={z.x1} y1={bottom} y2={bottom} stroke={PIPE} strokeWidth={5} />
          {spec.bars.map((b, i) => {
            const g = prog(frame, fps, b.t, b.t + 0.8, easeOut);
            const slot = (z.x1 - z.x0) / n;
            const bw = Math.min(slot * 0.6, z.w * 0.2);
            const x = z.x0 + slot * i + (slot - bw) / 2;
            const h = (bottom - top - 120) * (b.value / max) * g;
            const c = col(b.color, AMBER);
            return (
              <g key={i} opacity={prog(frame, fps, b.t - 0.15, b.t + 0.2)}>
                <rect x={x} y={bottom - h} width={bw} height={h} rx={12} fill={c} />
                <text x={x + bw / 2} y={bottom - h - 26} fill={c} fontFamily="Inter" fontWeight={800} fontSize={z.w * 0.05} textAnchor="middle"
                  opacity={g}>{txt(b)}</text>
                <text x={x + bw / 2} y={bottom + 56} fill={WHITE} fontFamily="Inter" fontWeight={700} fontSize={z.w * 0.036} textAnchor="middle">
                  {b.label}
                </text>
              </g>
            );
          })}
        </svg>
      )}
      <div style={{ position: "absolute", inset: 0, background: INK, opacity: interpolate(frame, [0, 6], [0.35, 0], { extrapolateRight: "clamp" }) }} />
    </Background>
  );
};
