import React from "react";
import { AbsoluteFill, Img, interpolate, staticFile, useVideoConfig } from "remotion";
import { AMBER, FONT, ICE, INK, MINT, WHITE, clamp, easeBack, easeOut, prog, seeded } from "../../lib";

// Realistic look (config.yaml realistic_scenes: true): photo-real FLUX stills with real camera moves and
// light, exact cutaways drawn in code with metal, glass and water finishes. No faces, no outlines.

export const CORAL = "#FF6F5E";
export const GRADES = ["daylight", "warm", "cool", "golden", "crisp"] as const;
export type Grade = (typeof GRADES)[number];
export const FOCUS = ["ring", "spotlight", "bracket"] as const;
export type Focus = (typeof FOCUS)[number];
export const CAMERAS = ["push_in", "pan", "tilt", "pull_out", "turn"] as const;
export type Camera = (typeof CAMERAS)[number];
export const TRANSITIONS = ["pop", "slide", "wipe"] as const;
export type Transition = (typeof TRANSITIONS)[number];
export type RealStyle = { mode: "real"; grade: Grade; focus: Focus; camera: Camera; transition: Transition };
export type Timed<T> = T & { t: number };

const GRADE_FILTER: Record<Grade, string> = {
  daylight: "contrast(1.05) saturate(1.06)",
  warm: "sepia(0.14) saturate(1.12) contrast(1.04) hue-rotate(-4deg)",
  cool: "saturate(0.96) contrast(1.06) hue-rotate(6deg) brightness(1.02)",
  golden: "sepia(0.24) saturate(1.2) contrast(1.06) brightness(1.02)",
  crisp: "contrast(1.16) saturate(1.12)",
};
export const gradeFilter = (g?: Grade) => GRADE_FILTER[g ?? "daylight"] ?? GRADE_FILTER.daylight;

export function current<T extends { t: number }>(list: T[], s: number): { item: T; index: number } {
  let k = 0;
  list.forEach((m, i) => {
    if (s >= m.t) k = i;
  });
  return { item: list[k], index: k };
}

/** Slow real camera move over a still: push in, pan, tilt or pull out, plus punch-ins on beats and a
 *  gentle move toward a focus point when one is lit. */
export const cameraAt = (s: number, dur: number, move: Camera, seed: string, beats: number[], focus?: { x: number; y: number; t: number }) => {
  const u = Math.min(1, s / Math.max(1, dur));
  const dir = seeded(seed, 31) > 0.5 ? 1 : -1;
  let k = 1.08;
  let dx = 0;
  let dy = 0;
  if (move === "push_in") k = interpolate(u, [0, 1], [1.04, 1.2]);
  if (move === "pull_out") k = interpolate(u, [0, 1], [1.22, 1.05]);
  if (move === "pan") {
    k = 1.16;
    dx = interpolate(u, [0, 1], [-0.05, 0.05]) * dir;
  }
  if (move === "tilt") {
    k = 1.16;
    dy = interpolate(u, [0, 1], [0.05, -0.05]) * dir;
  }
  let fx = 0.5;
  let fy = 0.5;
  if (focus && s >= focus.t - 0.2) {
    const a = interpolate(s, [focus.t - 0.2, focus.t + 0.6], [0, 1], { ...clamp, easing: easeOut });
    k *= 1 + 0.12 * a;
    fx = interpolate(a, [0, 1], [0.5, focus.x]);
    fy = interpolate(a, [0, 1], [0.5, focus.y]);
  }
  let ry = 0;
  if (move === "turn") {
    // a slow real turn of the object, as on a turntable in a studio
    k = interpolate(u, [0, 1], [1.08, 1.14]);
    ry = interpolate(u, [0, 1], [-9, 9]) * dir;
  }
  for (const b of beats) {
    if (s >= b && s < b + 0.4) k *= interpolate(s, [b, b + 0.14, b + 0.4], [1, 1.035, 1]);
  }
  return { k, dx, dy, fx, fy, ry };
};

