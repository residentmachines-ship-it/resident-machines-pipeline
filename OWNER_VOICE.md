# Long videos in the owner's own voice

Switch: `autopilot.long_voice` in Drive `config.yaml`. `OWNER` makes every new long video (RM-L)
wait for the owner's recording; `AI` (or no line) keeps the Kokoro voice. Shorts always use Kokoro.

## Flow
1. Intake puts a new long video in `WAITING_VOICE` (calendar column `voice` = `owner`) and makes
   `autopilot/voice/<ID>/<ID> read aloud` (a Google Doc: the narration only, scene numbers in
   brackets, word count and expected minutes on top).
2. The owner records it (phone is fine, any of m4a, mp3, wav, aac, ogg, opus, flac, webm) and uploads the
   file, or several parts, into that folder. Parts are joined in name order (`part 1`, `part 2`, ...).
3. The hourly autopilot waits until the newest file is 15 minutes old, checks the files (audio type,
   size under 500 MB, at most 9 parts), then sets the row to `COMPLIANCE_PASS` and renders it.
4. The render step `pipeline/narration.py` runs `pipeline/owner_voice.py` in place of Kokoro:
   - cleans the sound (rumble cut, light noise reduction, gentle compression, two-pass -18 LUFS, 48 kHz mono)
   - times every word with faster-whisper `small.en` (MIT) and lines it up with the script words
   - cuts restarts (a phrase said twice keeps the last take), fillers (um, uh) and pauses over 1 s
     (shortened to 0.6 s inside a scene)
   - splits the recording into the script's scenes, so pictures, labels and captions follow the voice
   - writes the same `tts.json` Kokoro writes (captions show the script's spelling) and a
     `voice_report.json` that goes to the preview folder
5. The owner reviews the preview at Gate 3 as usual.

## When the recording can't be used
The step stops with exit code 4 (no retries), the row goes back to `WAITING_VOICE` and `fail_reason`
says why: under 85% of script words found (or under 60% in one scene), over 4% unscripted words,
silence, clipping, a recording under 6 or over 40 minutes, or a video under 8 minutes. The owner
uploads a new take into the same folder and moves the old one to trash, because every audio file in the
folder is joined as one recording.
Uploading a new take after a render re-renders the video.

## No recording
The video waits. It is never rendered with the AI voice unless the owner says so in Claude Duet, which
then writes `autopilot/approvals/<ID>__ai_voice.json`:
`{"id": "RM-L005", "approved_by": "owner", "owner_message_id": "...", "owner_words": "...", "approved_at": "<UTC ISO>"}`
(refused if older than 72 hours). The autopilot answers with `<ID>__ai_voice_result.json`.

## Approvals for a batch rendered in two parts
A batch can have more than one approval file: `<BATCH>__approval.json`, then `<BATCH>__approval-2.json`
and so on, so long videos that render later get their own Gate 3 card.

## Logs
Logs never show script text or the recording; they show counts and durations only.
