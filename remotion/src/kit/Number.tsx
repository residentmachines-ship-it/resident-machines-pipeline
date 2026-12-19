import React from "react";
import { interpolate, useCurrentFrame, useVideoConfig } from "remotion";
import { AMBER, Background, Header, MINT, PIPE, WHITE, clamp, easeBack, prog, useZone } from "../lib";
import type { KitProps } from "../SceneRouter";

// A number that moves instead of a still card: counts up (or down) to its value when the voice says it.
// Layout A: big centred number with a sweep line. Layout B: number inside a ring meter.
export type NumberSpec = {
  value: string; // shown as written once the count ends, e.g. "1.1 to 3.7" or "-61°F"
  count?: { from: number; to: number; decimals?: number; prefix?: string; suffix?: string };
  title?: string;
  note?: string;
  t: number;
  title_t?: number;
  note_t?: number;
  color?: string;
};

export const NumberScene: React.FC<KitProps<NumberSpec>> = ({ layout, pillar, spec }) => {
  const frame = useCurrentFrame();
  const { fps } = useVideoConfig();
  const z = useZone();
  const t = spec.t;
  const pop = prog(frame, fps, t, t + 0.55, easeBack);
  const run = prog(frame, fps, t, t + 1.1);
  const color = spec.color === "mint" ? MINT : spec.color === "white" ? WHITE : AMBER;
  let shown = spec.value;
  if (spec.count && run < 1) {
    const c = spec.count;
    const v = interpolate(run, [0, 1], [c.from, c.to], clamp);
    shown = `${c.prefix ?? ""}${v.toFixed(c.decimals ?? 0)}${c.suffix ?? ""}`;
  }
  const noteP = prog(frame, fps, spec.note_t ?? t + 1.2, (spec.note_t ?? t + 1.2) + 0.5);
  const midY = (z.y0 + z.y1) / 2;
  const fontBig = z.w * (shown.length > 6 ? 0.14 : 0.2);

  if (layout === "B") {
    const r = z.w * 0.27;
    const cx = z.w / 2;
    const cy = midY + z.h * 0.03;
    const circ = 2 * Math.PI * r;
    return (
      <Background>
        <Header pillar={pillar} title={spec.title} t={spec.title_t ?? 0.1} frame={frame} fps={fps} />
        <svg width={z.w} height={z.h} style={{ position: "absolute", inset: 0 }}>
          <circle cx={cx} cy={cy} r={r} fill="none" stroke={PIPE} strokeWidth={22} />
          <circle cx={cx} cy={cy} r={r} fill="none" stroke={color} strokeWidth={22} strokeLinecap="round"
            strokeDasharray={circ} strokeDashoffset={circ * (1 - 0.82 * run)} transform={`rotate(-90 ${cx} ${cy})`} />
        </svg>
        <div style={{ position: "absolute", left: 0, width: z.w, top: cy, translate: "0 -50%", textAlign: "center", color, fontWeight: 800,
          fontSize: fontBig * 0.62, opacity: pop, scale: interpolate(pop, [0, 1], [0.7, 1]) }}>
          {shown}
        </div>
        {spec.note ? (
          <div style={{ position: "absolute", left: z.x0, width: z.x1 - z.x0, top: cy + r + 50, textAlign: "center", color: WHITE,
            fontWeight: 700, fontSize: z.w * 0.042, opacity: noteP }}>
            {spec.note}
          </div>
        ) : null}
      </Background>
    );
  }
  const sweep = prog(frame, fps, t + 0.2, t + 1.0);
  return (
    <Background>
      <Header pillar={pillar} title={undefined} t={0.1} frame={frame} fps={fps} />
      <div style={{ position: "absolute", left: z.x0, width: z.x1 - z.x0, top: midY - fontBig * 0.9, textAlign: "center", color, fontWeight: 800,
        fontSize: fontBig, lineHeight: 1, opacity: pop, scale: interpolate(pop, [0, 1], [1.25, 1]) }}>
        {shown}
      </div>
      <div style={{ position: "absolute", left: z.w / 2 - (z.w * 0.3 * sweep), width: z.w * 0.6 * sweep, height: 8, borderRadius: 4,
        top: midY + fontBig * 0.25, background: color, opacity: 0.85 }} />
      {spec.title ? (
        <div style={{ position: "absolute", left: z.x0, width: z.x1 - z.x0, top: midY + fontBig * 0.25 + 40, textAlign: "center", color: WHITE,
          fontWeight: 800, fontSize: z.w * 0.058, lineHeight: 1.15, opacity: prog(frame, fps, spec.title_t ?? t + 0.4, (spec.title_t ?? t + 0.4) + 0.5) }}>
          {spec.title}
        </div>
      ) : null}
      {spec.note ? (
        <div style={{ position: "absolute", left: z.x0, width: z.x1 - z.x0, top: midY + fontBig * 0.25 + 40 + z.w * 0.16, textAlign: "center",
          color: WHITE, opacity: 0.85 * noteP, fontWeight: 500, fontSize: z.w * 0.038 }}>
          {spec.note}
        </div>
      ) : null}
    </Background>
  );
};
