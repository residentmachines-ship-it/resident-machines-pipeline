import React from "react";
import { interpolate } from "remotion";
import { AMBER, ICE, INK, MINT, WHITE, clamp, easeBack, prog, seeded } from "../../lib";

// Cartoon mix (config.yaml cartoon_scenes: true): flat machines with simple faces, drawn in code.
// Original shapes only: plain household machines with two round eyes and a line mouth. No people, no
// known characters, no "shocked" or scared faces (brand rule): moods stay mild.

export const CORAL = "#FF7A6B"; // used only for the "wrong way" mark
export const BODY = "#E6ECF3";
export const TRIM = "#B9C6D6";
export const DARK = "#2A3A55";
export const GLASS = "#2E5C8A";
export const OUT = 10; // outline width in machine units

export const MOODS = ["calm", "happy", "worried", "tired", "confused", "proud"] as const;
export type Mood = (typeof MOODS)[number];
export const MACHINES = ["dishwasher", "fridge", "washer", "water_heater", "ac_unit", "toilet", "bulb", "panel", "box"] as const;
export type Machine = (typeof MACHINES)[number];

type Timed<T> = T & { t: number };

/** The entry in effect at second s (the last one whose t has passed), or the first one before that. */
export function current<T extends { t: number }>(list: T[], s: number): { item: T; index: number } {
  let k = 0;
  list.forEach((m, i) => {
    if (s >= m.t) k = i;
  });
  return { item: list[k], index: k };
}

// ------------------------------------------------------------------ face

export const Face: React.FC<{
  mood: Mood;
  s: number; // seconds into the scene
  since: number; // seconds since this mood began
  seed: string;
  size?: number;
  line?: string; // mouth and brow colour (light on a dark glass face)
}> = ({ mood, s, since, seed, size = 1, line = INK }) => {
  // blink about every 3 seconds, at a seeded offset so two machines never blink together
  const period = 2.6 + seeded(seed, 7) * 1.4;
  const ph = (s + seeded(seed, 8) * period) % period;
  const blink = ph < 0.13 ? interpolate(ph, [0, 0.065, 0.13], [1, 0.08, 1]) : 1;
  const look = interpolate(Math.sin(s * 0.9 + seeded(seed, 9) * 6), [-1, 1], [-7, 7]);
  const pop = interpolate(since, [0, 0.12, 0.3], [0.85, 1.08, 1], clamp);
  const eye = (x: number) => {
    if (mood === "proud") {
      return <path d={`M ${x - 26} 6 Q ${x} -26 ${x + 26} 6`} fill="none" stroke={line} strokeWidth={9} strokeLinecap="round" />;
    }
    const lid = mood === "tired" ? 0.5 : 1;
    return (
      <g>
        <ellipse cx={x} cy={0} rx={30} ry={34 * blink} fill={WHITE} stroke={INK} strokeWidth={6} />
        <circle cx={x + look} cy={mood === "tired" ? 10 : 4} r={14 * Math.min(1, blink * 1.4)} fill={INK} />
        {lid < 1 && blink > 0.5 ? (
          <path d={`M ${x - 33} 0 A 33 33 0 0 1 ${x + 33} 0 Z`} fill={TRIM} stroke={INK} strokeWidth={6} />
        ) : null}
      </g>
    );
  };
  const brows: Record<Mood, string | null> = {
    calm: null,
    happy: null,
    proud: null,
    worried: "M -82 -44 L -34 -60 M 82 -44 L 34 -60",
    tired: "M -80 -46 L -32 -46 M 80 -46 L 32 -46",
    confused: "M -82 -62 L -32 -56 M 80 -44 L 32 -46",
  };
  const mouth: Record<Mood, React.ReactNode> = {
    calm: <path d="M -32 58 Q 0 78 32 58" fill="none" stroke={line} strokeWidth={9} strokeLinecap="round" />,
    happy: <path d="M -50 48 Q 0 104 50 48" fill="none" stroke={line} strokeWidth={10} strokeLinecap="round" />,
    proud: <path d="M -54 44 Q 0 116 54 44 Z" fill={line} stroke={line} strokeWidth={6} strokeLinejoin="round" />,
    worried: <path d="M -34 72 Q 0 52 34 72" fill="none" stroke={line} strokeWidth={9} strokeLinecap="round" />,
    tired: <path d="M -28 66 L 28 66" fill="none" stroke={line} strokeWidth={9} strokeLinecap="round" />,
    confused: <path d="M -36 66 Q -18 54 0 66 T 36 66" fill="none" stroke={line} strokeWidth={9} strokeLinecap="round" />,
  };
  const cheeks = mood === "happy" || mood === "proud";
  return (
    <g transform={`scale(${size * pop})`}>
      {cheeks ? (
        <g opacity={0.45}>
          <ellipse cx={-80} cy={42} rx={18} ry={11} fill={AMBER} />
          <ellipse cx={80} cy={42} rx={18} ry={11} fill={AMBER} />
        </g>
      ) : null}
      {eye(-55)}
      {eye(55)}
      {brows[mood] ? <path d={brows[mood]!} fill="none" stroke={line} strokeWidth={8} strokeLinecap="round" /> : null}
      {mouth[mood]}
      {mood === "worried" ? (
        <path d="M 96 -30 C 108 -12 112 -2 112 6 A 16 16 0 0 1 80 6 C 80 -2 84 -12 96 -30 Z" fill={ICE} stroke={INK} strokeWidth={4}
          opacity={interpolate(since, [0.2, 0.5], [0, 1], clamp)} />
      ) : null}
    </g>
  );
};

