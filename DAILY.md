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
- Story animations: put 1–2 of these into EVERY video, on the moments where the story needs them
  (coordinates are in the image's own 1080x1920 pixels; look at the full-size image and crop to measure):
  - `door` (+ optional `eyes`): a closed door swings open with a creak, eyes glow in the dark doorway.
    Needs `"door": [x1, y1, x2, y2]` = the closed door leaf. Generate the image with the door seen straight on.
    Example: assets/images/hallway-closed-door.jpg -> [440, 735, 612, 1175].
  - `figure`: a dark human silhouette slowly appears. Needs `"figure": [feet_x, feet_y, height]`, standing on
    the ground in a dark/foggy part of the image, sized for its distance. Can combine with `eyes` on its head.
    Example: assets/images/forest-road-night.jpg -> [600, 1110, 200].
  - `eyes`: glowing red eyes open in the dark. Needs `"eyes": [x, y, size]` in a DARK spot (they don't show on
    bright areas). Example: assets/images/empty-bus-handprints.jpg -> [330, 1300, 70].
  - `shadow`: a dark shape rushes across the frame (no coordinates). Good for "something moved".
  - `blackout`: the light flickers and dies at the end of the scene (no coordinates). Good last scene.
  - `breath`: the picture slowly pulses (no coordinates). Subtle unease.
  - `pov`: FIRST-PERSON walk towards a point (head bob, sway, footsteps). Needs `"pov": [x, y]` = where you walk
    to (a door, the end of a hallway). Oliver likes POV: use it in most videos, e.g. walk up to a door, the door
    opens (`door` in the same scene), then the next scene is the room behind it, again with `pov`.
  - Double/bus/glass doors: `"door_hinge": "split"` (folding doors open to both sides, pneumatic hiss) and
    `"door_behind": "../assets/images/<room>.jpg"` = what you see behind the opened door (normally the image of
    the NEXT scene, so walking in feels continuous). Example: assets/images/bus-doors-closed.jpg ->
    `"door": [192, 120, 893, 1560], "door_hinge": "split", "door_behind": "../assets/images/empty-bus-handprints.jpg",
    "pov": [545, 900]`, fx `door,pov,rain,fog,grain,vignette`.
  Sound effects (creak, deep hit) are added automatically for door/eyes/shadow.
  Always check frames at the moment of the animation: the effect must be visible and look intentional.
- `python3 -I scripts/make_video.py stories/YYYY-MM-DD-<slug>.json /tmp/YYYY-MM-DD-<slug>.mp4`
  (~3–5 min). The script crossfades the scenes and keeps voice and ambience continuous. Must be < 95 MB.
- Check: grab 5–6 frames with ffmpeg and look at them (captions match the voice, right images), and run
  `ffmpeg -i FILE -af silencedetect=n=-45dB:d=0.3 -f null -` : silence only at the very start/end.
  Duration 30–59 s.
- In the committed JSON set "narration" and "words" to null (audio is not stored in git).
- Thumbnail: `python3 -I scripts/make_thumbnail.py <scariest scene image> "<Title>" /tmp/YYYY-MM-DD-<slug>-thumb.jpg
  --format short --accent "<short creepy line from the story, max ~6 words>"`. Look at it: title readable,
  face/scary detail visible. Put it into the `upload` branch together with the video (step 5).

## 5. Push
- Commit the story JSON and any new images on branch `videos` (git user `vogelgoty-afk`,
  email `vogelgoty-afk@users.noreply.github.com`), push with `git -c push.negotiate=true push origin videos`.
- Video goes to the branch `upload`, which always holds ONLY the newest video (this is the automatic cleanup,
  so the repo never grows). Build a fresh one-commit branch and force-push it:
  ```
  rm -rf /tmp/up && mkdir /tmp/up && cd /tmp/up && git init -q -b upload
  git remote add origin https://github.com/vogelgoty-afk/scary-videos
  cp /tmp/YYYY-MM-DD-<slug>.mp4 /tmp/YYYY-MM-DD-<slug>-thumb.jpg . && git add . && git -c user.name=vogelgoty-afk \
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
  - `title`, `description`, `tags`: see the SEO section at the end of this file
  - `privacy_status` "public", `category_id` "24", `made_for_kids` "false",
    `default_language` "en", `default_audio_language` "en"
  - (no `publish_at`: Zapier only allows it for YouTube Partner accounts. The task therefore runs in the
    evening, so the video goes live around 23:00 Zurich.)
- The result has `id` and `play_url`; the Shorts link is `https://www.youtube.com/shorts/<id>`.
- Then set the thumbnail: Zapier `upload_video_thumbnail` (tool_name `youtube_update_video_thumbnail`),
  params `video_id` = the new id, `thumbnail` =
  `https://raw.githubusercontent.com/vogelgoty-afk/scary-videos/upload/YYYY-MM-DD-<slug>-thumb.jpg`.
  If it fails, mention it in the report (the video stays online anyway).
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

## SEO: title, description, hashtags, tags (used by step 6 / WEEKLY step 6)
Goal: be found in search and in the Shorts feed. Better hashtags, not more (YouTube ignores ALL hashtags when there
are more than 60, and only ~3 show above the title).
- Title (max ~60 chars before " #shorts"): a curiosity hook + a search word, e.g.
  "I Got On The Last Bus… It Stopped Running 10 Years Ago" / "Never Open The Door After 3AM". Then " #shorts"
  (long videos: " | Scary Story" instead). No ALL CAPS titles, no clickbait the story doesn't deliver.
- Description:
  1. First line = the hook sentence again with 1–2 search words (scary story, horror story, creepy, ghost …).
  2. Second line: "A new scary story every night at 11 PM (CET). Subscribe if you dare 👻"
  3. Last line: 6–8 hashtags, in this order (the first 3 are the ones that show above the title):
     `#scarystories #horrorstory #shorts` (long video: `#scarystories #horrorstory #creepy`)
     + 3–5 that fit THIS story, picked from: #creepy #scary #horror #ghoststory #paranormal #creepypasta
     #haunted #nightmare #urbanlegend #liminalspace #pov #horrorshorts #storytime #scarytiktok-style words are
     NOT allowed (other platforms). Only hashtags that really match the video (misleading ones break YouTube rules).
- Tags field (`tags`, not visible, helps search): 15–25 keywords, total < 450 characters, e.g.
  scary stories, horror stories, scary story, horror story, creepy stories, scary stories to tell in the dark,
  ghost story, short horror story, horror shorts, creepy, paranormal, pov horror, animated horror story,
  + 4–6 story-specific ones (e.g. "last bus", "haunted bus", "night bus horror").
- Never use real people, brands or other channels' names in title/hashtags/tags.