/** A photo plate filling the frame with the camera move, the grade, a vignette and a soft light sweep. */
export const Photo: React.FC<{
  src: string;
  s: number;
  dur: number;
  move: Camera;
  grade?: Grade;
  seed: string;
  beats?: number[];
  focus?: { x: number; y: number; t: number };
  blur?: number;
  dim?: number;
  w?: number;
  h?: number;
  x?: number;
}> = ({ src, s, dur, move, grade, seed, beats = [], focus, blur = 0, dim = 0, w, h, x = 0 }) => {
  const cfg = useVideoConfig();
  const W = w ?? cfg.width;
  const H = h ?? cfg.height;
  const c = cameraAt(s, dur, move, seed, beats, focus);
  const sweep = move === "turn" ? interpolate(s, [0, Math.max(1, dur)], [-0.2, 1.2]) : ((s * 0.22 + seeded(seed, 5)) % 1.6) - 0.3;
  return (
    <div style={{ position: "absolute", left: x, top: 0, width: W, height: H, overflow: "hidden" }}>
      <Img src={staticFile(src)} style={{ position: "absolute", width: W, height: H, objectFit: "cover",
        transformOrigin: `${c.fx * 100}% ${c.fy * 100}%`, scale: c.k, translate: `${c.dx * W}px ${c.dy * H}px`,
        transform: c.ry ? `perspective(1800px) rotateY(${c.ry}deg)` : undefined,
        filter: `${gradeFilter(grade)}${blur ? ` blur(${blur}px)` : ""}` }} />
      <div style={{ position: "absolute", inset: 0, mixBlendMode: "screen", background: `linear-gradient(115deg, transparent ${sweep * 100 - 12}%, rgba(255,255,255,${move === "turn" ? 0.28 : 0.13}) ${sweep * 100}%, transparent ${sweep * 100 + 12}%)` }} />
      <div style={{ position: "absolute", inset: 0, background: "radial-gradient(ellipse at 50% 45%, transparent 55%, rgba(0,0,0,0.42) 100%)" }} />
      {dim ? <div style={{ position: "absolute", inset: 0, background: `rgba(8,12,20,${dim})` }} /> : null}
    </div>
  );
};

/** Frame-level wrapper: entrance transition and fine film grain over everything. */
export const RealStage: React.FC<{ transition?: Transition; s: number; children: React.ReactNode }> = ({ transition = "pop", s, children }) => {
  const { width: w, height: h } = useVideoConfig();
  const e = interpolate(s, [0, 0.4], [0, 1], { ...clamp, easing: easeOut });
  const enter: React.CSSProperties =
    transition === "slide"
      ? { translate: `${(1 - e) * w * 0.35}px 0px`, opacity: Math.min(1, e * 2) }
      : transition === "wipe"
        ? { clipPath: `inset(0 ${(1 - e) * 100}% 0 0)` }
        : { scale: interpolate(e, [0, 1], [1.06, 1]), opacity: Math.min(1, e * 1.8) };
  const seed = Math.floor(s * 24) % 7;
  return (
    <AbsoluteFill style={{ fontFamily: FONT, backgroundColor: "#0b0f16" }}>
      <AbsoluteFill style={enter}>{children}</AbsoluteFill>
      <svg width={w} height={h} style={{ position: "absolute", inset: 0, opacity: 0.07, mixBlendMode: "overlay" }}>
        <filter id={`grain${seed}`}>
          <feTurbulence type="fractalNoise" baseFrequency="0.9" numOctaves={2} seed={seed} />
        </filter>
        <rect width={w} height={h} filter={`url(#grain${seed})`} />
      </svg>
    </AbsoluteFill>
  );
};

/** Big spoken words in white with a soft shadow (realistic look: no outlines). */
export const RealWords: React.FC<{ words: { text: string; t: number }[]; s: number; frame: number; fps: number; x: number; y: number; w: number }> = ({
  words,
  s,
  frame,
  fps,
  x,
  y,
  w,
}) => {
  if (!words.length || s < words[0].t) return null;
  const { item, index } = current(words, s);
  const p = prog(frame, fps, item.t, item.t + 0.3, easeOut);
  const size = item.text.length <= 8 ? 138 : item.text.length <= 13 ? 110 : 90;
  return (
    <div key={index} style={{ position: "absolute", left: x, top: y, width: w, textAlign: "center", color: WHITE, fontWeight: 800, fontSize: size,
      lineHeight: 1, letterSpacing: -1.5, opacity: p, translate: `0px ${interpolate(p, [0, 1], [22, 0])}px`,
      textShadow: "0 6px 24px rgba(0,0,0,0.55), 0 2px 4px rgba(0,0,0,0.6)" }}>
      {item.text}
    </div>
  );
};

/** The series tag on a photo: a small frosted pill. */
export const RealPill: React.FC<{ pillar?: string; x: number; y: number; w: number }> = ({ pillar, x, y, w }) =>
  pillar ? (
    <div style={{ position: "absolute", left: x, top: y, background: "rgba(14,23,38,0.55)", color: WHITE, fontWeight: 800, fontSize: w * 0.024,
      padding: "6px 16px", borderRadius: 30, border: "2px solid rgba(255,255,255,0.35)", backdropFilter: "blur(6px)" }}>
      {pillar}
    </div>
  ) : null;