// ------------------------------------------------------------------ machines (local box -200..200 x -250..250)

const o = { stroke: INK, strokeWidth: OUT, strokeLinejoin: "round" as const };

/** Where each machine wears its face: centre and size, and whether the face sits on dark glass. */
export const FACE_AT: Record<Machine, { x: number; y: number; size: number; dark?: boolean }> = {
  dishwasher: { x: 0, y: 50, size: 1.3 },
  fridge: { x: 0, y: 75, size: 1.15 },
  washer: { x: 0, y: 26, size: 0.95, dark: true },
  water_heater: { x: 0, y: -10, size: 1.2 },
  ac_unit: { x: 0, y: -122, size: 0.95 },
  toilet: { x: 0, y: -172, size: 0.85 },
  bulb: { x: 0, y: -75, size: 1.2 },
  panel: { x: 0, y: -142, size: 0.95 },
  box: { x: 0, y: 0, size: 1.35 },
};

export const MachineBody: React.FC<{ machine: Machine; s: number; spin?: boolean; glow?: number }> = ({ machine, s, spin = false, glow = 0 }) => {
  switch (machine) {
    case "dishwasher":
      return (
        <g>
          <rect x={-170} y={-212} width={340} height={432} rx={34} fill={BODY} {...o} />
          <rect x={-170} y={-212} width={340} height={84} rx={34} fill={TRIM} {...o} />
          <rect x={-138} y={-188} width={120} height={36} rx={10} fill={DARK} />
          {[60, 100, 140].map((x, i) => (
            <circle key={x} cx={x - 12} cy={-170} r={13} fill={[MINT, AMBER, WHITE][i]} stroke={INK} strokeWidth={5} />
          ))}
          <rect x={-110} y={-104} width={220} height={24} rx={12} fill={DARK} />
          <rect x={-150} y={214} width={60} height={22} rx={6} fill={DARK} />
          <rect x={90} y={214} width={60} height={22} rx={6} fill={DARK} />
        </g>
      );
    case "fridge":
      return (
        <g>
          <rect x={-140} y={-250} width={280} height={496} rx={30} fill={BODY} {...o} />
          <line x1={-140} x2={140} y1={-80} y2={-80} stroke={INK} strokeWidth={OUT} />
          <rect x={94} y={-212} width={18} height={96} rx={9} fill={DARK} />
          <rect x={94} y={-52} width={18} height={120} rx={9} fill={DARK} />
          <rect x={-104} y={-220} width={70} height={14} rx={7} fill={ICE} opacity={0.8} />
        </g>
      );
    case "washer": {
      const a = spin ? s * 220 : s * 25;
      return (
        <g>
          <rect x={-180} y={-205} width={360} height={410} rx={30} fill={BODY} {...o} />
          <rect x={-180} y={-205} width={360} height={74} rx={30} fill={TRIM} {...o} />
          <circle cx={122} cy={-168} r={22} fill={WHITE} stroke={INK} strokeWidth={6} />
          <rect x={-146} y={-182} width={110} height={28} rx={8} fill={DARK} />
          <circle cx={0} cy={36} r={138} fill={TRIM} {...o} />
          <circle cx={0} cy={36} r={112} fill={GLASS} stroke={INK} strokeWidth={6} />
          <g transform={`rotate(${a} 0 36)`} opacity={0.5}>
            <path d="M -112 60 Q -56 30 0 60 T 112 60 L 112 80 A 112 112 0 0 1 -112 80 Z" fill={ICE} />
          </g>
        </g>
      );
    }
    case "water_heater":
      return (
        <g>
          <rect x={-58} y={-292} width={26} height={70} rx={6} fill={TRIM} {...o} />
          <rect x={32} y={-292} width={26} height={70} rx={6} fill={TRIM} {...o} />
          <rect x={-62} y={-300} width={34} height={16} rx={5} fill={ICE} stroke={INK} strokeWidth={5} />
          <rect x={28} y={-300} width={34} height={16} rx={5} fill={AMBER} stroke={INK} strokeWidth={5} />
          <rect x={-132} y={-232} width={264} height={472} rx={64} fill={BODY} {...o} />
          <path d="M -132 -170 Q 0 -140 132 -170" fill="none" stroke={INK} strokeWidth={6} opacity={0.5} />
          <rect x={-62} y={140} width={124} height={62} rx={14} fill={TRIM} stroke={INK} strokeWidth={6} />
          <path d="M 0 150 C 16 166 20 176 20 184 A 20 20 0 0 1 -20 184 C -20 176 -16 166 0 150 Z" fill={AMBER} stroke={INK} strokeWidth={4} />
        </g>
      );
    case "ac_unit": {
      const a = s * (spin ? 360 : 90);
      return (
        <g>
          <rect x={-190} y={-215} width={380} height={420} rx={26} fill={BODY} {...o} />
          {[-160, -135, 135, 160].map((x) => (
            <line key={x} x1={x} x2={x} y1={-170} y2={170} stroke={TRIM} strokeWidth={8} strokeLinecap="round" />
          ))}
          <circle cx={0} cy={78} r={108} fill={DARK} {...o} />
          <g transform={`rotate(${a} 0 78)`}>
            {[0, 120, 240].map((r) => (
              <ellipse key={r} cx={0} cy={28} rx={22} ry={48} fill={TRIM} transform={`rotate(${r} 0 78)`} />
            ))}
          </g>
          <circle cx={0} cy={78} r={16} fill={WHITE} stroke={INK} strokeWidth={5} />
          <rect x={-170} y={205} width={340} height={24} rx={8} fill={DARK} />
        </g>
      );
    }
    case "toilet":
      return (
        <g>
          <rect x={-122} y={-244} width={244} height={160} rx={24} fill={BODY} {...o} />
          <rect x={-104} y={-222} width={46} height={14} rx={7} fill={TRIM} stroke={INK} strokeWidth={5} />
          <path d="M -150 -64 Q -150 120 -64 150 L 64 150 Q 150 120 150 -64 Z" fill={BODY} {...o} />
          <ellipse cx={0} cy={-64} rx={150} ry={40} fill={TRIM} {...o} />
          <ellipse cx={0} cy={-62} rx={104} ry={22} fill={GLASS} opacity={0.6} />
          <rect x={-66} y={150} width={132} height={78} rx={16} fill={BODY} {...o} />
        </g>
      );
    case "bulb":
      return (
        <g>
          {glow > 0 ? <circle cx={0} cy={-70} r={230} fill={AMBER} opacity={0.18 * glow} /> : null}
          <path d="M -150 -70 A 150 150 0 1 1 150 -70 Q 150 10 70 70 L 70 110 L -70 110 L -70 70 Q -150 10 -150 -70 Z" fill="#FFF3C4" {...o} />
          <rect x={-72} y={110} width={144} height={92} rx={18} fill={TRIM} {...o} />
          {[134, 158, 182].map((y) => (
            <line key={y} x1={-72} x2={72} y1={y} y2={y} stroke={INK} strokeWidth={6} />
          ))}
          <rect x={-34} y={200} width={68} height={28} rx={12} fill={DARK} />
        </g>
      );
    case "panel":
      return (
        <g>
          <rect x={-150} y={-240} width={300} height={480} rx={22} fill="#C9D3DF" {...o} />
          <rect x={-122} y={-50} width={244} height={262} rx={14} fill={BODY} stroke={INK} strokeWidth={6} />
          {[0, 1, 2, 3, 4].map((r) =>
            [-1, 1].map((c) => (
              <g key={`${r}${c}`}>
                <rect x={c < 0 ? -104 : 14} y={-30 + r * 48} width={90} height={34} rx={8} fill={DARK} />
                <rect x={c < 0 ? -66 : 52} y={-25 + r * 48} width={16} height={24} rx={4} fill={(r + c) % 3 === 0 ? MINT : WHITE} />
              </g>
            )),
          )}
        </g>
      );
    default:
      return <rect x={-180} y={-180} width={360} height={360} rx={50} fill={BODY} {...o} />;
  }
};

