# Resident Machines pipeline

Renders approved scripts into videos and publishes approved videos, for free, on GitHub Actions.
Everything here follows the Autonomous Media CEO manual (Sections 4, 6, 7, 9, 10, 11).

## Workflows
- `render.yml` (run by hand): fetch script, Kokoro-82M voice, captions, FLUX.1-schnell images and brand
  cards, cleared music, FFmpeg assembly, QC, preview to `Drive/.../previews/<ID>/`, calendar `RENDERED`.
  Test mode renders `examples/TEST-*.md` to Drive only.
- `publish.yml` (cron 10:30, 15:15, 16:15 UTC; manual runs are dry runs): posts `APPROVED` rows once.
- `insights.yml` (cron 02:00 UTC, or by hand; read only): stats and comments of published videos to the
  `insights` and `channel_daily` tabs and `Drive/.../insights/latest.json` for the weekly review.
  See `IMPROVEMENT_LOOP.md`.
- `playlists.yml` (cron 21:15 UTC, or by hand; manual runs are dry runs): makes the four series playlists in
  `playlists.yaml` once, then adds each video to its playlist after it goes public. Never removes anything.
- `voice_selftest.yml` (run by hand, no secrets): checks the owner-voice step end to end with the real
  Whisper model on a made-up recording of `examples/TEST-LONG-001.md`.

## Pipeline scripts (`pipeline/`)
| Script | Does |
|---|---|
| insights.py | read-only stats, retention, reach and comments from YouTube, Facebook and Instagram |
| guard.py | kill switch, COMPLIANCE_PASS / APPROVED checks, adds missing calendar columns |
| fetch_item.py | copies the script from Drive (or examples/ for TEST- ids) |
| narration.py | picks the voice step: the owner's recording for long videos marked `voice: owner`, Kokoro otherwise |
| tts.py | Kokoro-82M voice per scene with word timings |
| owner_voice.py | the owner's recording: cleans it, cuts restarts and long pauses, times every word with Whisper small.en, splits it into scenes (see `OWNER_VOICE.md`) |
| captions.py | ASS (burned, current word amber) and SRT captions |
| models.py + models.lock | downloads the open image model files, checks sha256 once pinned |
| images.py | FLUX.1-schnell 4-bit through stable-diffusion.cpp, Pillow brand cards, sting, source card, thumbnail |
| music.py | picks a track listed in sources.csv; Facebook/Instagram only get music cleared off YouTube |
| remotion_scenes.py | `renderer: mixed` only: draws scenes that have a `remotion:` block with the Remotion kit in `remotion/` (Shorts; classic picture on any problem) |
| assemble.py | FFmpeg: Ken Burns, burned captions, ducked music, two-pass -14 LUFS, H.264/AAC |
| qc.py | format, length, loudness and true-peak checks |
| metadata.py | builds the exact title, description and captions saved as metadata.json |
| upload_preview.py | Drive preview folder + calendar RENDERED |
| publish.py | YouTube (private + publishAt), Facebook Reels (scheduled), Instagram Reels (at the slot); AI label always on |
| ai_label_fix.py | one-off (`ai_label_fix.yml`, by hand): turns the YouTube AI label on for videos already uploaded |
| playlists.py | creates the series playlists and adds public videos to them (script `playlist:` field, else keywords) |
| meta_token_health.py | Page token validity, expiry and permissions |
| mark_failed.py | FAILED status with the failed step; interrupted uploads never retry |
| cleanup_release_assets.py | deletes temporary ig-tmp-* releases |

## Remotion kit (`remotion/`, off by default)
- Six scene types (number, bars, thermo, cycle, steps, reveal), two layouts each, rendered by Remotion
  (Free License: an individual, commercial use and automated renders allowed; a company of more than 3
  people would need a paid licence) on the same free runner, with Chrome Headless Shell from `npx remotion browser ensure`.
- Switch: `renderer: classic` (default) or `renderer: mixed` in config.yaml. Test runs: render.yml with
  test mode and `remotion_test` ticked, for TEST- items only.
- Steps 5b to 5d of render.yml never fail a render: any problem leaves the scene with its classic picture.

## Secrets (GitHub Secrets only; never in files, logs, chat or Drive)
YT_CLIENT_ID, YT_CLIENT_SECRET, YT_REFRESH_TOKEN, META_PAGE_TOKEN, FB_PAGE_ID, IG_USER_ID,
GDRIVE_CLIENT_ID, GDRIVE_CLIENT_SECRET, GDRIVE_REFRESH_TOKEN, optional HF_TOKEN,
YT_PLAYLIST_REFRESH_TOKEN (playlists only: same client and channel as YT_REFRESH_TOKEN, made in OAuth
Playground with the one scope `https://www.googleapis.com/auth/youtube.force-ssl`).
Variables: PIPELINE_STATUS, CALENDAR_SHEET_ID, CONFIG_FILE_ID, DRIVE_ROOT_ID.

## Public-repo rules
- Logs show IDs, steps and numbers only. Never add `print()` of script text, prompts or tokens.
- No media is ever committed or uploaded as an Actions artifact; previews live in Drive.
- Actions are pinned to commit SHAs. Settings > Actions: require approval for all outside collaborators.
- Kill switch: set the variable PIPELINE_STATUS to PAUSED, or pipeline_status in config.yaml.

## Offline checks
`python -m unittest discover -s tests` (no network): approval, kill switch and never-post-twice logic.
