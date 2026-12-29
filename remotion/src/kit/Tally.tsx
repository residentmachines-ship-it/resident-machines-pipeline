import React from "react";
import { interpolate, useCurrentFrame, useVideoConfig } from "remotion";
import { AMBER, Background, Header, MINT, WHITE, col, easeBack, prog, useZone } from "../lib";
import type { KitProps } from "../SceneRouter";
import { Icon, IconShape } from "./toon/parts";

// Cartoon mix: a number shown as objects you can count (12 jugs of water, 3 flames), one popping in at a
// time with a counter beside them. An optional second group sits underneath for a comparison.
// Layout A: grid of objects. Layout B: objects drop into a row-by-row stack from above.
type Group = { value: number; icon: Icon; label: string; color?: string; display?: string; t: number };
export type TallySpec = { title?: string; title_t?: number; each?: string; groups: Group[] };

const GroupView: React.FC<{ g: Group; x: number; y: number; w: number; h: number; layout: "A" | "B"; frame: number; fps: number; accent: string }> = ({
  g,
  x,
  y,
  w,
  h,
  layout,
  frame,
  fps,
  accent,
}) => {
  const n = Math.max(1, Math.ceil(g.value));
  const half = g.value < n; // 3.5 draws three objects and half of a fourth
  const spread = Math.min(2.2, 0.1 * n + 0.4);
  const head = 120;
  const area = { w, h: h - head };
  let cols = Math.ceil(Math.sqrt((n * area.w) / area.h));
  cols = Math.max(1, Math.min(n, cols));
  const rows = Math.ceil(n / cols);
  const cell = Math.min(area.w / cols, area.h / rows, 170);
  const ox = x + (w - cell * cols) / 2;
  const oy = y + head + (area.h - cell * rows) / 2;
  const s = frame / fps;
  const shown = Math.min(n, Math.max(0, Math.floor(((s - g.t) / spread) * n) + 1));
  const labelP = prog(frame, fps, g.t, g.t + 0.4);
  return (
    <>
      <div style={{ position: "absolute", left: x, top: y, width: w, display: "flex", alignItems: "baseline", gap: 22, opacity: labelP }}>
        <span style={{ color: accent, fontWeight: 800, fontSize: 96, lineHeight: 1 }}>
          {s < g.t ? 0 : shown < n ? shown : g.display ?? String(g.value)}
        </span>
        <span style={{ color: WHITE, fontWeight: 800, fontSize: 46, lineHeight: 1.1 }}>{g.label}</span>
      </div>
      <svg width={x + w + 40} height={y + h + 40} style={{ position: "absolute", left: 0, top: 0, overflow: "visible" }}>
        {Array.from({ length: n }).map((_, i) => {
          const t0 = g.t + (spread * i) / n;
          const p = prog(frame, fps, t0, t0 + 0.35, easeBack);
          if (p <= 0) return null;
          const r = Math.floor(i / cols);
          const c = i % cols;
          const cxp = ox + cell * (c + 0.5);
          const cyp = oy + cell * (r + 0.5);
          const k = (cell * 0.82) / 100;
          const drop = layout === "B" ? interpolate(p, [0, 1], [-260, 0]) : 0;
          const sc = layout === "B" ? 1 : p;
          const cut = half && i === n - 1;
          return (
            <g key={i} transform={`translate(${cxp} ${cyp + drop}) scale(${k * sc})`} opacity={layout === "B" ? Math.min(1, p * 2) : 1}>
              {cut ? (
                <>
                  <defs>
                    <clipPath id={`half-${g.icon}-${i}`}>
                      <rect x={-60} y={-60} width={60} height={120} />
                    </clipPath>
                  </defs>
                  <g opacity={0.25}>
                    <IconShape icon={g.icon} color={g.color ? col(g.color) : undefined} />
                  </g>
                  <g clipPath={`url(#half-${g.icon}-${i})`}>
                    <IconShape icon={g.icon} color={g.color ? col(g.color) : undefined} />
                  </g>
                </>
              ) : (
                <IconShape icon={g.icon} color={g.color ? col(g.color) : undefined} />
              )}
            </g>
          );
        })}
      </svg>
    </>
  );
};

export const TallyScene: React.FC<KitProps<TallySpec>> = ({ layout, pillar, spec }) => {
  const frame = useCurrentFrame();
  const { fps } = useVideoConfig();
  const z = useZone();
  const top = z.y0 + (spec.title || pillar ? z.w * 0.24 : 0);
  const bottom = z.y1 - (spec.each ? 90 : 20);
  const n = spec.groups.length;
  const gap = 40;
  const gh = (bottom - top - gap * (n - 1)) / n;
  const eachP = prog(frame, fps, spec.groups[0].t + 0.6, spec.groups[0].t + 1.1);
  return (
    <Background>
      <Header pillar={pillar} title={spec.title} t={spec.title_t ?? 0.1} frame={frame} fps={fps} />
      {spec.groups.map((g, i) => (
        <GroupView key={i} g={g} x={z.x0} y={top + i * (gh + gap)} w={z.x1 - z.x0} h={gh} layout={layout} frame={frame} fps={fps}
          accent={i === 0 ? AMBER : MINT} />
      ))}
      {spec.each ? (
        <div style={{ position: "absolute", left: z.x0, width: z.x1 - z.x0, top: bottom + 20, color: WHITE, opacity: 0.85 * eachP, fontWeight: 700,
          fontSize: 38, textAlign: "center" }}>
          {spec.each}
        </div>
      ) : null}
    </Background>
  );
};
