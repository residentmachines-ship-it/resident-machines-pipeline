// render.mjs JOB.json - renders every kit scene listed in JOB.json (written by pipeline/remotion_scenes.py).
// JOB.json: {"public_dir": "...", "scenes": [{"out": "...mp4", "props": {...}}]}
// Bundles once, then renders each scene with the Chrome Headless Shell that `npx remotion browser ensure`
// installed. Prints scene ids and timings only. A scene that fails is reported and skipped; the
// pipeline then draws that scene the classic way.
import { bundle } from "@remotion/bundler";
import { renderMedia, selectComposition } from "@remotion/renderer";
import fs from "node:fs";
import path from "node:path";
import { fileURLToPath } from "node:url";

const here = path.dirname(fileURLToPath(import.meta.url));
const job = JSON.parse(fs.readFileSync(process.argv[2], "utf8"));
const t0 = Date.now();
const serveUrl = await bundle({ entryPoint: path.join(here, "src", "index.ts"), publicDir: job.public_dir });
console.log(`remotion: bundled in ${((Date.now() - t0) / 1000).toFixed(1)} s`);
const results = [];
for (const sc of job.scenes) {
  const t = Date.now();
  try {
    const composition = await selectComposition({ serveUrl, id: "Scene", inputProps: sc.props });
    await renderMedia({
      composition,
      serveUrl,
      codec: "h264",
      crf: 12,
      colorSpace: "bt709",
      outputLocation: sc.out,
      inputProps: sc.props,
      logLevel: "error",
    });
    results.push({ out: sc.out, ok: true, seconds: (Date.now() - t) / 1000 });
    console.log(`remotion: ${path.basename(sc.out)} ${sc.props.kind}/${sc.props.layout} ${sc.props.frames} frames in ${((Date.now() - t) / 1000).toFixed(1)} s`);
  } catch (e) {
    results.push({ out: sc.out, ok: false, error: String(e && e.message ? e.message : e).slice(0, 300) });
    console.log(`remotion: ${path.basename(sc.out)} failed`);
  }
}
fs.writeFileSync(process.argv[3] || path.join(path.dirname(process.argv[2]), "results.json"), JSON.stringify(results, null, 1));