/** Lights one area of a photo when it is named: a soft ring, a spotlight (rest dims), or corner brackets. */
export const FocusMark: React.FC<{ x: number; y: number; r: number; t: number; s: number; style?: Focus; w: number; h: number }> = ({
  x,
  y,
  r,
  t,
  s,
  style = "ring",
  w,
  h,
}) => {
  const u = s - t;
  if (u < 0) return null;
  const a = interpolate(u, [0, 0.4], [0, 1], { ...clamp, easing: easeBack });
  const fade = interpolate(u, [2.4, 3.0], [1, 0], clamp);
  if (fade <= 0) return null;
  const pulse = 1 + 0.04 * Math.sin(u * 6);
  if (style === "spotlight") {
    return (
      <svg width={w} height={h} style={{ position: "absolute", inset: 0, opacity: fade }}>
        <defs>
          <radialGradient id={`spot${t}`} cx={x} cy={y} r={r * 1.6 * a} gradientUnits="userSpaceOnUse">
            <stop offset="0%" stopColor="#000" stopOpacity={0} />
            <stop offset="60%" stopColor="#000" stopOpacity={0} />
            <stop offset="100%" stopColor="#05080f" stopOpacity={0.62} />
          </radialGradient>
        </defs>
        <rect width={w} height={h} fill={`url(#spot${t})`} />
      </svg>
    );
  }
  if (style === "bracket") {
    const d = r * interpolate(a, [0, 1], [1.5, 1]);
    const l = r * 0.45;
    const corner = (sx: number, sy: number) => `M ${x + sx * d} ${y + sy * (d - l)} L ${x + sx * d} ${y + sy * d} L ${x + sx * (d - l)} ${y + sy * d}`;
    return (
      <svg width={w} height={h} style={{ position: "absolute", inset: 0, opacity: fade * Math.min(1, a) }}>
        {[[-1, -1], [1, -1], [1, 1], [-1, 1]].map(([sx, sy], i) => (
          <path key={i} d={corner(sx, sy)} fill="none" stroke={WHITE} strokeWidth={10} strokeLinecap="round"
            style={{ filter: "drop-shadow(0 0 10px rgba(255,181,71,0.9))" }} />
        ))}
      </svg>
    );
  }
  return (
    <svg width={w} height={h} style={{ position: "absolute", inset: 0, opacity: fade }}>
      <circle cx={x} cy={y} r={r * a * pulse} fill="none" stroke={AMBER} strokeWidth={9} style={{ filter: "drop-shadow(0 0 14px rgba(255,181,71,0.95))" }} />
      <circle cx={x} cy={y} r={r * a * pulse + 16} fill="none" stroke={WHITE} strokeWidth={3} opacity={0.6} />
    </svg>
  );
};

export const GLOWS = ["heat", "current", "water", "light"] as const;
export type GlowKind = (typeof GLOWS)[number];

/** Invisible things drawn on top of the real picture, only where that is the point: a heat haze, current
 *  flowing along a path, water moving along a path, or light. */
