import React from "react";
import { interpolate, useCurrentFrame, useVideoConfig } from "remotion";
import { useZone } from "../../lib";
import type { KitProps } from "../../SceneRouter";
import { Glass, Photo, RealPill, RealStage, RealStyle, RealWords, WHITE, easeBack, prog } from "./lib";

// Realistic, comparison topics only: two real pictures side by side, a "VS" badge, a label and
// 0 to 3 short facts under each side as they are said.
type Side = { image: string; label: string; t: number; lines?: { text: string; t: number }[] };
export type PhotoVsSpec = { left: Side; right: Side; vs_t: number; dur: number; words?: { text: string; t: number }[]; beats?: number[]; style?: RealStyle };

export const PhotoVsScene: React.FC<KitProps<PhotoVsSpec>> = ({ pillar, seed, spec }) => {
  const frame = useCurrentFrame();
  const { fps, width: w, height: h } = useVideoConfig();
  const z = useZone();
  const s = frame / fps;
  const st = spec.style;
  const half = w / 2;
  const vs = prog(frame, fps, spec.vs_t, spec.vs_t + 0.45, easeBack);
  const side = (sd: Side, x: number, key: string) => {
    const p = prog(frame, fps, sd.t, sd.t + 0.4, easeBack);
    const cx = x + half / 2 - (x === 0 ? -20 : 70);
    return (
      <React.Fragment key={key}>
        <div style={{ position: "absolute", left: cx - 190, width: 380, top: 820, textAlign: "center", opacity: p,
          scale: interpolate(p, [0, 1], [0.8, 1]) }}>
          <Glass style={{ display: "inline-block", padding: "10px 30px", fontWeight: 800, fontSize: 60 }}>{sd.label}</Glass>
        </div>
        {(sd.lines ?? []).map((ln, i) => {
          const q = prog(frame, fps, ln.t, ln.t + 0.35, easeBack);
          if (q <= 0) return null;
          return (
            <div key={i} style={{ position: "absolute", left: cx - 200, width: 400, top: 960 + i * 92, textAlign: "center", opacity: q,
              translate: `0px ${interpolate(q, [0, 1], [20, 0])}px` }}>
              <Glass style={{ display: "inline-block", padding: "8px 18px", fontWeight: 800, fontSize: 40 }}>{ln.text}</Glass>
            </div>
          );
        })}
      </React.Fragment>
    );
  };
  return (
    <RealStage transition={st?.transition} s={s}>
      <Photo src={spec.left.image} s={s} dur={spec.dur} move="push_in" grade={st?.grade} seed={`${seed}:L`} beats={spec.beats} w={half} h={h} x={0} />
      <Photo src={spec.right.image} s={s} dur={spec.dur} move="push_in" grade={st?.grade} seed={`${seed}:R`} beats={spec.beats} w={half} h={h} x={half} />
      <div style={{ position: "absolute", left: half - 4, top: 0, width: 8, height: h, background: WHITE, opacity: 0.85,
        boxShadow: "0 0 24px rgba(255,255,255,0.6)" }} />
      {side(spec.left, 0, "L")}
      {side(spec.right, half, "R")}
      {vs > 0 ? (
        <div style={{ position: "absolute", left: half - 100, top: 560, width: 200, height: 200, borderRadius: "50%",
          background: "radial-gradient(circle at 35% 30%, #3a4a66, #0e1726 70%)", border: `6px solid ${WHITE}`, color: WHITE, fontWeight: 800,
          fontSize: 88, display: "flex", alignItems: "center", justifyContent: "center", boxShadow: "0 12px 40px rgba(0,0,0,0.5)",
          scale: interpolate(vs, [0, 1], [0.3, 1]) }}>
          VS
        </div>
      ) : null}
      <RealPill pillar={pillar} x={z.x0} y={z.y0 - 60} w={z.w} />
      <RealWords words={spec.words ?? []} s={s} frame={frame} fps={fps} x={z.x0} y={z.y0 + 30} w={z.x1 - z.x0} />
    </RealStage>
  );
};
