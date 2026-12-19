import React from "react";
import { AbsoluteFill, Img, interpolate, staticFile, useCurrentFrame, useVideoConfig } from "remotion";
import { AMBER, Background, Label, Pt, WHITE, col, easeOut, prog, useZone } from "../lib";
import type { KitProps } from "../SceneRouter";

// The scene's AI picture, revealed with a wipe, a slow push toward the first highlight, and a ring
// plus a label on each named part when the voice says it. Points are fractions of the frame on the
// picture as it first appears. Layout A: circular reveal from the first point. Layout B: side wipe.
export type RevealSpec = {
  image: string; // file in the render's public folder (copied by remotion_scenes.py)
  highlights: { point: Pt; text: string; color?: string; t: number }[];
};

export const RevealScene: React.FC<KitProps<RevealSpec>> = ({ layout, spec }) => {
  const frame = useCurrentFrame();
  const { fps, durationInFrames } = useVideoConfig();
  const z = useZone();
  const first = spec.highlights[0]?.point ?? [0.5, 0.4];
  const fx = first[0] * z.w;
  const fy = first[1] * z.h;
  const open = prog(frame, fps, 0, 0.9, easeOut);
  const zoom = interpolate(frame, [0, durationInFrames], [1, 1.08]);
  const clip =
    layout === "A"
      ? `circle(${interpolate(open, [0, 1], [8, 150])}% at ${first[0] * 100}% ${first[1] * 100}%)`
      : `inset(0 ${interpolate(open, [0, 1], [100, 0])}% 0 0)`;
  return (
    <Background>
      <AbsoluteFill style={{ clipPath: clip, transformOrigin: `${fx}px ${fy}px`, scale: zoom }}>
        <Img src={staticFile(spec.image)} style={{ width: z.w, height: z.h, objectFit: "cover" }} />
        <svg width={z.w} height={z.h} style={{ position: "absolute", inset: 0 }}>
          {spec.highlights.map((h, i) => {
            const p = prog(frame, fps, h.t, h.t + 0.5);
            const ring = ((frame / fps - h.t) % 1.4) / 1.4;
            const c = col(h.color, AMBER);
            return (
              <g key={i} opacity={p}>
                <circle cx={h.point[0] * z.w} cy={h.point[1] * z.h} r={26} fill="none" stroke={c} strokeWidth={7} />
                <circle cx={h.point[0] * z.w} cy={h.point[1] * z.h} r={26 + 50 * ring} fill="none" stroke={c} strokeWidth={4} opacity={1 - ring} />
                <circle cx={h.point[0] * z.w} cy={h.point[1] * z.h} r={8} fill={WHITE} />
              </g>
            );
          })}
        </svg>
        {spec.highlights.map((h, i) => {
          const above = h.point[1] > 0.3;
          const x = Math.min(z.x1 - 40, Math.max(z.x0 + 40, h.point[0] * z.w));
          return (
            <Label key={i} x={x} y={h.point[1] * z.h + (above ? -90 : 90)} text={h.text} color={col(h.color, AMBER)} t={h.t + 0.1} frame={frame}
              fps={fps} size={z.w * 0.036} />
          );
        })}
      </AbsoluteFill>
    </Background>
  );
};
