import React from "react";
import { interpolate, useCurrentFrame, useVideoConfig } from "remotion";
import { useZone } from "../../lib";
import type { KitProps } from "../../SceneRouter";
import { AMBER, ICE, MINT, Photo, RealPill, RealStage, RealStyle, RealWords, WHITE, easeBack, prog } from "./lib";

// Realistic count: a number shown as real-looking objects (glass jugs of water, flames, light bulbs,
// bolts of light) popping in one by one over a blurred real photo, with a counter beside them.
type Group = { value: number; icon: string; label: string; display?: string; color?: string; t: number };
export type RealTallySpec = { groups: Group[]; each?: string; backdrop?: string; dur: number; words?: { text: string; t: number }[]; beats?: number[]; style?: RealStyle };

const HEAD = 110;

const Jug: React.FC<{ tint: string }> = ({ tint }) => (
  <g>
    <defs>
      <linearGradient id={`jw${tint}`} x1="0" y1="0" x2="0" y2="1">
        <stop offset="0%" stopColor={tint} stopOpacity={0.55} />
        <stop offset="100%" stopColor={tint} stopOpacity={0.95} />
      </linearGradient>
    </defs>
    <path d="M -30 -22 L -18 -42 L 6 -42 L 18 -22 L 34 -22 L 34 42 Q 34 48 28 48 L -28 48 Q -34 48 -34 42 Z" fill="rgba(255,255,255,0.22)"
      stroke="rgba(255,255,255,0.85)" strokeWidth={3} />
    <path d="M -31 0 L 31 0 L 31 42 Q 31 45 27 45 L -27 45 Q -31 45 -31 42 Z" fill={`url(#jw${tint})`} />
    <rect x={-6} y={-48} width={18} height={8} rx={3} fill="#e8edf3" />
    <path d="M -24 -14 L -24 38" stroke="white" strokeWidth={5} opacity={0.55} strokeLinecap="round" />
  </g>
);

const Flame: React.FC = () => (
  <g>
    <defs>
      <radialGradient id="fl" cx="50%" cy="70%" r="60%">
        <stop offset="0%" stopColor="#fff6c8" />
        <stop offset="45%" stopColor="#ffb547" />
        <stop offset="100%" stopColor="#e2541b" />
      </radialGradient>
    </defs>
    <circle cx={0} cy={10} r={46} fill={AMBER} opacity={0.25} style={{ filter: "blur(8px)" }} />
    <path d="M 0 -46 C 30 -14 40 6 36 22 A 36 30 0 0 1 -36 22 C -40 4 -24 -8 -14 -24 C -8 -10 0 -6 4 -12 C 8 -22 4 -34 0 -46 Z" fill="url(#fl)" />
  </g>
);

const Bolt: React.FC = () => (
  <g>
    <circle cx={0} cy={0} r={44} fill="#fff3c4" opacity={0.25} style={{ filter: "blur(8px)" }} />
    <path d="M 10 -46 L -30 6 L -4 6 L -14 46 L 30 -8 L 4 -8 Z" fill="#ffe27a" stroke="#fff" strokeWidth={3} />
  </g>
);

const Thing: React.FC<{ icon: string; color?: string }> = ({ icon, color }) =>
  icon === "flame" ? <Flame /> : icon === "bolt" ? <Bolt /> : <Jug tint={color === "mint" ? MINT : ICE} />;

