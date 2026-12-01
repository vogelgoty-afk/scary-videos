# Long scary-story video (every ~1.5 weeks): runbook

Every 1.5 weeks (the task runs on Sundays and Wednesdays and skips when the last one is too recent):
one longer (5–8 min) horizontal scary-story video for Oliver's channel "ScaryStorys".
Same tools and style as the daily Shorts (read DAILY.md once for the details it refers to), but longer,
16:9 and with a proper story arc. Oliver speaks German; reports go to him in German.

## 0. Is it time for a long video?
- Look at `LONG_LOG.md`. If it has a row for today's date (any status, including "in progress"): STOP, no message.
- If the newest row with a YouTube link is less than 10 days old: STOP, no message (not due yet).
  (Runs on Sundays and Wednesdays + this 10-day rule = one long video every 10–11 days, i.e. every 1.5 weeks.)
- Otherwise add `| YYYY-MM-DD | (in progress) | | in progress |` to LONG_LOG.md, commit and push to `videos` at once.
- Use LONG_LOG.md ONLY (never LOG.md: that one belongs to the daily Shorts).

## 1. Setup
Same as DAILY.md step 1 (add_repo push access, clone branch `videos`, pip install gTTS opencv-python-headless).

## 2. Story
- ORIGINAL English story, 800–1100 words (≈ 5–8 min spoken). Different from everything in `stories/`.
- Real arc: hook in the first 2 sentences, build-up with 2–3 escalating creepy moments, a twist at the end.
  First person ("I") works best with the POV shots. Creepy, not gory. No real people, brands or real crimes.
- Split it into 25–40 scenes of 1–3 sentences. Title: 2–5 words.

## 3. Images (16:9!)
- Canva `generate-image` with aspectRatio `LANDSCAPE_16_9`, same style as the Shorts ("Dark cinematic horror
  illustration: ..., cold blue/green tones, fog, eerie, no text"). About 12–20 different images; scenes may reuse
  an image with different effects.
- Full size: in the scratch design `DAHcbqrZ5NA` add a page 1920x1080 (`add_page`), `insert_fill` the image
  (top 0, left 0, width 1920, height 1080), commit, `export-design` png for that page, download with curl.
  (Re-use one landscape page with `update_fill` for each new image to keep the design small.)
- Save every new image as JPG in `assets/images/long-<descriptive-name>.jpg` for later reuse.
- If Canva's quota runs out: reuse images from assets/images (landscape `long-*` first). Portrait images work
  too (they get cropped to the middle); prefer ones where the subject is in the centre.
- Thumbnail later uses the scariest image.

## 4. Voice
- Check `credits_balance_get`. A long video costs about $0.5–1. If the balance is below $2, use gTTS
  (leave "narration"/"words" out) and tell Oliver.
- Split the story into 3–4 parts of ≤ 2000 characters (cut at paragraph ends). For EACH part: one Speko
  `audio_synthesize` call with the same body as DAILY.md (voice `r1qCAOjn2dkP8FqRpaDh`, model `eleven_v4`),
  copy the WAV to /tmp/n1.wav, /tmp/n2.wav, ...; then `audio_transcribe` (word_timestamps true) on its
  download link and save /tmp/w1.json, /tmp/w2.json, ... as `[["word", start_ms, end_ms], ...]`.

## 5. Build
- `stories/YYYY-MM-DD-long-<slug>.json` with `"format": "long"`, `"narration": ["/tmp/n1.wav", ...]`,
  `"words": ["/tmp/w1.json", ...]` (same order) and the scenes (text exactly as narrated).
- Animations as in DAILY.md, but spread out: POV walks, doors (`door_hinge`, `door_behind`), figure, eyes,
  shadow, blackout — about one special animation every 4–6 scenes, the strongest ones at the climax.
  Coordinates are in the image's own pixels (1920x1080 for the 16:9 images).
- `python3 -I scripts/make_video.py stories/YYYY-MM-DD-long-<slug>.json /tmp/YYYY-MM-DD-long-<slug>.mp4`
  (1280x720, 24 fps; can take 20–40 min — run it in the background and wait). Must be < 95 MB.
- Check 8–10 frames spread over the video and the silencedetect check (DAILY.md step 4).
- Thumbnail: `python3 -I scripts/make_thumbnail.py <scariest image> "<Title>" /tmp/YYYY-MM-DD-long-<slug>-thumb.jpg
  --format long --accent "<creepy line, max ~6 words>"`. Look at it.
- In the committed JSON set narration/words to null.

## 6. Push + upload
- Commit the story JSON (+ new images) on `videos`, push.
- Video + thumbnail to the `upload` branch exactly like DAILY.md step 5 (fresh one-commit branch, force-push).
- Zapier YouTube `upload_video` (tool_name `youtube_upload_video`): `video` = raw link, `title` = "<Title> | Scary Story",
  `description` = 2–3 sentence teaser + "New scary Shorts every day, a long story every Sunday. Subscribe if you dare."
  + hashtags `#scarystories #horror #horrorstory #creepy #scary`, `tags` like DAILY.md plus "long scary story",
  `privacy_status` "public", `category_id` "24", `made_for_kids` "false", languages "en".
- Then the thumbnail with `upload_video_thumbnail` (DAILY.md step 6).
- Never upload twice; same retry rules as DAILY.md.

## 7. Log + report
- Replace the in-progress row in LONG_LOG.md with date, title, file, YouTube link (https://www.youtube.com/watch?v=<id>). Push.
- SendUserMessage to Oliver in German: title, link, length, Speko balance, anything that went wrong.