/** A machine with its face, a slow idle bob and a small hop whenever its mood changes. */
export const Toon: React.FC<{
  machine: Machine;
  cx: number;
  cy: number;
  scale: number;
  s: number;
  fps: number;
  frame: number;
  moods: Timed<{ mood: Mood }>[];
  seed: string;
  spin?: boolean;
  glow?: number;
  enter?: number;
}> = ({ machine, cx, cy, scale, s, fps, frame, moods, seed, spin, glow, enter = 0 }) => {
  const list = moods.length ? moods : [{ mood: "calm" as Mood, t: 0 }];
  const { item } = current(list, s);
  const since = Math.max(0, s - item.t);
  const inP = prog(frame, fps, enter, enter + 0.55, easeBack);
  const hop = s >= item.t ? Math.sin(Math.min(1, since / 0.35) * Math.PI) * 26 : 0;
  const bob = Math.sin(s * 2.1 + seeded(seed, 3) * 6) * 6;
  const wobble = item.mood === "worried" ? Math.sin(s * 9) * 1.6 : item.mood === "happy" ? Math.sin(s * 4) * 2.2 : 0;
  const squash = interpolate(since, [0, 0.12, 0.3], [0.94, 1.04, 1], clamp);
  const f = FACE_AT[machine];
  return (
    <g transform={`translate(${cx} ${cy - hop - bob}) rotate(${wobble}) scale(${scale * inP} ${scale * inP * squash})`}>
      <ellipse cx={0} cy={262 + hop / scale} rx={190} ry={22} fill="#000" opacity={0.28} />
      <MachineBody machine={machine} s={s} spin={spin} glow={glow} />
      <g transform={`translate(${f.x} ${f.y})`}>
        <Face mood={item.mood} s={s} since={since} seed={seed} size={f.size} line={f.dark ? WHITE : INK} />
      </g>
    </g>
  );
};

