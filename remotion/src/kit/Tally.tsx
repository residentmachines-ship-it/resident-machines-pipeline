import React from "react";
import { interpolate, useCurrentFrame, useVideoConfig } from "remotion";
import { Header, INK, col, easeBack, prog, useZone } from "../lib";
import type { KitProps } from "../SceneRouter";
import { BigWords, CartoonStyle, Icon, IconShape, Pill, Stage, camera } from "./toon/parts";

// Cartoon mix: a number shown as objects you can count (12 jugs of water, 3 flames), one popping in at a
// time with a counter beside them. An optional second group sits underneath for a comparison.
// Layout A: grid of objects. Layout B: objects drop into a row-by-row stack from above.
type Group = { value: number; icon: Icon; label: string; color?: string; display?: string; t: number };
export type TallySpec = { title?: string; title_t?: number; each?: string; style?: CartoonStyle; words?: { text: string; t: number }[]; beats?: number[]; groups: Group[] };

const HEAD = 110;

/** One icon size for every group (so the comparison is fair), as big as the space allows. */
export const fitCells = (counts: number[], w: number, h: number, gap: number) => {
  for (let cell = 170; cell >= 30; cell -= 2) {
    const rows = counts.map((n) => Math.ceil(n / Math.max(1, Math.floor(w / cell))));
    const need = rows.reduce((a, r) => a + HEAD + r * cell, 0) + gap * (counts.length - 1);
    if (need <= h) return { cell, rows };
  }
  return { cell: 30, rows: counts.map((n) => Math.ceil(n / Math.floor(w / 30))) };
};

const GroupView: React.FC<{ g: Group; x: number; y: number; w: number; cell: number; layout: "A" | "B"; frame: number; fps: number; accent: string }> = ({
  g,
  x,
  y,
  w,
  cell,
  layout,
  frame,
  fps,
  accent,
}) => {
  const n = Math.max(1, Math.ceil(g.value));
  const half = g.value < n; // 3.5 draws three objects and half of a fourth
  const spread = Math.min(2.2, 0.1 * n + 0.4);
  const cols = Math.max(1, Math.min(n, Math.floor(w / cell)));
  const ox = x + (w - cell * cols) / 2;
  const oy = y + HEAD;
  const s = frame / fps;
  const shown = Math.min(n, Math.max(0, Math.floor(((s - g.t) / spread) * n) + 1));
  const labelP = prog(frame, fps, g.t, g.t + 0.4);
  const rows = Math.ceil(n / cols);
  return (
    <>
      <div style={{ position: "absolute", left: x, top: y, width: w, display: "flex", alignItems: "baseline", gap: 22, opacity: labelP }}>
        <span style={{ color: accent, fontWeight: 800, fontSize: 104, lineHeight: 1, WebkitTextStroke: `8px ${INK}`, paintOrder: "stroke fill" }}>
          {s < g.t ? 0 : shown < n ? shown : g.display ?? String(g.value)}
        </span>
        <span style={{ color: INK, fontWeight: 800, fontSize: 46, lineHeight: 1.1 }}>{g.label}</span>
      </div>
      <svg width={x + w + 40} height={oy + rows * cell + 40} style={{ position: "absolute", left: 0, top: 0, overflow: "visible" }}>
        {Array.from({ length: n }).map((_, i) => {
          const t0 = g.t + (spread * i) / n;
          const p = prog(frame, fps, t0, t0 + 0.35, easeBack);
          if (p <= 0) return null;
          const r = Math.floor(i / cols);
          const c = i % cols;
          const cxp = ox + cell * (c + 0.5);
          const cyp = oy + cell * (r + 0.5);
          const k = (cell * 0.82) / 100;
          const drop = layout === "B" ? interpolate(p, [0, 1], [-Math.min(150, cell * (r + 0.6)), 0]) : 0;
          const sc = layout === "B" ? 1 : p;
          const cut = half && i === n - 1;
          return (
            <g key={i} transform={`translate(${cxp} ${cyp + drop}) scale(${k * sc})`} opacity={layout === "B" ? interpolate(p, [0.15, 0.5], [0, 1], { extrapolateLeft: "clamp", extrapolateRight: "clamp" }) : 1}>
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
  const words = spec.words ?? [];
  const s = frame / fps;
  const top = words.length ? z.y0 + 230 : z.y0 + (spec.title ? z.w * 0.2 : pillar ? z.w * 0.07 : 0);
  const cam = camera(s, [], spec.beats ?? []);
  const bottom = z.y1 - (spec.each ? 80 : 10);
  const gap = 40;
  const fit = fitCells(spec.groups.map((g) => Math.ceil(g.value)), z.x1 - z.x0, bottom - top, gap);
  const ys = fit.rows.reduce<number[]>((acc, r, i) => [...acc, i === 0 ? top : acc[i - 1] + HEAD + fit.rows[i - 1] * fit.cell + gap], []);
  const eachTop = ys[ys.length - 1] + HEAD + fit.rows[fit.rows.length - 1] * fit.cell + 24;
  const eachP = prog(frame, fps, spec.groups[0].t + 0.6, spec.groups[0].t + 1.1);
  return (
    <Stage palette={spec.style?.palette} slot={spec.style?.slot} transition={spec.style?.transition} s={s}>
      <div style={{ position: "absolute", inset: 0, scale: cam.k, transformOrigin: `${z.w / 2}px ${(top + z.y1) / 2}px` }}>
        {spec.groups.map((g, i) => (
          <GroupView key={i} g={g} x={z.x0} y={ys[i]} w={z.x1 - z.x0} cell={fit.cell} layout={layout} frame={frame} fps={fps}
            accent={i === 0 ? "#FFFFFF" : "#FFFFFF"} />
        ))}
        {spec.each ? (
          <div style={{ position: "absolute", left: z.x0, width: z.x1 - z.x0, top: eachTop, color: INK, opacity: eachP, fontWeight: 800,
            fontSize: 40, textAlign: "center" }}>
            {spec.each}
          </div>
        ) : null}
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
