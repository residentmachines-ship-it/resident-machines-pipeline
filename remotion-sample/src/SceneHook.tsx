import React from "react";
import { interpolate, random, useCurrentFrame, useVideoConfig } from "remotion";
import { AMBER, Background, clamp, ICE, PIPE, WHITE, prog } from "./lib";

// Scene 1 of RM-S001, the hook (4.37 s). The live version is a still card:
// "20°F / Heat from freezing air?". Here it moves from the first frame:
// frost drifts, the big 20°F pops in, a thermometer falls to 20°F, and heat arrows still flow into the house.
// No word cues are used, so timings are spread evenly over the scene.

const yOfF = (f: number) => 1000 - ((f + 20) * 520) / 100; // -20°F..80°F scale

const Flakes: React.FC<{ s: number }> = ({ s }) => (
  <g>
    {Array.from({ length: 26 }, (_, i) => {
      const x = random(`fx${i}`) * 1080;
      const sp = 60 + random(`fs${i}`) * 90;
      const y = ((random(`fy${i}`) * 1250 + s * sp) % 1250) - 40;
      const r = 3 + random(`fr${i}`) * 5;
      return <circle key={i} cx={x + Math.sin(s * 1.3 + i) * 14} cy={y} r={r} fill={ICE} opacity={0.35} />;
    })}
  </g>
);

export const SceneHook: React.FC = () => {
  const frame = useCurrentFrame();
  const { fps } = useVideoConfig();
  const s = frame / fps;

  const drop = interpolate(s, [0, 1.6], [70, 20], { ...clamp, easing: (t) => 1 - (1 - t) ** 3 });
  const numIn = prog(frame, fps, 0.0, 0.5);
  const qIn = prog(frame, fps, 1.4, 2.0);
  const house = prog(frame, fps, 0.5, 1.3);
  const heat = prog(frame, fps, 2.2, 2.9);
  const push = interpolate(s, [0, 4.37], [1, 1.06], clamp);
  const cold = drop < 32;

  return (
    <Background>
      <div style={{ position: "absolute", inset: 0, scale: push }}>
        <svg width={1080} height={1200} style={{ position: "absolute", left: 0, top: 0 }}>
          <Flakes s={s} />
          {/* thermometer */}
          <rect x={150} y={440} width={56} height={560} rx={28} fill="none" stroke={PIPE} strokeWidth={6} />
          <rect x={164} y={yOfF(drop)} width={28} height={1040 - yOfF(drop)} rx={14} fill={cold ? ICE : AMBER} />
          <circle cx={178} cy={1050} r={48} fill="none" stroke={PIPE} strokeWidth={6} />
          <circle cx={178} cy={1050} r={36} fill={cold ? ICE : AMBER} />
          <line x1={210} x2={240} y1={yOfF(32)} y2={yOfF(32)} stroke={WHITE} strokeWidth={4} opacity={0.6} />
          <text x={250} y={yOfF(32) + 10} fill={WHITE} opacity={0.6} fontSize={28} fontWeight={700} fontFamily="Inter">
            Freezing
          </text>

          {/* house outline */}
          <g opacity={house}>
            <path
              d="M560 1040 L560 720 L760 560 L960 720 L960 1040 Z"
              fill="rgba(255,181,71,0.10)"
              stroke={WHITE}
              strokeWidth={6}
              strokeLinejoin="round"
              strokeDasharray={1800}
              strokeDashoffset={1800 * (1 - house)}
            />
          </g>
          {/* heat pulled in from the cold air */}
          {[0, 1, 2].map((k) => {
            const t = (s * 0.9 + k / 3) % 1;
            const x = interpolate(t, [0, 1], [330, 700]);
            return (
              <g key={k} opacity={heat * interpolate(t, [0, 0.15, 0.85, 1], [0, 1, 1, 0])}>
                <path d={`M${x} ${880 + k * 50} h70 m-22 -18 l22 18 l-22 18`} fill="none" stroke={AMBER} strokeWidth={8} strokeLinecap="round" strokeLinejoin="round" />
              </g>
            );
          })}
        </svg>

        <div
          style={{
            position: "absolute",
            top: 170,
            width: 1080,
            textAlign: "center",
            color: AMBER,
            fontWeight: 800,
            fontSize: 190,
            lineHeight: 1,
            opacity: numIn,
            scale: interpolate(numIn, [0, 1], [1.15, 1]),
          }}
        >
          20°F
        </div>
        <div
          style={{
            position: "absolute",
            top: 390,
            width: 1080,
            textAlign: "center",
            color: WHITE,
            fontWeight: 800,
            fontSize: 64,
            opacity: qIn,
            translate: `0px ${interpolate(qIn, [0, 1], [20, 0])}px`,
          }}
        >
          Heat from freezing air?
        </div>
      </div>
    </Background>
  );
};
