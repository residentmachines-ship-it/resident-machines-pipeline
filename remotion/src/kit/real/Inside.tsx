import React from "react";
import { interpolate, useCurrentFrame, useVideoConfig } from "remotion";
import { useZone } from "../../lib";
import type { KitProps } from "../../SceneRouter";
import { AMBER, ICE, Photo, RealPill, RealStage, RealStyle, RealWords, WHITE, clamp, easeOut } from "./lib";

// Realistic inside views drawn in code, so they stay exact: a cut-open wire, a glass fuse, or a water
// pipe with a light sensor, in metal, glass and water finishes over a blurred real photo.
// Events (seconds): flow (current or water moves), heat (wire glows), melt (fuse strip breaks),
// cloudy (water turns murky), sense (a light beam crosses the water).
export const SUBJECTS = ["wire", "fuse", "pipe"] as const;
export type InsideSpec = {
  subject: (typeof SUBJECTS)[number];
  backdrop?: string;
  dur: number;
  events: { kind: "flow" | "heat" | "melt" | "cloudy" | "sense"; t: number }[];
  words?: { text: string; t: number }[];
  beats?: number[];
  style?: RealStyle;
};

const at = (ev: InsideSpec["events"], kind: string) => ev.find((e) => e.kind === kind)?.t;

const Defs: React.FC = () => (
  <defs>
    <linearGradient id="copper" x1="0" y1="0" x2="0" y2="1">
      <stop offset="0%" stopColor="#6e3412" />
      <stop offset="35%" stopColor="#e7a06a" />
      <stop offset="50%" stopColor="#ffd2a8" />
      <stop offset="70%" stopColor="#b8642f" />
      <stop offset="100%" stopColor="#5a2a0e" />
    </linearGradient>
    <linearGradient id="hot" x1="0" y1="0" x2="0" y2="1">
      <stop offset="0%" stopColor="#7a1d06" />
      <stop offset="45%" stopColor="#ff8a3d" />
      <stop offset="55%" stopColor="#ffe0a0" />
      <stop offset="100%" stopColor="#7a1d06" />
    </linearGradient>
    <linearGradient id="rubber" x1="0" y1="0" x2="0" y2="1">
      <stop offset="0%" stopColor="#1d2533" />
      <stop offset="30%" stopColor="#4a5568" />
      <stop offset="60%" stopColor="#2a3342" />
      <stop offset="100%" stopColor="#11161f" />
    </linearGradient>
    <linearGradient id="steel" x1="0" y1="0" x2="0" y2="1">
      <stop offset="0%" stopColor="#5b6573" />
      <stop offset="25%" stopColor="#dfe5ec" />
      <stop offset="50%" stopColor="#9aa5b3" />
      <stop offset="80%" stopColor="#e9eef4" />
      <stop offset="100%" stopColor="#4c5562" />
    </linearGradient>
    <linearGradient id="glass" x1="0" y1="0" x2="0" y2="1">
      <stop offset="0%" stopColor="#ffffff" stopOpacity={0.55} />
      <stop offset="20%" stopColor="#ffffff" stopOpacity={0.12} />
      <stop offset="80%" stopColor="#ffffff" stopOpacity={0.08} />
      <stop offset="100%" stopColor="#ffffff" stopOpacity={0.4} />
    </linearGradient>
    <filter id="soft" x="-20%" y="-20%" width="140%" height="140%">
      <feDropShadow dx="0" dy="18" stdDeviation="16" floodColor="#000" floodOpacity="0.45" />
    </filter>
    <filter id="blurGlow">
      <feGaussianBlur stdDeviation="10" />
    </filter>
  </defs>
);

