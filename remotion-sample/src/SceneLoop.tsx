import React from "react";
import { interpolate, useCurrentFrame, useVideoConfig } from "remotion";
import { AMBER, Background, clamp, ICE, INK, Label, MINT, PIPE, Pt, WHITE, pathD, pointAt, polyLen, prog } from "./lib";

// Scene 6 of RM-S001: "A compressor squeezes the vapor and makes it hot.
// Indoors, that heat warms your home." (5.77 s)
// Cues: "compressor" 0.3, "squeezes" 0.9, "makes it hot" 1.9 to 3.0,
// "Indoors" 3.0, "warms your home" 4.2 to 5.7.

// Closed refrigerant loop, starting at the outdoor coil and running clockwise
const loop: Pt[] = [
  [175, 1010], // outdoor coil
  [175, 960],
  [330, 960], // to compressor
  [330, 560],
  [720, 560], // into the house, along the indoor coil
  [930, 560],
  [930, 760],
  [480, 760], // expansion valve
  [175, 760],
  [175, 1010],
];
const LEN = polyLen(loop);
// distances along the loop where the refrigerant changes state
const lenTo = (n: number) => polyLen(loop.slice(0, n + 1));
const D_COMP = lenTo(2) + 40; // just after the compressor
const D_VALVE = lenTo(7);

const House: React.FC<{ warm: number; draw: number }> = ({ warm, draw }) => {
  const d = "M570 1150 L570 470 L760 330 L960 470 L960 1150";
  return (
    <g>
      <path d={`${d} Z`} fill={AMBER} opacity={warm * 0.12} />
      <path d={d} fill="none" stroke={WHITE} strokeWidth={6} strokeLinejoin="round" strokeDasharray={2200} strokeDashoffset={2200 * (1 - draw)} opacity={0.85} />
    </g>
  );
};

export const SceneLoop: React.FC = () => {
  const frame = useCurrentFrame();
  const { fps } = useVideoConfig();
  const s = frame / fps;

  const drawIn = prog(frame, fps, 0, 0.8);
  const squeeze = interpolate(s, [0.85, 1.05, 1.3, 1.5, 1.7], [1, 0.82, 1.04, 0.86, 1], clamp);
  const hot = prog(frame, fps, 1.8, 2.5);
  const warm = prog(frame, fps, 3.1, 4.6);
  const flowSpeed = 260;

  const dots = Array.from({ length: 30 }, (_, i) => {
    const d = (i / 30) * LEN + s * flowSpeed;
    const dd = ((d % LEN) + LEN) % LEN;
    const isHot = dd > D_COMP && dd < D_VALVE;
    return { p: pointAt(loop, d), isHot };
  });

  const ground = 1150;

  return (
    <Background>
      <svg width={1080} height={1200} style={{ position: "absolute", left: 0, top: 0 }}>
        <line x1={40} x2={1040} y1={ground} y2={ground} stroke={PIPE} strokeWidth={4} strokeDasharray={`${1000 * drawIn} 2000`} />
        <House warm={warm} draw={drawIn} />

        {/* pipes */}
        <path d={pathD(loop)} fill="none" stroke={PIPE} strokeWidth={16} strokeLinejoin="round" strokeDasharray={LEN} strokeDashoffset={LEN * (1 - drawIn)} />
        {/* hot section glows once the compressor has done its work */}
        <path
          d={pathD(loop.slice(2, 8))}
          fill="none"
          stroke={AMBER}
          strokeWidth={16}
          strokeLinejoin="round"
          opacity={hot * 0.55}
        />

        {/* outdoor unit */}
        <g opacity={drawIn}>
          <rect x={80} y={900} width={360} height={225} rx={18} fill={INK} stroke={WHITE} strokeWidth={5} opacity={0.95} />
          {/* coil fins */}
          {Array.from({ length: 9 }, (_, i) => (
            <line key={i} x1={110 + i * 15} x2={110 + i * 15} y1={985} y2={1095} stroke={ICE} strokeWidth={4} opacity={0.8} />
          ))}
          <rect x={102} y={980} width={142} height={120} rx={8} fill="none" stroke={ICE} strokeWidth={4} />
        </g>
        {/* compressor */}
        <g style={{ transformOrigin: "330px 1040px", scale: `${squeeze}` }} opacity={drawIn}>
          <ellipse cx={330} cy={1040} rx={70} ry={60} fill={interpolate(hot, [0, 1], [0, 1]) > 0.5 ? "#3B2A14" : INK} stroke={hot > 0.5 ? AMBER : MINT} strokeWidth={6} />
          <path d="M300 1040 l20 -22 l0 44 l20 -22" fill="none" stroke={hot > 0.5 ? AMBER : MINT} strokeWidth={6} strokeLinejoin="round" />
        </g>
        <line x1={330} x2={330} y1={980} y2={960} stroke={PIPE} strokeWidth={16} opacity={drawIn} />

        {/* indoor coil */}
        <g opacity={drawIn}>
          <rect x={690} y={520} width={200} height={80} rx={10} fill={INK} stroke={hot > 0.5 ? AMBER : WHITE} strokeWidth={5} />
          {Array.from({ length: 10 }, (_, i) => (
            <line key={i} x1={705 + i * 19} x2={705 + i * 19} y1={530} y2={590} stroke={hot > 0.5 ? AMBER : PIPE} strokeWidth={4} />
          ))}
        </g>
        {/* expansion valve */}
        <g opacity={drawIn}>
          <circle cx={480} cy={760} r={30} fill={INK} stroke={WHITE} strokeWidth={5} />
          <path d="M462 742 L498 778 M498 742 L462 778" stroke={WHITE} strokeWidth={5} />
        </g>

        {/* refrigerant */}
        {dots.map(({ p: [x, y], isHot }, i) => (
          <circle key={i} cx={x} cy={y} r={isHot && hot > 0.3 ? 8 : 7} fill={isHot && hot > 0.3 ? AMBER : ICE} opacity={drawIn} />
        ))}

        {/* heat rising inside the house */}
        {Array.from({ length: 7 }, (_, i) => {
          const phase = ((s - 3.1) * 0.7 + i / 7) % 1;
          const x = 640 + i * 46;
          const y = 1080 - phase * 420;
          return (
            <path
              key={i}
              d={`M${x} ${y} q 12 -16 0 -32 q -12 -16 0 -32`}
              fill="none"
              stroke={AMBER}
              strokeWidth={6}
              strokeLinecap="round"
              opacity={warm * interpolate(phase, [0, 0.2, 0.75, 1], [0, 1, 1, 0], clamp)}
            />
          );
        })}
      </svg>

      <Label x={170} y={1168} text="Outdoor coil" color={ICE} t={0.15} frame={frame} fps={fps} size={26} />
      <Label x={395} y={1168} text="Compressor" color={MINT} t={0.3} frame={frame} fps={fps} size={26} />
      <Label x={450} y={660} text="Hot vapor" color={AMBER} t={1.9} frame={frame} fps={fps} size={30} filled />
      <Label x={790} y={655} text="Indoor coil" t={0.5} frame={frame} fps={fps} size={30} />
      <Label x={480} y={822} text="Expansion valve" t={0.6} frame={frame} fps={fps} size={26} />
      <Label x={765} y={1000} text="Warms your home" color={AMBER} t={4.2} frame={frame} fps={fps} size={34} />
    </Background>
  );
};
