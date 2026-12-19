import React from "react";
import { interpolate, useCurrentFrame, useVideoConfig } from "remotion";
import { AMBER, Background, Header, ICE, INK, MINT, PIPE, Pt, WHITE, col, easeBack, pathD, pointAt, polyLen, prog, useZone } from "../lib";
import type { KitProps } from "../SceneRouter";

// A loop or chain of parts joined by pipes with moving dots (heat, refrigerant, water, current).
// Same data as a `type: diagram` scene; parts pop in when named and pulse, links fill when cued.
// Layout A: boxes. Layout B: round nodes with the name under them.
export type CycleSpec = {
  title?: string;
  title_t?: number;
  parts: { name: string; at: Pt; hot?: boolean; cold?: boolean; shape?: "box" | "circle"; t: number }[];
  links: { from: string; to: string; color?: string; via?: Pt[]; t: number }[];
};

export const CycleScene: React.FC<KitProps<CycleSpec>> = ({ layout, pillar, spec }) => {
  const frame = useCurrentFrame();
  const { fps } = useVideoConfig();
  const z = useZone();
  const s = frame / fps;
  const P = (p: Pt): Pt => [p[0] * z.w, p[1] * z.h];
  const byName = Object.fromEntries(spec.parts.map((p) => [p.name, p]));
  const boxW = z.w * 0.3;
  const boxH = z.w * 0.1;
  const nodeR = z.w * 0.065;

  return (
    <Background>
      <Header pillar={pillar} title={spec.title} t={spec.title_t ?? 0.1} frame={frame} fps={fps} />
      <svg width={z.w} height={z.h} style={{ position: "absolute", inset: 0 }}>
        {spec.links.map((l, i) => {
          const a = byName[l.from];
          const b = byName[l.to];
          if (!a || !b) return null;
          const pts: Pt[] = [P(a.at), ...(l.via ?? []).map(P), P(b.at)];
          const len = polyLen(pts);
          const draw = prog(frame, fps, l.t, l.t + 0.7);
          const c = col(l.color, MINT);
          const dots = Math.max(3, Math.round(len / 70));
          return (
            <g key={i}>
              <path d={pathD(pts)} fill="none" stroke={PIPE} strokeWidth={14} strokeLinecap="round" strokeLinejoin="round"
                strokeDasharray={len} strokeDashoffset={len * (1 - prog(frame, fps, Math.min(a.t, b.t), Math.min(a.t, b.t) + 0.6))} />
              <path d={pathD(pts)} fill="none" stroke={c} strokeWidth={6} strokeLinecap="round" strokeLinejoin="round" opacity={0.55}
                strokeDasharray={len} strokeDashoffset={len * (1 - draw)} />
              {draw > 0.98
                ? Array.from({ length: dots }, (_, k) => {
                    const d = ((k / dots) * len + (s - l.t) * 180) % len;
                    const [x, y] = pointAt(pts, d);
                    return <circle key={k} cx={x} cy={y} r={9} fill={c} />;
                  })
                : null}
            </g>
          );
        })}
      </svg>
      {spec.parts.map((p, i) => {
        const [x, y] = P(p.at);
        const pop = prog(frame, fps, p.t, p.t + 0.5, easeBack);
        const pulse = 1 + 0.06 * Math.max(0, Math.sin(((frame / fps - p.t) * Math.PI) / 0.6)) * interpolate(frame / fps - p.t, [0, 1.2], [1, 0], { extrapolateLeft: "clamp", extrapolateRight: "clamp" });
        const edge = p.hot ? AMBER : p.cold ? ICE : WHITE;
        const round = layout === "B" || p.shape === "circle";
        if (round) {
          return (
            <div key={i} style={{ position: "absolute", left: x, top: y, translate: "-50% -50%", opacity: pop, scale: pop * pulse, textAlign: "center" }}>
              <div style={{ width: nodeR * 2, height: nodeR * 2, borderRadius: "50%", border: `7px solid ${edge}`, background: INK, margin: "0 auto",
                boxShadow: "none" }} />
              <div style={{ position: "absolute", left: "50%", top: nodeR * 2 + 10, translate: "-50% 0", whiteSpace: "nowrap", color: WHITE,
                fontWeight: 700, fontSize: z.w * 0.032, background: "rgba(14,23,38,0.85)", padding: "4px 12px", borderRadius: 10 }}>
                {p.name}
              </div>
            </div>
          );
        }
        return (
          <div key={i} style={{ position: "absolute", left: x, top: y, width: boxW, height: boxH, translate: "-50% -50%", opacity: pop, scale: pop * pulse,
            border: `6px solid ${edge}`, borderRadius: 18, background: INK, color: WHITE, fontWeight: 700, fontSize: z.w * 0.034,
            display: "flex", alignItems: "center", justifyContent: "center", textAlign: "center", lineHeight: 1.1 }}>
            {p.name}
          </div>
        );
      })}
    </Background>
  );
};