const Wire: React.FC<{ s: number; ev: InsideSpec["events"]; cx: number; cy: number; L: number }> = ({ s, ev, cx, cy, L }) => {
  const tf = at(ev, "flow");
  const th = at(ev, "heat");
  const heat = th !== undefined ? interpolate(s, [th, th + 1.2], [0, 1], { ...clamp, easing: easeOut }) : 0;
  const x0 = cx - L / 2;
  const R = 70;
  const r = 34;
  return (
    <g filter="url(#soft)">
      <rect x={x0} y={cy - R} width={L * 0.38} height={R * 2} rx={R} fill="url(#rubber)" />
      <rect x={x0 + L * 0.62} y={cy - R} width={L * 0.38} height={R * 2} rx={R} fill="url(#rubber)" />
      <rect x={x0 + 20} y={cy - r} width={L - 40} height={r * 2} rx={r} fill="url(#copper)" />
      <rect x={x0 + 20} y={cy - r} width={L - 40} height={r * 2} rx={r} fill="url(#hot)" opacity={heat} />
      {heat > 0 ? <rect x={x0 + 20} y={cy - r * 2} width={L - 40} height={r * 4} rx={r * 2} fill={AMBER} opacity={0.35 * heat} filter="url(#blurGlow)" /> : null}
      {tf !== undefined && s >= tf
        ? Array.from({ length: 10 }).map((_, i) => {
            const x = x0 + 30 + (((s - tf) * (260 + 240 * heat) + (i * (L - 60)) / 10) % (L - 60));
            return (
              <g key={i}>
                <circle cx={x} cy={cy} r={22} fill="#fff3c4" opacity={0.35} filter="url(#blurGlow)" />
                <circle cx={x} cy={cy} r={8} fill={WHITE} />
              </g>
            );
          })
        : null}
    </g>
  );
};

const Fuse: React.FC<{ s: number; ev: InsideSpec["events"]; cx: number; cy: number; L: number }> = ({ s, ev, cx, cy, L }) => {
  const tf = at(ev, "flow");
  const tm = at(ev, "melt");
  const melt = tm !== undefined ? interpolate(s, [tm, tm + 0.6], [0, 1], { ...clamp, easing: easeOut }) : 0;
  const glow = tm !== undefined ? interpolate(s, [tm - 0.4, tm, tm + 0.8], [0, 1, 0.2], clamp) : 0;
  const x0 = cx - L / 2;
  const R = 110;
  const gap = 60 * melt;
  return (
    <g filter="url(#soft)">
      <rect x={x0} y={cy - R - 10} width={110} height={2 * R + 20} rx={18} fill="url(#steel)" />
      <rect x={x0 + L - 110} y={cy - R - 10} width={110} height={2 * R + 20} rx={18} fill="url(#steel)" />
      <rect x={x0 + 90} y={cy - R} width={L - 180} height={2 * R} rx={30} fill="#cfe7ff" opacity={0.16} />
      <path d={`M ${x0 + 100} ${cy} L ${cx - 12 - gap / 2} ${cy}`} stroke="url(#steel)" strokeWidth={10} strokeLinecap="round" />
      <path d={`M ${cx + 12 + gap / 2} ${cy} L ${x0 + L - 100} ${cy}`} stroke="url(#steel)" strokeWidth={10} strokeLinecap="round" />
      <rect x={cx - 26 - gap / 2} y={cy - 5} width={gap > 2 ? 14 : 52} height={10} rx={4} fill={glow > 0.3 ? "#ffd27a" : "#c9d1dc"} />
      {glow > 0 ? <circle cx={cx} cy={cy} r={60 + 40 * glow} fill={AMBER} opacity={0.6 * glow} filter="url(#blurGlow)" /> : null}
      {tf !== undefined && s >= tf && melt < 0.5
        ? Array.from({ length: 6 }).map((_, i) => {
            const x = x0 + 110 + (((s - tf) * 300 + (i * (L - 220)) / 6) % (L - 220));
            return <circle key={i} cx={x} cy={cy} r={9} fill={WHITE} opacity={0.9} />;
          })
        : null}
      <rect x={x0 + 90} y={cy - R} width={L - 180} height={2 * R} rx={30} fill="url(#glass)" stroke="rgba(255,255,255,0.6)" strokeWidth={4} />
    </g>
  );
};

