import React from "react";
import { AbsoluteFill, Easing, Img, interpolate, staticFile } from "remotion";
import { loadFont } from "@remotion/fonts";

// Resident Machines brand colours (pipeline/common.py)
export const INK = "#0E1726";
export const SLATE = "#18253A";
export const AMBER = "#FFB547";
export const MINT = "#2FBF8F";
export const WHITE = "#F5F7FA";
export const GRID = "#1E2E46";
export const PIPE = "#3A5478";
export const ICE = "#7FD3FF";

export const FONT = "Inter";
for (const [w, f] of [
  ["500", "Inter-Medium.otf"],
  ["700", "Inter-Bold.otf"],
  ["800", "Inter-ExtraBold.otf"],
] as const) {
  loadFont({ family: FONT, url: staticFile(f), weight: w });
}

// Captions from the live video are laid over this band (y 1205 to 1330),
// so nothing may be drawn there.
export const CAPTION_TOP = 1200;

export const clamp = { extrapolateLeft: "clamp", extrapolateRight: "clamp" } as const;
export const ease = Easing.bezier(0.16, 1, 0.3, 1);

/** 0 to 1 between two seconds. */
export const prog = (frame: number, fps: number, a: number, b: number) =>
  interpolate(frame, [a * fps, b * fps], [0, 1], { ...clamp, easing: ease });

export const Background: React.FC<{ children: React.ReactNode }> = ({ children }) => (
  <AbsoluteFill style={{ fontFamily: FONT }}>
    <Img src={staticFile("bg.png")} style={{ width: 1080, height: 1920 }} />
    <AbsoluteFill>{children}</AbsoluteFill>
  </AbsoluteFill>
);

export type Pt = [number, number];

export const polyLen = (pts: Pt[]) => {
  let l = 0;
  for (let i = 1; i < pts.length; i++) l += Math.hypot(pts[i][0] - pts[i - 1][0], pts[i][1] - pts[i - 1][1]);
  return l;
};

/** Point at distance d along a polyline (wraps for a closed loop). */
export const pointAt = (pts: Pt[], d: number): Pt => {
  const total = polyLen(pts);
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

export const pathD = (pts: Pt[]) => pts.map((p, i) => `${i ? "L" : "M"}${p[0]} ${p[1]}`).join(" ");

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
