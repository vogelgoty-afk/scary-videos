# Daily scary-story Short: runbook

Every day: write one new English scary story, make a ~45 s vertical video, push it to this
repo (branch `videos`), and schedule it on YouTube for 23:00 Europe/Zurich via Windsor.ai.

Channel owner: Oliver (speaks German, reports go to him in German).

## 0. Already done today?
- If `LOG.md` already has a row for today's date: do NOT make a new video.
  - If that row has a YouTube URL: stop and send no message.
  - If it says pending/failed: retry only the upload (step 6) for that row's video file with the same rules,
    update the row, push, and report.

## 1. Setup
- Attach the repo with push access: `add_repo` owner `vogelgoty-afk`, repo `scary-videos`, access `push`.
- Clone the `videos` branch: `git clone --depth 1 -b videos https://github.com/vogelgoty-afk/scary-videos /home/claude/scary-videos`
- `pip install gTTS --break-system-packages -q`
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

## 4. Build
- Write `stories/YYYY-MM-DD-<slug>.json` (format: see `scripts/make_video.py` docstring; image paths relative to the JSON).
- `python3 -I scripts/make_video.py stories/YYYY-MM-DD-<slug>.json /tmp/YYYY-MM-DD-<slug>.mp4`
  (the mp4 is NOT committed to the `videos` branch)
- Check: grab 4–5 frames with ffmpeg and look at them (captions readable, right images). Duration 30–59 s.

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

## 6. Upload (Windsor.ai for Social Media)
- `execute_action` connector `youtube`, account `139539`, action `upload_video`, params:
  - `video_url`: the raw link above
  - `title`: "<Title> | Scary Story #shorts"
  - `description`: one-line teaser + "A new short scary story every day. Subscribe if you dare." + hashtags
    `#scarystories #horror #shorts #creepy #horrorstory`
  - `tags`: scary stories, horror, shorts, creepy, horror story, scary story
  - `category_id` "24", `made_for_kids` false
  - `privacy_status` "private" and `publish_at` = today 23:00 Zurich time with offset
    (+01:00 from late Oct to late Mar, +02:00 in summer), e.g. `2026-12-02T23:00:00+01:00`
- If YouTube is "rate-limited": wait ~70 s and retry, at most 3 tries in total. Never upload the same video twice:
  if unsure whether an earlier try went through, stop and report.

## 7. Log + report
- Append a line to `LOG.md`: date, title, video file, YouTube URL (or "upload failed: reason"). Commit + push.
- Send Oliver a short German message (SendUserMessage): title, YouTube link, publish time, anything that went wrong.

## Notes
- Cleanup is automatic: `upload` is replaced every day, older videos live on YouTube only.
- Never delete stories, images or anything on `videos`/`main` without asking Oliver.