const Pipe: React.FC<{ s: number; ev: InsideSpec["events"]; cx: number; cy: number; L: number }> = ({ s, ev, cx, cy, L }) => {
  const tf = at(ev, "flow") ?? 0;
  const tc = at(ev, "cloudy");
  const ts = at(ev, "sense");
  const cloudy = tc !== undefined ? interpolate(s, [tc, tc + 1.0], [0, 1], clamp) : 0;
  const beam = ts !== undefined ? interpolate(s, [ts, ts + 0.4], [0, 1], clamp) : 0;
  const x0 = cx - L / 2;
  const R = 120;
  const wave = (k: number) =>
    Array.from({ length: 24 })
      .map((_, i) => {
        const x = x0 + 30 + (i * (L - 60)) / 23;
        const y = cy - R * 0.55 + Math.sin(i * 0.8 + (s - tf) * 4 + k) * 10;
        return `${i ? "L" : "M"}${x.toFixed(1)} ${y.toFixed(1)}`;
      })
      .join(" ");
  return (
    <g filter="url(#soft)">
      <rect x={x0} y={cy - R - 22} width={L} height={2 * R + 44} rx={R + 22} fill="url(#steel)" />
      <rect x={x0 + 22} y={cy - R} width={L - 44} height={2 * R} rx={R} fill="#1d6fa8" />
      <rect x={x0 + 22} y={cy - R} width={L - 44} height={2 * R} rx={R} fill="#8a7a5a" opacity={0.75 * cloudy} />
      <path d={wave(0)} fill="none" stroke={ICE} strokeWidth={5} opacity={0.6} />
      <path d={wave(2)} fill="none" stroke={WHITE} strokeWidth={3} opacity={0.35} transform={`translate(0 ${R * 0.6})`} />
      {cloudy > 0
        ? Array.from({ length: 18 }).map((_, i) => (
            <circle key={i} cx={x0 + 60 + ((i * 97 + (s - tf) * 120) % (L - 120))} cy={cy - R * 0.6 + ((i * 53) % (R * 1.2))} r={6 + (i % 3) * 3}
              fill="#5a4a30" opacity={0.6 * cloudy} />
          ))
        : null}
      <rect x={cx - 34} y={cy - R - 60} width={68} height={50} rx={10} fill="url(#steel)" />
      <rect x={cx - 34} y={cy + R + 10} width={68} height={50} rx={10} fill="url(#steel)" />
      {beam > 0 ? (
        <g opacity={beam}>
          <rect x={cx - 14} y={cy - R} width={28} height={2 * R} fill="#ff5a5a" opacity={0.45 * (1 - 0.6 * cloudy)} filter="url(#blurGlow)" />
          <rect x={cx - 5} y={cy - R} width={10} height={2 * R} fill="#ffb0a0" opacity={0.8 * (1 - 0.6 * cloudy)} />
        </g>
      ) : null}
      <rect x={x0 + 22} y={cy - R} width={L - 44} height={2 * R} rx={R} fill="url(#glass)" />
    </g>
  );
};

export const InsideScene: React.FC<KitProps<InsideSpec>> = ({ pillar, seed, spec }) => {
  const frame = useCurrentFrame();
  const { fps, width: w, height: h } = useVideoConfig();
  const z = useZone();
  const s = frame / fps;
  const st = spec.style;
  const cx = (z.x0 + z.x1) / 2 + 20;
  const cy = (z.y0 + 260 + z.y1) / 2;
  const L = (z.x1 - z.x0) * 1.05;
  const push = interpolate(s, [0, spec.dur], [1, 1.08]);
  let k = push;
  for (const b of spec.beats ?? []) if (s >= b && s < b + 0.4) k *= interpolate(s, [b, b + 0.14, b + 0.4], [1, 1.035, 1]);
  return (
    <RealStage transition={st?.transition} s={s}>
      {spec.backdrop ? (
        <Photo src={spec.backdrop} s={s} dur={spec.dur} move="pull_out" grade={st?.grade} seed={seed} blur={18} dim={0.35} />
      ) : (
        <div style={{ position: "absolute", inset: 0, background: "radial-gradient(circle at 50% 45%, #2b3a52, #0b0f16 75%)" }} />
      )}
      <svg width={w} height={h} style={{ position: "absolute", inset: 0, scale: k, transformOrigin: `${cx}px ${cy}px` }}>
        <Defs />
        {spec.subject === "wire" ? <Wire s={s} ev={spec.events} cx={cx} cy={cy} L={L} /> : null}
        {spec.subject === "fuse" ? <Fuse s={s} ev={spec.events} cx={cx} cy={cy} L={L} /> : null}
        {spec.subject === "pipe" ? <Pipe s={s} ev={spec.events} cx={cx} cy={cy} L={L} /> : null}
      </svg>
      <RealPill pillar={pillar} x={z.x0} y={z.y0 - 60} w={z.w} />
      <RealWords words={spec.words ?? []} s={s} frame={frame} fps={fps} x={z.x0} y={z.y0 + 30} w={z.x1 - z.x0} />
    </RealStage>
  );
};