// ------------------------------------------------------------------ effects around a machine

export const EFFECTS = ["heat", "cold", "water", "bubbles", "air", "steam", "glow", "sparkle"] as const;
export type Effect = (typeof EFFECTS)[number];

export const Effects: React.FC<{ list: Timed<{ kind: Effect }>[]; s: number; cx: number; cy: number; hw: number; hh: number; seed: string }> = ({
  list,
  s,
  cx,
  cy,
  hw,
  hh,
  seed,
}) => (
  <g>
    {list.map((e, n) => {
      if (s < e.t) return null;
      const u = s - e.t;
      const fade = interpolate(u, [0, 0.4], [0, 1], clamp);
      const r = (k: number) => seeded(`${seed}:${n}`, k);
      switch (e.kind) {
        case "heat":
          return (
            <g key={n} opacity={fade}>
              {[-0.45, 0, 0.45].map((dx, i) => {
                const ph = ((u * 0.7 + i * 0.33) % 1);
                const x = cx + dx * hw;
                const y = cy - hh - 20 - ph * 140;
                return <path key={i} d={`M ${x} ${y + 90} q 22 -22 0 -45 q -22 -22 0 -45`} fill="none" stroke={AMBER} strokeWidth={10}
                  strokeLinecap="round" opacity={1 - ph} />;
              })}
            </g>
          );
        case "steam":
          return (
            <g key={n} opacity={fade}>
              {[0, 1, 2, 3].map((i) => {
                const ph = (u * 0.5 + i * 0.25) % 1;
                return <circle key={i} cx={cx + (r(i) - 0.5) * hw * 0.8 + Math.sin(ph * 6) * 14} cy={cy - hh - ph * 220} r={26 + ph * 40}
                  fill={WHITE} opacity={0.55 * (1 - ph)} />;
              })}
            </g>
          );
        case "cold":
        case "sparkle":
          return (
            <g key={n} opacity={fade}>
              {[0, 1, 2, 3, 4, 5, 6, 7].map((i) => {
                const ang = r(i) * Math.PI * 2;
                const rad = 1.15 + r(i + 20) * 0.35;
                const x = cx + Math.cos(ang) * hw * rad;
                const y = cy + Math.sin(ang) * hh * rad * 0.85 + (e.kind === "cold" ? ((u * 40 + i * 30) % 60) - 30 : 0);
                const tw = e.kind === "sparkle" ? 0.5 + 0.5 * Math.sin(u * 6 + i * 2) : 1;
                if (e.kind === "sparkle") {
                  // a filled four-point star that twinkles in place (never a cross, which would read as "wrong")
                  const z = 26 * tw;
                  return (
                    <path key={i} transform={`translate(${x} ${y})`} fill={i % 3 === 0 ? AMBER : WHITE} opacity={0.95}
                      d={`M 0 ${-z} Q ${z * 0.18} ${-z * 0.18} ${z} 0 Q ${z * 0.18} ${z * 0.18} 0 ${z} Q ${-z * 0.18} ${z * 0.18} ${-z} 0 Q ${-z * 0.18} ${-z * 0.18} 0 ${-z} Z`} />
                  );
                }
                const z = 20;
                return (
                  <g key={i} transform={`translate(${x} ${y}) rotate(${u * 40 + i * 20})`} opacity={0.9}>
                    <path d={`M ${-z} 0 L ${z} 0 M 0 ${-z} L 0 ${z} M ${-z * 0.7} ${-z * 0.7} L ${z * 0.7} ${z * 0.7} M ${z * 0.7} ${-z * 0.7} L ${-z * 0.7} ${z * 0.7}`}
                      stroke={ICE} strokeWidth={6} strokeLinecap="round" />
                  </g>
                );
              })}
            </g>
          );
        case "water":
          return (
            <g key={n} opacity={fade}>
              {[0, 1, 2, 3, 4, 5].map((i) => {
                const ph = (u * 0.9 + r(i)) % 1;
                const x = cx + (r(i + 10) - 0.5) * hw * 1.6;
                const y = cy - hh - 60 + ph * (hh * 0.9);
                return <path key={i} d={`M ${x} ${y - 22} C ${x + 14} ${y - 4} ${x + 18} ${y + 4} ${x + 18} ${y + 10} A 18 18 0 0 1 ${x - 18} ${y + 10} C ${x - 18} ${y + 4} ${x - 14} ${y - 4} ${x} ${y - 22} Z`}
                  fill={ICE} stroke={INK} strokeWidth={4} opacity={1 - ph * 0.6} />;
              })}
            </g>
          );
        case "bubbles":
          return (
            <g key={n} opacity={fade}>
              {[0, 1, 2, 3, 4, 5, 6].map((i) => {
                const ph = (u * 0.6 + r(i)) % 1;
                return <circle key={i} cx={cx + (r(i + 30) - 0.5) * hw * 1.4 + Math.sin(ph * 8 + i) * 10} cy={cy + hh * 0.3 - ph * hh * 1.6}
                  r={10 + r(i + 40) * 18} fill="none" stroke={WHITE} strokeWidth={5} opacity={1 - ph} />;
              })}
            </g>
          );
        case "air":
          return (
            <g key={n} opacity={fade}>
              {[-0.5, 0, 0.5].map((dy, i) => {
                const ph = (u * 0.8 + i * 0.3) % 1;
                const x = cx + hw * 0.9 + ph * 200;
                const y = cy + dy * hh;
                return <path key={i} d={`M ${x - 120} ${y} q 40 -30 80 0 t 80 0`} fill="none" stroke={MINT} strokeWidth={9} strokeLinecap="round"
                  opacity={1 - ph} />;
              })}
            </g>
          );
        default:
          return null; // glow is drawn by the bulb, or as a soft ring below
      }
    })}
  </g>
);

