import { Composition } from "remotion";
import { SceneBoil } from "./SceneBoil";
import { SceneLoop } from "./SceneLoop";
import { SceneCop } from "./SceneCop";
import { SceneHook } from "./SceneHook";

// Frame counts match the scene lengths in the live RM-S001 render (30 fps).
export const RemotionRoot: React.FC = () => {
  const common = { fps: 30, width: 1080, height: 1920 } as const;
  return (
    <>
      <Composition id="S001-Hook" component={SceneHook} durationInFrames={131} {...common} />
      <Composition id="S001-Boil" component={SceneBoil} durationInFrames={183} {...common} />
      <Composition id="S001-Loop" component={SceneLoop} durationInFrames={173} {...common} />
      <Composition id="S001-Cop" component={SceneCop} durationInFrames={211} {...common} />
    </>
  );
};
