#!/usr/bin/env python3
"""Build a scary-story video from a story JSON file.

Usage:
    python3 make_video.py story.json out.mp4

story.json:
{
  "title": "THE LAST BUS",
  "lang": "en",
  "format": "short",            # "short" = 1080x1920 (Shorts), "long" = 1920x1080 (normal video)
  "voice_fx": "light",          # "light" for a real AI voice (Speko/ElevenLabs), "heavy" for gTTS fallback
  "scenes": [
    {
      "text": "One or two spoken sentences.",
      "image": "path/to/image.jpg",
      "audio": "path/to/scene.wav",        # optional: narration made beforehand (Speko). Missing -> gTTS
      "fx": "fog,rain,lightning,grain,vignette"  # optional, see fx.py. Missing -> automatic choice
    }
  ]
}
Paths are relative to the JSON file.

Needs: ffmpeg (with libass), numpy, opencv-python, gTTS (only for the fallback), Poppins font.
"""
import json, os, subprocess, sys, tempfile

HERE = os.path.dirname(os.path.abspath(__file__))
FONT_DIR = "/usr/share/fonts/truetype/google-fonts"
AUTO_FX = [
    "fog,dust,flicker,grain,vignette",
    "rain,lightning,fog,grain,vignette",
    "fog,flicker,dust,grain,vignette",
    "shake,flicker,grain,vignette",
    "fog,glitch,flicker,grain,vignette",
]


def run(cmd):
    subprocess.run(cmd, check=True)


def dur(path):
    out = subprocess.check_output(["ffprobe", "-v", "error", "-show_entries", "format=duration",
                                   "-of", "csv=p=0", path])
    return float(out)


