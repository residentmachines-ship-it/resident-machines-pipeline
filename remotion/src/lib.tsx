import React from "react";
import { AbsoluteFill, Easing, Img, interpolate, staticFile, useVideoConfig } from "remotion";
import { loadFont } from "@remotion/fonts";

// Resident Machines brand colours (pipeline/common.py)
export const INK = "#0E1726";
export const SLATE = "#18253A";
export const AMBER = "#FFB547";
export const MINT = "#2FBF8F";
export const WHITE = "#F5F7FA";
export const PIPE = "#3A5478";
export const ICE = "#7FD3FF";
export const COLORS: Record<string, string> = { amber: AMBER, mint: MINT, white: WHITE, ice: ICE };
export const col = (c?: string, fallback = WHITE) => (c && COLORS[c]) || fallback;

export const FONT = "Inter";
for (const [w, f] of [
  ["500", "Inter-Medium.otf"],
  ["700", "Inter-Bold.otf"],
  ["800", "Inter-ExtraBold.otf"],
] as const) {
  loadFont({ family: FONT, url: staticFile(f), weight: w });
}

export const clamp = { extrapolateLeft: "clamp", extrapolateRight: "clamp" } as const;
export const easeOut = Easing.bezier(0.16, 1, 0.3, 1);
export const easeBack = Easing.bezier(0.34, 1.56, 0.64, 1);

/** 0 to 1 between two seconds. */
export const prog = (frame: number, fps: number, a: number, b: number, easing = easeOut) =>
  interpolate(frame, [a * fps, b * fps], [0, 1], { ...clamp, easing });

/** Where scene content may sit: platform safe zone, clear of the burned captions. */
export const useZone = () => {
  const { width: w, height: h } = useVideoConfig();
  if (h > w) return { w, h, x0: Math.round(w * 0.083), x1: Math.round(w * 0.824), y0: Math.round(h * 0.09), y1: 1180 };
  return { w, h, x0: Math.round(w * 0.073), x1: Math.round(w * 0.927), y0: Math.round(h * 0.11), y1: Math.round(h * 0.8) };
};

export const Background: React.FC<{ children: React.ReactNode }> = ({ children }) => {
  const { width, height } = useVideoConfig();
  return (
    <AbsoluteFill style={{ fontFamily: FONT, backgroundColor: INK }}>
      <Img src={staticFile("bg.png")} style={{ width, height }} />
      <AbsoluteFill>{children}</AbsoluteFill>
    </AbsoluteFill>
  );
};

/** Series pill and title that every kit scene shares (brand stays the same, the body varies). */
export const Header: React.FC<{ pillar?: string; title?: string; t: number; frame: number; fps: number; align?: "left" | "center" }> = ({
  pillar,
  title,
  t,
  frame,
  fps,
  align = "left",
}) => {
  const z = useZone();
  const p = prog(frame, fps, t, t + 0.5);
  if (!title && !pillar) return null;
  return (
    <div
      style={{
        position: "absolute",
        left: z.x0,
        width: z.x1 - z.x0,
        top: z.y0,
        textAlign: align,
        opacity: p,
        translate: `0px ${interpolate(p, [0, 1], [18, 0])}px`,
      }}
    >
      {pillar ? (
        <span style={{ display: "inline-block", background: MINT, color: INK, fontWeight: 800, fontSize: z.w * 0.024, padding: "6px 16px", borderRadius: 30 }}>
          {pillar}
        </span>
      ) : null}
      {title ? <div style={{ color: WHITE, fontWeight: 800, fontSize: z.w * 0.055, lineHeight: 1.12, marginTop: 18 }}>{title}</div> : null}
    </div>
  );
};

/** A label pill that pops in at a given time. */
export const Label: React.FC<{
  x: number;
  y: number;
  text: string;
  color?: string;
  t: number;
  frame: number;
  fps: number;
  size?: number;
  anchor?: "middle" | "start" | "end";
  filled?: boolean;
}> = ({ x, y, text, color = WHITE, t, frame, fps, size = 34, anchor = "middle", filled = false }) => {
  const p = prog(frame, fps, t, t + 0.45);
  const tx = anchor === "middle" ? "-50%" : anchor === "end" ? "-100%" : "0%";
  return (
    <div
      style={{
        position: "absolute",
        left: x,
        top: y,
        translate: `${tx} ${interpolate(p, [0, 1], [-50 + 14, -50])}%`,
        opacity: p,
        scale: interpolate(p, [0, 1], [0.92, 1]),
        padding: "10px 20px",
        borderRadius: 14,
        border: `3px solid ${color}`,
        background: filled ? color : "rgba(14,23,38,0.92)",
        color: filled ? INK : WHITE,
        fontSize: size,
        fontWeight: 700,
        whiteSpace: "nowrap",
        lineHeight: 1.15,
      }}
    >
      {text}
    </div>
  );
};

export type Pt = [number, number];

export const polyLen = (pts: Pt[]) => {
  let l = 0;
  for (let i = 1; i < pts.length; i++) l += Math.hypot(pts[i][0] - pts[i - 1][0], pts[i][1] - pts[i - 1][1]);
  return l;
};

/** Point at distance d along a polyline (wraps). */
export const pointAt = (pts: Pt[], d: number): Pt => {
  const total = polyLen(pts) || 1;
  let rem = ((d % total) + total) % total;
  for (let i = 1; i < pts.length; i++) {
    const seg = Math.hypot(pts[i][0] - pts[i - 1][0], pts[i][1] - pts[i - 1][1]);
    if (rem <= seg) {
      const k = seg === 0 ? 0 : rem / seg;
      return [pts[i - 1][0] + (pts[i][0] - pts[i - 1][0]) * k, pts[i - 1][1] + (pts[i][1] - pts[i - 1][1]) * k];
    }
    rem -= seg;
  }
  return pts[pts.length - 1];
};

export const pathD = (pts: Pt[]) => pts.map((p, i) => `${i ? "L" : "M"}${p[0].toFixed(1)} ${p[1].toFixed(1)}`).join(" ");

/** Small seeded number in [0, 1) so a re-render gives the same video. */
export const seeded = (seed: string, k: number) => {
  let h = 2166136261;
  const s = `${seed}:${k}`;
  for (let i = 0; i < s.length; i++) h = Math.imul(h ^ s.charCodeAt(i), 16777619);
  return ((h >>> 0) % 10000) / 10000;
};
