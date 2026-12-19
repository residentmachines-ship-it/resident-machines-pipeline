import React from "react";
import { interpolate, useCurrentFrame, useVideoConfig } from "remotion";
import { AMBER, Background, Header, ICE, Label, PIPE, WHITE, clamp, col, prog, useZone } from "../lib";
import type { KitProps } from "../SceneRouter";

// 1 to 3 thermometers that fill to their temperature when the voice says it.
// Layout A: side by side, upright. Layout B: one horizontal scale with markers.
export type ThermoSpec = {
  title?: string;
  title_t?: number;
  unit?: string; // default °F
  min: number;
  max: number;
  items: { label: string; temp: number; display?: string; color?: string; t: number }[];
};

export const ThermoScene: React.FC<KitProps<ThermoSpec>> = ({ layout, pillar, spec }) => {
  const frame = useCurrentFrame();
  const { fps } = useVideoConfig();
  const z = useZone();
  const unit = spec.unit ?? "°F";
  const frac = (t: number) => interpolate(t, [spec.min, spec.max], [0, 1], clamp);
  const txt = (it: ThermoSpec["items"][number]) => it.display ?? `${it.temp}${unit}`;
  const top = z.y0 + z.w * 0.26;
  const bottom = z.y1 - 120;

  if (layout === "B") {
    const y = (top + bottom) / 2;
    const x0 = z.x0 + 20;
    const x1 = z.x1 - 20;
    return (
      <Background>
        <Header pillar={pillar} title={spec.title} t={spec.title_t ?? 0.1} frame={frame} fps={fps} />
        <svg width={z.w} height={z.h} style={{ position: "absolute", inset: 0 }}>
          <defs>
            <linearGradient id="scale" x1="0" x2="1" y1="0" y2="0">
              <stop offset="0" stopColor={ICE} />
              <stop offset="1" stopColor={AMBER} />
            </linearGradient>
          </defs>
          <rect x={x0} y={y - 18} width={(x1 - x0) * prog(frame, fps, 0.1, 0.9)} height={36} rx={18} fill="url(#scale)" opacity={0.85} />
          {spec.items.map((it, i) => {
            const p = prog(frame, fps, it.t, it.t + 0.6);
            const x = x0 + (x1 - x0) * frac(it.temp);
            const c = col(it.color, it.temp < 32 ? ICE : AMBER);
            const up = i % 2 === 0;
            return (
              <g key={i} opacity={p}>
                <line x1={x} x2={x} y1={y + (up ? -30 : 30)} y2={y + (up ? -110 : 110)} stroke={c} strokeWidth={6} />
                <circle cx={x} cy={y} r={30 * p} fill="none" stroke={c} strokeWidth={8} />
              </g>
            );
          })}
        </svg>
        {spec.items.map((it, i) => {
          const x = x0 + (x1 - x0) * frac(it.temp);
          const c = col(it.color, it.temp < 32 ? ICE : AMBER);
          const up = i % 2 === 0;
          return (
            <React.Fragment key={i}>
              <Label x={x} y={y + (up ? -170 : 170)} text={txt(it)} color={c} t={it.t} frame={frame} fps={fps} size={z.w * 0.05} filled />
              <Label x={x} y={y + (up ? -250 : 250)} text={it.label} color={c} t={it.t + 0.15} frame={frame} fps={fps} size={z.w * 0.032} />
            </React.Fragment>
          );
        })}
      </Background>
    );
  }
  const n = spec.items.length;
  const slot = (z.x1 - z.x0) / n;
  return (
    <Background>
      <Header pillar={pillar} title={spec.title} t={spec.title_t ?? 0.1} frame={frame} fps={fps} />
      <svg width={z.w} height={z.h} style={{ position: "absolute", inset: 0 }}>
        {spec.items.map((it, i) => {
          const cx = z.x0 + slot * (i + 0.5);
          const fill = prog(frame, fps, it.t, it.t + 0.9);
          const tubeTop = top + 70;
          const tubeBot = bottom - 70;
          const level = interpolate(fill, [0, 1], [tubeBot, tubeBot - (tubeBot - tubeTop) * frac(it.temp)]);
          const c = col(it.color, it.temp < 32 ? ICE : AMBER);
          return (
            <g key={i}>
              <rect x={cx - 28} y={tubeTop} width={56} height={tubeBot - tubeTop + 20} rx={28} fill="none" stroke={PIPE} strokeWidth={6} />
              <rect x={cx - 14} y={level} width={28} height={tubeBot - level + 20} rx={14} fill={c} />
              <circle cx={cx} cy={tubeBot + 40} r={50} fill="none" stroke={PIPE} strokeWidth={6} />
              <circle cx={cx} cy={tubeBot + 40} r={38 * Math.max(0.3, fill)} fill={c} />
            </g>
          );
        })}
      </svg>
      {spec.items.map((it, i) => {
        const cx = z.x0 + slot * (i + 0.5);
        const c = col(it.color, it.temp < 32 ? ICE : AMBER);
        return (
          <React.Fragment key={i}>
            <Label x={cx} y={top} text={it.label} color={WHITE} t={Math.max(0, it.t - 0.3)} frame={frame} fps={fps} size={z.w * 0.032} />
            <Label x={cx + 50} y={bottom - 70 - (bottom - top - 140) * frac(it.temp)} text={txt(it)} color={c} t={it.t + 0.5} frame={frame} fps={fps}
              size={z.w * 0.045} anchor="start" filled />
          </React.Fragment>
        );
      })}
    </Background>
  );
};