def ts(t):
    h = int(t // 3600); m = int(t % 3600 // 60); s = t % 60
    return f"{h}:{m:02d}:{s:05.2f}"


def main(story_path, out_path):
    story = json.load(open(story_path))
    base = os.path.dirname(os.path.abspath(story_path))
    rel = lambda p: p if os.path.isabs(p) else os.path.join(base, p)
    scenes = story["scenes"]
    lang = story.get("lang", "en")
    fmt = story.get("format", "short")
    W, H = (1080, 1920) if fmt == "short" else (1920, 1080)
    voice_fx = story.get("voice_fx", "light")
    work = tempfile.mkdtemp(prefix="scary_")
    gap = 0.6

    # 1) narration per scene
    if voice_fx == "light":
        af = "aecho=0.8:0.5:50:0.15,lowpass=f=9000,volume=1.4"
    else:
        af = "asetrate=24000*0.86,aresample=44100,atempo=1.05,aecho=0.8:0.6:60:0.25,volume=1.6"
    durs = []
    for i, sc in enumerate(scenes):
        wav = os.path.join(work, f"v{i}.wav")
        if sc.get("audio"):
            src = rel(sc["audio"])
        else:
            from gtts import gTTS
            src = os.path.join(work, f"a{i}.mp3")
            gTTS(sc["text"], lang=lang, tld="co.uk" if lang == "en" else "com").save(src)
            af_i = "asetrate=24000*0.86,aresample=44100,atempo=1.05,aecho=0.8:0.6:60:0.25,volume=1.6"
        run(["ffmpeg", "-y", "-v", "error", "-i", src, "-af", af if sc.get("audio") else af_i,
             "-ar", "44100", "-ac", "2", wav])
        durs.append(dur(wav) + gap)
    durs[-1] += 1.5
    total = sum(durs)

    sil = os.path.join(work, "s.wav")
    run(["ffmpeg", "-y", "-v", "error", "-f", "lavfi", "-i", "anullsrc=r=44100:cl=stereo", "-t", str(gap), sil])
    with open(os.path.join(work, "alist.txt"), "w") as f:
        for i in range(len(scenes)):
            f.write(f"file 'v{i}.wav'\nfile 's.wav'\n")
    voice = os.path.join(work, "voice.wav")
    run(["ffmpeg", "-y", "-v", "error", "-f", "concat", "-safe", "0", "-i",
         os.path.join(work, "alist.txt"), "-c", "pcm_s16le", voice])

    # 2) ambience drone + mix
    amb = os.path.join(work, "amb.wav")
    run(["ffmpeg", "-y", "-v", "error", "-f", "lavfi", "-i", f"anoisesrc=c=brown:a=0.08:r=44100:d={total+1:.2f}",
         "-f", "lavfi", "-i", f"sine=f=55:r=44100:d={total+1:.2f}", "-filter_complex",
         f"[0]lowpass=f=400[n];[1]volume=0.15,tremolo=f=0.2:d=0.7[s];[n][s]amix=2,afade=t=in:d=2,"
         f"afade=t=out:st={max(0, total-2):.2f}:d=3,aformat=channel_layouts=stereo[bg]", "-map", "[bg]", amb])
    mix = os.path.join(work, "mix.wav")
    run(["ffmpeg", "-y", "-v", "error", "-i", voice, "-i", amb, "-filter_complex",
         "[0]apad=pad_dur=1.5[v];[v][1]amix=inputs=2:duration=first:weights=1 0.5,volume=1.8", mix])

    # 3) animated picture segments (fx.py)
    segs = []
    for i, (sc, d) in enumerate(zip(scenes, durs)):
        fx = sc.get("fx") or AUTO_FX[i % len(AUTO_FX)]
        raw = os.path.join(work, f"raw{i}.mp4")
        run([sys.executable, "-I", os.path.join(HERE, "fx.py"), rel(sc["image"]), raw, f"{d:.3f}", fx,
             "--seed", str(i + 1), "--zoom", "in" if i % 2 == 0 else "out", "--size", f"{W}x{H}"])
        seg = os.path.join(work, f"seg{i}.mp4")
        run(["ffmpeg", "-y", "-v", "error", "-i", raw, "-vf",
             f"fade=t=in:d=0.4,fade=t=out:st={max(0, d-0.4):.2f}:d=0.4,format=yuv420p",
             "-c:v", "libx264", "-preset", "veryfast", "-crf", "18", "-maxrate", "12000k", "-bufsize", "24000k", seg])
        segs.append(seg)
    with open(os.path.join(work, "vlist.txt"), "w") as f:
        for s in segs:
            f.write(f"file '{s}'\n")
    slides = os.path.join(work, "slides.mp4")
    run(["ffmpeg", "-y", "-v", "error", "-f", "concat", "-safe", "0", "-i",
         os.path.join(work, "vlist.txt"), "-c", "copy", slides])

    # 4) captions
    cap_size, title_size, title_margin = (82, 92, 260) if fmt == "short" else (64, 80, 90)
    cap_align = 5 if fmt == "short" else 2
    cap_margin = 0 if fmt == "short" else 110
    ass = ["[Script Info]", f"PlayResX: {W}", f"PlayResY: {H}", "", "[V4+ Styles]",
           "Format: Name, Fontname, Fontsize, PrimaryColour, SecondaryColour, OutlineColour, BackColour, Bold, Italic, "
           "Underline, StrikeOut, ScaleX, ScaleY, Spacing, Angle, BorderStyle, Outline, Shadow, Alignment, MarginL, "
           "MarginR, MarginV, Encoding",
           f"Style: Cap,Poppins,{cap_size},&H00FFFFFF,&H00FFFFFF,&H00000000,&H80000000,1,0,0,0,100,100,0,0,1,6,2,{cap_align},80,80,{cap_margin},1",
           f"Style: Title,Poppins,{title_size},&H000000FF,&H00FFFFFF,&H00000000,&H80000000,1,0,0,0,100,100,2,0,1,7,3,8,60,60,{title_margin},1",
           "", "[Events]", "Format: Layer, Start, End, Style, Name, MarginL, MarginR, MarginV, Effect, Text",
           f"Dialogue: 0,{ts(0)},{ts(3.0)},Title,,0,0,0,,{{\\fad(300,400)}}{story['title'].upper()}"]
    t = 0.0
    for i, sc in enumerate(scenes):
        speak = durs[i] - gap - (1.5 if i == len(scenes) - 1 else 0)
        words = sc["text"].split()
        chunks = [" ".join(words[j:j + 3]) for j in range(0, len(words), 3)]
        tot = sum(len(c) for c in chunks)
        ct = t
        for c in chunks:
            cd = speak * len(c) / tot
            ass.append(f"Dialogue: 1,{ts(ct)},{ts(ct + cd)},Cap,,0,0,0,,{c.upper()}")
            ct += cd
        t += durs[i]
    cap = os.path.join(work, "cap.ass")
    open(cap, "w").write("\n".join(ass) + "\n")

    # 5) final render (long videos at lower bitrate so the file stays < 95 MB for GitHub)
    vq = (["-crf", "23", "-maxrate", "4000k", "-bufsize", "8000k"] if fmt == "short"
          else ["-crf", "26", "-maxrate", "1500k", "-bufsize", "3000k"])
    run(["ffmpeg", "-y", "-v", "error", "-i", slides, "-i", mix, "-vf", f"subtitles={cap}:fontsdir={FONT_DIR}",
         "-c:v", "libx264", "-preset", "veryfast", *vq, "-c:a", "aac", "-b:a", "160k", "-shortest",
         "-movflags", "+faststart", out_path])
    print(f"done: {out_path} ({dur(out_path):.1f}s, {os.path.getsize(out_path)/1e6:.1f} MB)")


if __name__ == "__main__":
    main(sys.argv[1], sys.argv[2])
