import React from "react";
import { interpolate, useCurrentFrame, useVideoConfig } from "remotion";
import { AMBER, Background, clamp, ICE, INK, Label, MINT, PIPE, WHITE, prog } from "./lib";

// Scene 7 of RM-S001: "Colder air gives less heat per unit of electricity.
// Near eighteen degrees, about one to four units." (7.03 s)
// Cues: "Colder air" 0.3, "unit of electricity" 1.8 to 3.5,
// "Near eighteen degrees" 3.5 to 5.0, "about one to four units" 5.0 to 7.0.
// Numbers from the script's card: 1.1 to 3.7 at about 18°F (-8°C), NRCan.

const AXIS0 = 1080; // y of zero heat
const PER = 150; // px per unit
const yU = (u: number) => AXIS0 - u * PER;
const BX = 640;
const BW = 190;

export const SceneCop: React.FC = () => {
  const frame = useCurrentFrame();
  const { fps } = useVideoConfig();


  const titleIn = prog(frame, fps, 0.1, 0.6);
  const inBox = prog(frame, fps, 1.7, 2.3);
  const shrink = prog(frame, fps, 0.4, 3.3);
  const oldBar = 1 - prog(frame, fps, 3.4, 3.8);
  const axis = prog(frame, fps, 3.5, 4.1);
  const minBar = prog(frame, fps, 5.0, 5.6);
  const range = prog(frame, fps, 5.5, 6.5);

  // qualitative bar: taller when mild, shorter as the air gets colder (no numbers shown)
  const qTop = interpolate(shrink, [0, 1], [yU(5.2), yU(3.4)]);
  // thermometer level drops while the air gets colder
  const tLevel = interpolate(shrink, [0, 1], [300, 410], clamp);

  return (
    <Background>
      <div
        style={{
          position: "absolute",
          top: 210,
          width: 1080,
          textAlign: "center",
          color: WHITE,
          fontWeight: 800,
          fontSize: 54,
          opacity: titleIn,
          translate: `0px ${interpolate(titleIn, [0, 1], [16, 0])}px`,
        }}
      >
        Heat per unit of electricity
      </div>
      <svg width={1080} height={1200} style={{ position: "absolute", left: 0, top: 0 }}>
        {/* thermometer showing colder air */}
        <g opacity={titleIn}>
          <rect x={160} y={300} width={40} height={230} rx={20} fill="none" stroke={PIPE} strokeWidth={5} />
          <rect x={170} y={tLevel} width={20} height={540 - tLevel} rx={10} fill={interpolate(shrink, [0, 1], [0, 1]) > 0.5 ? ICE : AMBER} />
          <circle cx={180} cy={560} r={36} fill="none" stroke={PIPE} strokeWidth={5} />
          <circle cx={180} cy={560} r={26} fill={shrink > 0.5 ? ICE : AMBER} />
          <path d={`M235 ${330} l0 ${interpolate(shrink, [0, 1], [0, 150])} m-14 -18 l14 18 l14 -18`} fill="none" stroke={ICE} strokeWidth={5} strokeLinecap="round" opacity={shrink > 0.02 ? 1 : 0} />
        </g>

        {/* electricity in */}
        <g opacity={inBox} style={{ translate: `${interpolate(inBox, [0, 1], [-30, 0])}px 0px` }}>
          <rect x={110} y={yU(1)} width={200} height={PER} rx={16} fill={INK} stroke={MINT} strokeWidth={6} />
          <path d={`M222 ${yU(1) + 22} l-44 58 h34 l-16 50 l46 -64 h-34 z`} fill={MINT} />
          <path d={`M330 ${yU(0.5)} h${230 * inBox}`} stroke={MINT} strokeWidth={6} strokeDasharray="14 12" />
          <path d={`M${560} ${yU(0.5) - 16} l20 16 l-20 16`} fill="none" stroke={MINT} strokeWidth={6} opacity={inBox > 0.9 ? 1 : 0} />
        </g>

        {/* axis */}
        <line x1={BX - 40} x2={BX + BW + 60} y1={AXIS0} y2={AXIS0} stroke={PIPE} strokeWidth={5} opacity={Math.max(titleIn, axis)} />
        <g opacity={axis}>
          <line x1={BX - 40} x2={BX - 40} y1={AXIS0} y2={yU(4.2)} stroke={PIPE} strokeWidth={4} />
          {[1, 2, 3, 4].map((u) => (
            <g key={u}>
              <line x1={BX - 52} x2={BX + BW + 60} y1={yU(u)} y2={yU(u)} stroke={PIPE} strokeWidth={2} strokeDasharray="6 10" opacity={0.7} />
              <text x={BX - 66} y={yU(u) + 12} fill={WHITE} opacity={0.75} fontSize={34} fontWeight={700} textAnchor="end" fontFamily="Inter">
                {u}
              </text>
            </g>
          ))}
        </g>

        {/* qualitative heat bar */}
        <rect x={BX} y={qTop} width={BW} height={AXIS0 - qTop} rx={10} fill={AMBER} opacity={0.85 * oldBar * titleIn} />

        {/* the measured range: 1.1 to 3.7 */}
        <rect x={BX} y={yU(1.1 * minBar)} width={BW} height={1.1 * minBar * PER} rx={8} fill={AMBER} />
        <rect
          x={BX}
          y={yU(1.1 + 2.6 * range)}
          width={BW}
          height={2.6 * range * PER}
          rx={8}
          fill="url(#hatch)"
          stroke={AMBER}
          strokeWidth={5}
          opacity={range > 0 ? 1 : 0}
        />
        <defs>
          <pattern id="hatch" width={22} height={22} patternUnits="userSpaceOnUse" patternTransform="rotate(45)">
            <rect width={22} height={22} fill="rgba(255,181,71,0.18)" />
            <line x1={0} y1={0} x2={0} y2={22} stroke={AMBER} strokeWidth={6} opacity={0.5} />
          </pattern>
        </defs>
        {/* 1 unit reference line */}
        <line x1={BX - 40} x2={BX + BW + 60} y1={yU(1)} y2={yU(1)} stroke={MINT} strokeWidth={4} opacity={inBox * axis} />
      </svg>

      <Label x={290} y={650} text="Colder air" color={ICE} t={0.4} frame={frame} fps={fps} size={32} anchor="start" />
      <div style={{ opacity: oldBar, position: "absolute", inset: 0 }}>
        <Label x={BX + BW / 2} y={yU(3.4) - 50} text="Less heat" color={AMBER} t={1.2} frame={frame} fps={fps} size={32} />
      </div>
      <Label x={210} y={yU(1) - 50} text="1 unit in" color={MINT} t={1.9} frame={frame} fps={fps} size={32} />
      <Label x={290} y={720} text="About 18°F (-8°C)" color={WHITE} t={3.5} frame={frame} fps={fps} size={32} anchor="start" filled />
      <Label x={BX + BW + 24} y={yU(1.1)} text="1.1" color={AMBER} t={5.1} frame={frame} fps={fps} size={40} anchor="start" filled />
      <Label x={BX + BW + 24} y={yU(3.7)} text="3.7" color={AMBER} t={5.9} frame={frame} fps={fps} size={40} anchor="start" filled />
      <Label x={BX + BW / 2} y={yU(3.7) - 60} text="Heat out" color={AMBER} t={5.6} frame={frame} fps={fps} size={32} />
    </Background>
  );
};
