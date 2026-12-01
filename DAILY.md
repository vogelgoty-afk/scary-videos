# Daily scary-story Short: runbook

Every day: write one new English scary story, make a ~45 s vertical video, push it to this
repo (branch `videos`), and publish it on YouTube around 23:00 Europe/Zurich via Zapier.

Channel owner: Oliver (speaks German, reports go to him in German).

## 0. Already done today? (do this first, before anything else)
- If `LOG.md` already has a row for today's date (any status, including "in progress"): STOP.
  Do not make or upload a video and send no message. (Exception: if the row says "upload failed" and it was
  written more than 2 hours ago, retry only the upload (step 6) of that row's video once.)
- Otherwise claim the day right away: add the row `| YYYY-MM-DD | (in progress) | | in progress |` to LOG.md,
  commit and push to `videos` immediately. Then continue. Replace that row at the end (step 7).

## 1. Setup
- Attach the repo with push access: `add_repo` owner `vogelgoty-afk`, repo `scary-videos`, access `push`.
- Clone the `videos` branch: `git clone --depth 1 -b videos https://github.com/vogelgoty-afk/scary-videos /home/claude/scary-videos`
- `pip install gTTS opencv-python-headless --break-system-packages -q` (numpy/cv2 are needed for the animations)
- Fonts: Poppins must be installed (`fc-list | grep Poppins`). If missing, edit the ASS style font in `scripts/make_video.py` to an installed bold font (e.g. DejaVu Sans).

## 2. Story
- Read the titles in `stories/` and `LOG.md` so the new plot is clearly different (new setting, new twist).
- Write an ORIGINAL story in English: 5 scenes, each 1–2 short sentences (12–25 words), total 40–55 s spoken.
  Strong hook in scene 1, twist in the last line. Creepy, not gory. No real people, brands or real crimes.
- Title: 2–4 words.

## 3. Images (Canva, fallback: library)
- Generate 4–5 images with Canva `generate-image`, aspectRatio `PORTRAIT_9_16`, prompt style:
  "Dark cinematic horror illustration: <scene>, cold blue/green tones, fog, eerie atmosphere, no text".
- Get each image at full size: open the scratch design `DAHcbqrZ5NA` with `read-design` (open_transaction),
  `edit-design` add one page per image (`add_page` 1080x1920), then `insert_fill` the media id on that page
  (top 0, left -2, width 1084, height 1920), commit, then `export-design` png 1080x1920 for those pages and
  download the URLs with curl. (Do NOT use `create-design` with references: it scrambles the images.)
- Check every image by looking at it (no text, no gore, fits the scene).
- Save new images as JPG into `assets/images/<descriptive-name>.jpg` so later days can reuse them.
- If Canva's quota is exhausted: reuse fitting images from `assets/images/` (choose ones not used yesterday).
  Mention this in the report.

## 4. Voice + build
- Check the Speko balance with `credits_balance_get`. If it is below $0.50, or Speko fails, use the free
  fallback: leave "narration"/"words" out of the JSON (gTTS reads it). Tell Oliver in the report.
- Narration: ONE Speko `audio_synthesize` call for the WHOLE story (all scenes joined, so it flows naturally),
  body:
  `{"text": "<full story>", "intent": {"language": "en-US", "optimizeFor": "accuracy"},
    "voice": "r1qCAOjn2dkP8FqRpaDh", "model": "eleven_v4",
    "constraints": {"allowedProviders": {"tts": ["elevenlabs:eleven_v4"]}}}`
  (Oliver's choice "neue Stimme B": voice "Kaan Deniz" + model eleven_v4. Use "..." in the text for dramatic
  pauses.) The tool saves the WAV under /tmp/claude-tool-results/...; copy it to /tmp/narration.wav.
  Render once and keep it (re-rendering changes the delivery and costs credit).
- Word timings: Speko `audio_transcribe` with the download link from that result, `language` "en",
  `word_timestamps` true. Save the words as /tmp/words.json in the form `[["word", start_ms, end_ms], ...]`.
- Write `stories/YYYY-MM-DD-<slug>.json` with `"format": "short"`, `"narration": "/tmp/narration.wav"`,
  `"words": "/tmp/words.json"` and per scene `"text"`, `"image"` and `"fx"` = effects that fit the scene
  (see `scripts/fx.py`): fog, rain, lightning, flicker, shake, grain, vignette, glitch, dust. Always include
  grain,vignette. shake/glitch only for scare moments (usually the last 1–2 scenes). rain/lightning for storms.
  Image paths relative to the JSON (`../assets/images/...`). The scene texts must be exactly the story text.
- Special animations (use in some videos, when the story fits): `door` (a closed door swings open with a creak)
  and `eyes` (glowing eyes appear in the dark doorway with a deep hit). For these, generate the image with a
  closed door seen straight on (e.g. "a closed wooden door at the end of a dark hallway, seen straight on and
  centered"), look at the full-size image, crop around the door to measure it, and add
  `"door": [x1, y1, x2, y2]` (the door leaf only, in the image's 1080x1920 pixels) to that scene, plus
  `door,eyes` in its fx. Example: assets/images/hallway-closed-door.jpg has the door at [440, 735, 612, 1175].
  Check frames before/after the door opens to make sure the leaf moves and nothing else.
- `python3 -I scripts/make_video.py stories/YYYY-MM-DD-<slug>.json /tmp/YYYY-MM-DD-<slug>.mp4`
  (~3–5 min). The script crossfades the scenes and keeps voice and ambience continuous. Must be < 95 MB.
- Check: grab 5–6 frames with ffmpeg and look at them (captions match the voice, right images), and run
  `ffmpeg -i FILE -af silencedetect=n=-45dB:d=0.3 -f null -` : silence only at the very start/end.
  Duration 30–59 s.
- In the committed JSON set "narration" and "words" to null (audio is not stored in git).

## 5. Push
- Commit the story JSON and any new images on branch `videos` (git user `vogelgoty-afk`,
  email `vogelgoty-afk@users.noreply.github.com`), push with `git -c push.negotiate=true push origin videos`.
- Video goes to the branch `upload`, which always holds ONLY the newest video (this is the automatic cleanup,
  so the repo never grows). Build a fresh one-commit branch and force-push it:
  ```
  rm -rf /tmp/up && mkdir /tmp/up && cd /tmp/up && git init -q -b upload
  git remote add origin https://github.com/vogelgoty-afk/scary-videos
  cp /tmp/YYYY-MM-DD-<slug>.mp4 . && git add . && git -c user.name=vogelgoty-afk \
    -c user.email=vogelgoty-afk@users.noreply.github.com commit -q -m "Video YYYY-MM-DD"
  git push --force origin upload
  ```
  Only force-push `upload`, never `videos` or `main`.
- Check the public link returns 200:
  `https://raw.githubusercontent.com/vogelgoty-afk/scary-videos/upload/YYYY-MM-DD-<slug>.mp4`

## 6. Upload (Zapier → YouTube)
- Zapier app `YouTubeV4CLIAPI`, action `upload_video` (tool_name `youtube_upload_video`),
  run with `execute_zapier_write_action`. Params:
  - `video`: the raw link above
  - `title`: "<Title> | Scary Story #shorts"
  - `description`: one-line teaser + "A new short scary story every day. Subscribe if you dare." + hashtags
    `#scarystories #horror #shorts #creepy #horrorstory`
  - `tags`: scary stories, horror, shorts, creepy, horror story, scary story
  - `privacy_status` "public", `category_id` "24", `made_for_kids` "false",
    `default_language` "en", `default_audio_language` "en"
  - (no `publish_at`: Zapier only allows it for YouTube Partner accounts. The task therefore runs in the
    evening, so the video goes live around 23:00 Zurich.)
- The result has `id` and `play_url`; the Shorts link is `https://www.youtube.com/shorts/<id>`.
- Never upload the same video twice. If the upload errors, retry at most twice; if unsure whether a try went
  through, check with Zapier YouTube `find_video` (channel `UCRg7ZyJALEbkuKwyfbC7_GA`) before retrying.
- Fallback if Zapier is unavailable: Windsor.ai `execute_action` connector `youtube`, account `139539`,
  action `upload_video` (`video_url`, `privacy_status` "public"); it was often "rate-limited" in the past.

## 7. Log + report
- Append a line to `LOG.md`: date, title, video file, YouTube URL (or "upload failed: reason"). Commit + push.
- Send Oliver a short German message (SendUserMessage): title, YouTube link, publish time, anything that went wrong.

## Notes
- Cleanup is automatic: `upload` is replaced every day, older videos live on YouTube only.
- Never delete stories, images or anything on `videos`/`main` without asking Oliver.