export const RealTallyScene: React.FC<KitProps<RealTallySpec>> = ({ pillar, seed, spec }) => {
  const frame = useCurrentFrame();
  const { fps } = useVideoConfig();
  const z = useZone();
  const s = frame / fps;
  const st = spec.style;
  const words = spec.words ?? [];
  const top = words.length ? z.y0 + 230 : z.y0 + 40;
  const bottom = z.y1 - (spec.each ? 80 : 10);
  const W = z.x1 - z.x0;
  const counts = spec.groups.map((g) => Math.ceil(g.value));
  let cell = 170;
  for (; cell > 30; cell -= 2) {
    const need = counts.reduce((a, n) => a + HEAD + Math.ceil(n / Math.floor(W / cell)) * cell, 0) + 40 * (counts.length - 1);
    if (need <= bottom - top) break;
  }
  let y = top;
  return (
    <RealStage transition={st?.transition} s={s}>
      {spec.backdrop ? <Photo src={spec.backdrop} s={s} dur={spec.dur} move="pan" grade={st?.grade} seed={seed} blur={16} dim={0.42} /> : null}
      {spec.groups.map((g, gi) => {
        const n = counts[gi];
        const cols = Math.max(1, Math.min(n, Math.floor(W / cell)));
        const rows = Math.ceil(n / cols);
        const y0 = y;
        y += HEAD + rows * cell + 40;
        const spread = Math.min(2.2, 0.1 * n + 0.4);
        const shown = Math.min(n, Math.max(0, Math.floor(((s - g.t) / spread) * n) + 1));
        const ox = z.x0 + (W - cols * cell) / 2;
        return (
          <React.Fragment key={gi}>
            <div style={{ position: "absolute", left: z.x0, top: y0, width: W, display: "flex", alignItems: "baseline", gap: 22,
              opacity: prog(frame, fps, g.t, g.t + 0.4) }}>
              <span style={{ color: gi === 0 ? AMBER : MINT, fontWeight: 800, fontSize: 104, lineHeight: 1, textShadow: "0 4px 18px rgba(0,0,0,0.6)" }}>
                {s < g.t ? 0 : shown < n ? shown : g.display ?? String(g.value)}
              </span>
              <span style={{ color: WHITE, fontWeight: 800, fontSize: 46, textShadow: "0 3px 12px rgba(0,0,0,0.6)" }}>{g.label}</span>
            </div>
            <svg width={z.w} height={z.h} style={{ position: "absolute", inset: 0, overflow: "visible" }}>
              {Array.from({ length: n }).map((_, i) => {
                const t0 = g.t + (spread * i) / n;
                const p = prog(frame, fps, t0, t0 + 0.35, easeBack);
                if (p <= 0) return null;
                const cx = ox + cell * ((i % cols) + 0.5);
                const cy = y0 + HEAD + cell * (Math.floor(i / cols) + 0.5);
                const half = g.value < n && i === n - 1;
                return (
                  <g key={i} transform={`translate(${cx} ${cy}) scale(${((cell * 0.84) / 100) * interpolate(p, [0, 1], [0.6, 1])})`} opacity={Math.min(1, p * 1.5)}>
                    {half ? (
                      <>
                        <defs>
                          <clipPath id={`h${gi}`}>
                            <rect x={-60} y={-60} width={60} height={120} />
                          </clipPath>
                        </defs>
                        <g opacity={0.3}>
                          <Thing icon={g.icon} color={g.color} />
                        </g>
                        <g clipPath={`url(#h${gi})`}>
                          <Thing icon={g.icon} color={g.color} />
                        </g>
                      </>
                    ) : (
                      <Thing icon={g.icon} color={g.color} />
                    )}
                  </g>
                );
              })}
            </svg>
          </React.Fragment>
        );
      })}
      {spec.each ? (
        <div style={{ position: "absolute", left: z.x0, width: W, top: y - 16, textAlign: "center", color: WHITE, fontWeight: 800, fontSize: 38,
          textShadow: "0 3px 12px rgba(0,0,0,0.7)", opacity: prog(frame, fps, spec.groups[0].t + 0.6, spec.groups[0].t + 1.1) }}>
          {spec.each}
        </div>
      ) : null}
      <RealPill pillar={pillar} x={z.x0} y={z.y0 - 60} w={z.w} />
      <RealWords words={words} s={s} frame={frame} fps={fps} x={z.x0} y={z.y0 + 30} w={W} />
    </RealStage>
  );
};
