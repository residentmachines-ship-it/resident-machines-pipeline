import React from "react";
import { interpolate, useCurrentFrame, useVideoConfig } from "remotion";
import { useZone } from "../../lib";
import type { KitProps } from "../../SceneRouter";
import { CORAL, Glass, MINT, Photo, RealPill, RealStage, RealStyle, RealWords, WHITE, easeBack, prog } from "./lib";

// Realistic wrong way, then right way: the scene's real picture with two frosted glass cards; the
// wrong one is crossed out when the right one arrives.
export type RealWrongRightSpec = {
  image?: string;
  wrong: { text: string; t: number };
  right: { text: string; t: number };
  dur: number;
  words?: { text: string; t: number }[];
  beats?: number[];
  style?: RealStyle;
};

export const RealWrongRightScene: React.FC<KitProps<RealWrongRightSpec>> = ({ layout, pillar, seed, spec }) => {
  const frame = useCurrentFrame();
  const { fps } = useVideoConfig();
  const z = useZone();
  const s = frame / fps;
  const st = spec.style;
  const pw = prog(frame, fps, spec.wrong.t, spec.wrong.t + 0.45, easeBack);
  const pr = prog(frame, fps, spec.right.t, spec.right.t + 0.45, easeBack);
  const cross = prog(frame, fps, spec.right.t, spec.right.t + 0.5);
  const W = z.x1 - z.x0;
  const y1 = layout === "B" ? z.y0 + 300 : z.y1 - 470;
  const card = (txt: string, ok: boolean, p: number, y: number, dim: number) => (
    <div style={{ position: "absolute", left: z.x0, top: y, width: W, opacity: p * (1 - 0.45 * dim), translate: `0px ${interpolate(p, [0, 1], [30, 0])}px` }}>
      <Glass edge={ok ? MINT : CORAL} style={{ display: "flex", alignItems: "center", gap: 24, padding: "22px 26px" }}>
        <div style={{ flex: "0 0 auto", width: 84, height: 84, borderRadius: "50%", background: ok ? MINT : CORAL, color: WHITE, fontWeight: 800,
          fontSize: 54, display: "flex", alignItems: "center", justifyContent: "center", boxShadow: "0 6px 18px rgba(0,0,0,0.35)" }}>
          {ok ? "✓" : "✗"}
        </div>
        <div style={{ fontWeight: 800, fontSize: 46, lineHeight: 1.12, textDecorationLine: !ok && cross > 0.5 ? "line-through" : "none",
          textDecorationColor: CORAL, textDecorationThickness: 7 }}>
          {txt}
        </div>
      </Glass>
    </div>
  );
  return (
    <RealStage transition={st?.transition} s={s}>
      {spec.image ? <Photo src={spec.image} s={s} dur={spec.dur} move={st?.camera ?? "push_in"} grade={st?.grade} seed={seed} beats={spec.beats} dim={0.12} />
        : <div style={{ position: "absolute", inset: 0, background: "#1a2233" }} />}
      {card(spec.wrong.text, false, pw, y1, cross)}
      {card(spec.right.text, true, pr, y1 + 220, 0)}
      <RealPill pillar={pillar} x={z.x0} y={z.y0 - 60} w={z.w} />
      <RealWords words={spec.words ?? []} s={s} frame={frame} fps={fps} x={z.x0} y={z.y0 + 30} w={W} />
    </RealStage>
  );
};
