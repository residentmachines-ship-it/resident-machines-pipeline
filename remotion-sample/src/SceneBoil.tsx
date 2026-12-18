import React from "react";
import { interpolate, useCurrentFrame, useVideoConfig } from "remotion";
import { AMBER, Background, clamp, ICE, INK, Label, MINT, PIPE, Pt, WHITE, pathD, pointAt, polyLen, prog } from "./lib";

// Scene 5 of RM-S001: "Next to that, twenty degree air is warm.
// So the refrigerant boils and soaks up its heat." (6.1 s)
// Cues (seconds into the scene): "twenty degree air" 1.1, "is warm" 2.0,
// "boils" 3.85, "soaks up its heat" 4.4 to 6.0.

const yOf = (t: number) => 700 - ((t + 70) * 400) / 110; // -70°F..40°F scale

const Thermo: React.FC<{ x: number; temp: number; color: string; fill: number; glow: number }> = ({
  x,
  temp,
  color,
  fill,
  glow,
}) => {
  const top = 290;
  const level = interpolate(fill, [0, 1], [720, yOf(temp)]);
  return (
    <g>
      <rect x={x - 26} y={top} width={52} height={440} rx={26} fill="none" stroke={PIPE} strokeWidth={6} />
      <rect x={x - 14} y={level} width={28} height={736 - level} rx={14} fill={color} />
      <circle cx={x} cy={752} r={46} fill="none" stroke={PIPE} strokeWidth={6} />
      <circle cx={x} cy={752} r={34} fill={color} />
      <circle cx={x} cy={752} r={34 + glow * 30} fill={color} opacity={glow * 0.25} />
      {[-60, -40, -20, 0, 20, 40].map((t) => (
        <line key={t} x1={x + 32} x2={x + 52} y1={yOf(t)} y2={yOf(t)} stroke={PIPE} strokeWidth={4} />
      ))}
    </g>
  );
};

// Serpentine coil tube
const coil: Pt[] = (() => {
  const rows = [880, 960, 1040, 1120];
  const xl = 170;
  const xr = 910;
  const pts: Pt[] = [];
  rows.forEach((y, i) => {
    const ltr = i % 2 === 0;
    pts.push([ltr ? xl : xr, y], [ltr ? xr : xl, y]);
    if (i < rows.length - 1) {
      const cx = ltr ? xr : xl;
      for (let a = 1; a < 12; a++) {
        const ang = -Math.PI / 2 + (Math.PI * a) / 12;
        const dir = ltr ? 1 : -1;
        pts.push([cx + dir * 40 * Math.cos(ang), y + 40 + 40 * Math.sin(ang)]);
      }
    }
  });
  return pts;
})();
const COIL_LEN = polyLen(coil);

