import React from "react";
import { CalculateMetadataFunction, Composition } from "remotion";
import { SceneProps, SceneRouter } from "./SceneRouter";

// One composition renders any kit scene; pipeline/remotion_scenes.py passes the props.
const calc: CalculateMetadataFunction<SceneProps> = ({ props }) => ({
  durationInFrames: Math.max(1, Math.round(props.frames)),
  fps: 30,
  width: props.width,
  height: props.height,
});

const demo: SceneProps = {
  kind: "number",
  layout: "A",
  width: 1080,
  height: 1920,
  frames: 150,
  seed: "demo",
  pillar: "60-Second Machine",
  spec: { title: "Heat per unit of electricity", value: "3.7", count: { from: 0, to: 3.7, decimals: 1 }, t: 0.3, title_t: 0.1 },
};

export const RemotionRoot: React.FC = () => (
  <Composition id="Scene" component={SceneRouter} defaultProps={demo} calculateMetadata={calc} durationInFrames={150} fps={30} width={1080} height={1920} />
);