export const Glow: React.FC<{ kind: GlowKind; path: [number, number][]; t: number; s: number; w: number; h: number }> = ({ kind, path, t, s, w, h }) => {
  const u = s - t;
  if (u < 0) return null;
  const a = interpolate(u, [0, 0.5], [0, 1], clamp);
  const pts = path.map(([px, py]) => [px * w, py * h] as [number, number]);
  const col = kind === "heat" ? AMBER : kind === "water" ? ICE : kind === "light" ? "#FFF6D6" : "#FFE6A0";
  if (pts.length === 1 || kind === "heat" || kind === "light") {
    const [cx, cy] = pts[0];
    const r = kind === "heat" ? 150 : 120;
    return (
      <svg width={w} height={h} style={{ position: "absolute", inset: 0, opacity: a, mixBlendMode: "screen" }}>
        <defs>
          <radialGradient id={`g${kind}${t}`}>
            <stop offset="0%" stopColor={col} stopOpacity={1} />
            <stop offset="100%" stopColor={col} stopOpacity={0} />
          </radialGradient>
        </defs>
        <circle cx={cx} cy={cy} r={r * (1 + 0.08 * Math.sin(u * 5))} fill={`url(#g${kind}${t})`} />
        {kind === "heat"
          ? [0, 1, 2].map((i) => {
              const ph = (u * 0.6 + i / 3) % 1;
              return <path key={i} d={`M ${cx - 40 + i * 40} ${cy - ph * 160} q 16 -20 0 -40 q -16 -20 0 -40`} fill="none" stroke={col}
                strokeWidth={6} strokeLinecap="round" opacity={0.55 * (1 - ph)} />;
            })
          : null}
      </svg>
    );
  }
  const segs = pts.slice(1).map((p, i) => Math.hypot(p[0] - pts[i][0], p[1] - pts[i][1]));
  const total = segs.reduce((x, y) => x + y, 0) || 1;
  const at = (d: number): [number, number] => {
    let rem = ((d % total) + total) % total;
    for (let i = 0; i < segs.length; i++) {
      if (rem <= segs[i]) {
        const k = segs[i] ? rem / segs[i] : 0;
        return [pts[i][0] + (pts[i + 1][0] - pts[i][0]) * k, pts[i][1] + (pts[i + 1][1] - pts[i][1]) * k];
      }
      rem -= segs[i];
    }
    return pts[pts.length - 1];
  };
  const n = 9;
  return (
    <svg width={w} height={h} style={{ position: "absolute", inset: 0, opacity: a, mixBlendMode: "screen" }}>
      <polyline points={pts.map((p) => p.join(",")).join(" ")} fill="none" stroke={col} strokeWidth={16} opacity={0.5} strokeLinecap="round"
        strokeLinejoin="round" style={{ filter: "blur(6px)" }} />
      {Array.from({ length: n }).map((_, i) => {
        const [x, y] = at(u * 380 + (i * total) / n);
        return (
          <g key={i}>
            <circle cx={x} cy={y} r={32} fill={col} opacity={0.6} style={{ filter: "blur(6px)" }} />
            <circle cx={x} cy={y} r={11} fill={WHITE} />
          </g>
        );
      })}
    </svg>
  );
};

/** A frosted glass card over a photo. */
export const Glass: React.FC<{ children: React.ReactNode; style?: React.CSSProperties; edge?: string }> = ({ children, style, edge = "rgba(255,255,255,0.5)" }) => (
  <div style={{ background: "rgba(16,22,34,0.55)", backdropFilter: "blur(14px)", border: `3px solid ${edge}`, borderRadius: 28,
    boxShadow: "0 18px 40px rgba(0,0,0,0.35)", color: WHITE, ...style }}>
    {children}
  </div>
);

export { AMBER, ICE, INK, MINT, WHITE, clamp, easeBack, easeOut, prog, seeded };


/** A small frosted label chip with a glowing dot, pinned to a part as it is named. With pin, a short
 *  line runs from the chip to the part's spot (checked on label_check.jpg first); without, the chip sits
 *  beside the spot. */
export const Chip: React.FC<{ text: string; x: number; y: number; t: number; s: number; pin?: boolean; side?: "left" | "right"; w: number; h: number }> = ({
  text,
  x,
  y,
  t,
  s,
  pin = false,
  side,
  w,
  h,
}) => {
  const u = s - t;
  if (u < 0) return null;
  const a = interpolate(u, [0, 0.35], [0, 1], { ...clamp, easing: easeBack });
  const right = side ? side === "right" : x < w * 0.5;
  const cx = right ? Math.min(x + 150, w * 0.78) : Math.max(x - 150, w * 0.12);
  const up = Math.max(h * 0.2, y - 130);
  // never under the word-box subtitles (0.6 to 0.73 of the height, pipeline CAPTION_BAND)
  const cy = up > h * 0.57 && up < h * 0.76 ? h * 0.55 : up;
  return (
    <>
      {pin ? (
        <svg width={w} height={h} style={{ position: "absolute", inset: 0, opacity: a }}>
          <line x1={x} y1={y} x2={cx} y2={cy} stroke={WHITE} strokeWidth={4} opacity={0.9} />
          <circle cx={x} cy={y} r={12} fill={WHITE} style={{ filter: "drop-shadow(0 0 10px rgba(127,211,255,0.95))" }} />
        </svg>
      ) : null}
      <div style={{ position: "absolute", left: cx, top: cy, translate: `${right ? "0%" : "-100%"} -50%`, opacity: a,
        scale: interpolate(a, [0, 1], [0.85, 1]) }}>
        <Glass style={{ display: "flex", alignItems: "center", gap: 14, padding: "12px 24px", borderRadius: 40, fontWeight: 800, fontSize: 46 }}>
          <span style={{ width: 22, height: 22, borderRadius: "50%", background: ICE, boxShadow: "0 0 14px rgba(127,211,255,0.9)" }} />
          {text}
        </Glass>
      </div>
    </>
  );
};