export const SceneBoil: React.FC = () => {
  const frame = useCurrentFrame();
  const { fps } = useVideoConfig();
  const s = frame / fps;

  const thermIn = prog(frame, fps, 0.05, 0.6);
  const airFill = prog(frame, fps, 0.9, 1.9);
  const refFill = prog(frame, fps, 0.3, 1.3);
  const warm = prog(frame, fps, 1.95, 2.6);
  const coilDraw = prog(frame, fps, 0.2, 1.4);
  const boil = prog(frame, fps, 3.8, 4.4);
  const heat = prog(frame, fps, 4.35, 4.9);

  // refrigerant dots moving through the coil
  const dots = Array.from({ length: 26 }, (_, i) => {
    const d = (i / 26) * COIL_LEN + s * interpolate(boil, [0, 1], [70, 160]);
    return pointAt(coil, d);
  });

  // heat particles falling from the air into the coil
  const particles = Array.from({ length: 14 }, (_, i) => {
    const x = 210 + ((i * 53) % 680);
    const phase = ((s - 4.35) * 0.9 + i / 14) % 1;
    const y = 800 + phase * 300;
    const o = heat * interpolate(phase, [0, 0.15, 0.8, 1], [0, 1, 1, 0], clamp);
    return { x, y, o };
  });

  return (
    <Background>
      <svg width={1080} height={1200} style={{ position: "absolute", left: 0, top: 0 }}>
        <g opacity={thermIn}>
          <Thermo x={300} temp={20} color={AMBER} fill={airFill} glow={warm} />
          <Thermo x={780} temp={-61} color={ICE} fill={refFill} glow={0} />
        </g>
        {/* bracket showing the gap */}
        <g opacity={warm}>
          <line x1={540} x2={540} y1={yOf(20)} y2={yOf(20) + (yOf(-61) - yOf(20)) * warm} stroke={AMBER} strokeWidth={5} strokeDasharray="10 10" />
          <line x1={380} x2={700} y1={yOf(20)} y2={yOf(20)} stroke={AMBER} strokeWidth={3} opacity={0.5} />
          <line x1={380} x2={700} y1={yOf(-61)} y2={yOf(-61)} stroke={ICE} strokeWidth={3} opacity={0.5} />
        </g>
        {/* coil */}
        <path
          d={pathD(coil)}
          fill="none"
          stroke={interpolate(boil, [0, 1], [0, 1]) > 0.5 ? "#5C7FA8" : PIPE}
          strokeWidth={30}
          strokeLinecap="round"
          strokeLinejoin="round"
          strokeDasharray={COIL_LEN}
          strokeDashoffset={COIL_LEN * (1 - coilDraw)}
        />
        <path
          d={pathD(coil)}
          fill="none"
          stroke={INK}
          strokeWidth={18}
          strokeLinecap="round"
          strokeLinejoin="round"
          strokeDasharray={COIL_LEN}
          strokeDashoffset={COIL_LEN * (1 - coilDraw)}
        />
        <g opacity={coilDraw}>
          {dots.map(([x, y], i) => (
            <circle
              key={i}
              cx={x}
              cy={y}
              r={interpolate(boil, [0, 1], [6, 4 + ((i * 7) % 5)])}
              fill={boil > 0.01 && i % 2 === 0 ? WHITE : ICE}
              opacity={0.95}
            />
          ))}
        </g>
        {/* bubbles while boiling */}
        <g opacity={boil}>
          {Array.from({ length: 18 }, (_, i) => {
            const [x, y] = pointAt(coil, ((i * 0.37) % 1) * COIL_LEN + s * 120);
            const r = 5 + ((s * 6 + i) % 3) * 2;
            return <circle key={i} cx={x} cy={y - 2} r={r} fill="none" stroke={WHITE} strokeWidth={2.5} />;
          })}
        </g>
        {/* heat flowing in */}
        {particles.map((p, i) => (
          <path
            key={i}
            d={`M${p.x} ${p.y} q 10 -14 0 -28 q -10 -14 0 -28`}
            fill="none"
            stroke={AMBER}
            strokeWidth={5}
            strokeLinecap="round"
            opacity={p.o}
          />
        ))}
      </svg>

      <Label x={300} y={220} text="Outdoor air" t={0.2} frame={frame} fps={fps} />
      <Label x={780} y={220} text="Refrigerant" t={0.3} frame={frame} fps={fps} />
      <Label x={420} y={yOf(20)} text="20°F" color={AMBER} t={1.1} frame={frame} fps={fps} anchor="start" size={40} filled />
      <Label x={660} y={yOf(-61)} text="-61°F" color={ICE} t={0.8} frame={frame} fps={fps} anchor="end" size={40} filled />
      <Label x={540} y={(yOf(20) + yOf(-61)) / 2} text="Warm by comparison" color={AMBER} t={2.1} frame={frame} fps={fps} size={32} />
      <Label x={540} y={822} text="Outdoor coil" color={MINT} t={1.0} frame={frame} fps={fps} size={32} />
      <div style={{ position: "absolute", left: 0, top: 0, width: 1080, opacity: boil }}>
        <Label x={250} y={1168} text="Boils into vapor" color={WHITE} t={3.9} frame={frame} fps={fps} size={30} />
      </div>
      <Label x={800} y={1168} text="Soaks up heat" color={AMBER} t={4.5} frame={frame} fps={fps} size={30} />
    </Background>
  );
};