// ------------------------------------------------------------------ speech bubble (plain English, short)

export const SpeechBubble: React.FC<{ x: number; y: number; w: number; text: string; p: number; tailX: number; tailY: number }> = ({
  x,
  y,
  w,
  text,
  p,
  tailX,
  tailY,
}) => (
  <div style={{ position: "absolute", left: x, top: y, width: w, opacity: p, scale: interpolate(p, [0, 1], [0.8, 1]), transformOrigin: `${tailX - x}px 100%` }}>
    <div style={{ background: WHITE, color: INK, borderRadius: 34, border: `6px solid ${INK}`, padding: "22px 30px", fontWeight: 800, fontSize: 50,
      lineHeight: 1.12, textAlign: "center" }}>
      {text}
    </div>
    <svg width={w} height={60} style={{ position: "absolute", left: 0, top: "100%", marginTop: -8, overflow: "visible" }}>
      <path d={`M ${Math.max(40, Math.min(w - 40, tailX - x)) - 26} 0 L ${tailX - x} ${Math.max(30, tailY - y)} L ${Math.max(40, Math.min(w - 40, tailX - x)) + 26} 0 Z`}
        fill={WHITE} stroke={INK} strokeWidth={6} strokeLinejoin="round" />
      <rect x={Math.max(40, Math.min(w - 40, tailX - x)) - 22} y={-12} width={44} height={14} fill={WHITE} />
    </svg>
  </div>
);

// ------------------------------------------------------------------ countable objects

export const ICONS = ["drop", "jug", "bolt", "flame", "snow", "clock", "plate", "shirt", "bulb", "leaf", "house"] as const;
export type Icon = (typeof ICONS)[number];

/** One countable object in a 100 x 100 box centred on 0,0. */
export const IconShape: React.FC<{ icon: Icon; color?: string }> = ({ icon, color }) => {
  const st = { stroke: INK, strokeWidth: 5, strokeLinejoin: "round" as const };
  switch (icon) {
    case "drop":
      return <path d="M 0 -44 C 26 -10 38 8 38 20 A 38 38 0 0 1 -38 20 C -38 8 -26 -10 0 -44 Z" fill={color ?? ICE} {...st} />;
    case "jug":
      return (
        <g>
          <path d="M -30 -20 L -18 -40 L 6 -40 L 18 -20 L 34 -20 L 34 42 L -34 42 L -34 -20 Z" fill={color ?? WHITE} {...st} />
          <path d="M 10 -20 Q 28 -36 34 -8" fill="none" stroke={INK} strokeWidth={5} />
          <rect x={-26} y={4} width={52} height={30} rx={4} fill={ICE} opacity={0.7} />
        </g>
      );
    case "bolt":
      return <path d="M 10 -46 L -30 6 L -4 6 L -14 46 L 30 -8 L 4 -8 Z" fill={color ?? AMBER} {...st} />;
    case "flame":
      return (
        <g>
          <path d="M 0 -46 C 30 -14 40 6 36 22 A 36 30 0 0 1 -36 22 C -40 4 -24 -8 -14 -24 C -8 -10 0 -6 4 -12 C 8 -22 4 -34 0 -46 Z" fill={color ?? AMBER} {...st} />
          <path d="M 0 0 C 14 12 16 22 12 30 A 13 12 0 0 1 -12 30 C -14 22 -8 12 0 0 Z" fill="#FFE08A" />
        </g>
      );
    case "snow":
      return (
        <g stroke={color ?? ICE} strokeWidth={9} strokeLinecap="round">
          <line x1={-40} x2={40} y1={0} y2={0} />
          <line x1={-20} x2={20} y1={-35} y2={35} />
          <line x1={20} x2={-20} y1={-35} y2={35} />
        </g>
      );
    case "clock":
      return (
        <g>
          <circle cx={0} cy={0} r={40} fill={color ?? WHITE} {...st} />
          <path d="M 0 -24 L 0 0 L 18 10" fill="none" stroke={INK} strokeWidth={7} strokeLinecap="round" />
        </g>
      );
    case "plate":
      return (
        <g>
          <circle cx={0} cy={0} r={40} fill={color ?? WHITE} {...st} />
          <circle cx={0} cy={0} r={24} fill="none" stroke={TRIM} strokeWidth={6} />
        </g>
      );
    case "shirt":
      return <path d="M -16 -38 Q 0 -26 16 -38 L 44 -22 L 32 0 L 22 -6 L 22 40 L -22 40 L -22 -6 L -32 0 L -44 -22 Z" fill={color ?? MINT} {...st} />;
    case "bulb":
      return (
        <g>
          <path d="M -28 -12 A 30 30 0 1 1 28 -12 Q 28 6 14 18 L 14 26 L -14 26 L -14 18 Q -28 6 -28 -12 Z" fill={color ?? "#FFF3C4"} {...st} />
          <rect x={-14} y={26} width={28} height={16} rx={4} fill={TRIM} {...st} />
        </g>
      );
    case "leaf":
      return <path d="M -36 36 C -40 -10 -4 -40 40 -40 C 40 6 10 40 -36 36 Z M -36 36 L 14 -14" fill={color ?? MINT} {...st} />;
    case "house":
    default:
      return <path d="M -40 -2 L 0 -40 L 40 -2 L 30 -2 L 30 40 L -30 40 L -30 -2 Z" fill={color ?? WHITE} {...st} />;
  }
};
