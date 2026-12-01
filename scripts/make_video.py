#!/usr/bin/env python3
"""Build a vertical (1080x1920) scary-story Short from a story JSON file.

Usage:
    python3 make_video.py story.json out.mp4

story.json:
{
  "title": "THE LAST BUS",
  "lang": "en",
  "scenes": [
    {"text": "One or two spoken sentences.", "image": "path/to/image.jpg"},
    ...
  ]
}

Needs: ffmpeg (with libass), gTTS (pip install gTTS), Poppins font installed.
Narration: Google TTS, pitched down with a light echo. Background: generated drone.
Captions: 3-word chunks, centred, white with black outline. Title in red for 3 s.
"""
import json, os, subprocess, sys, tempfile

FPS = 30
W, H = 1080, 1920
FONT_DIR = "/usr/share/fonts/truetype/google-fonts"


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
    scenes = story["scenes"]
    lang = story.get("lang", "en")
    tld = "co.uk" if lang == "en" else "com"
    work = tempfile.mkdtemp(prefix="scary_")

    from gtts import gTTS

    # 1) narration per scene
    durs = []
    for i, sc in enumerate(scenes):
        mp3 = os.path.join(work, f"a{i}.mp3")
        wav = os.path.join(work, f"v{i}.wav")
        gTTS(sc["text"], lang=lang, tld=tld).save(mp3)
        run(["ffmpeg", "-y", "-v", "error", "-i", mp3, "-af",
             "asetrate=24000*0.86,aresample=44100,atempo=1.05,aecho=0.8:0.6:60:0.25,volume=1.6",
             "-ar", "44100", "-ac", "2", wav])
        durs.append(dur(wav) + 0.6)
    durs[-1] += 1.5
    total = sum(durs)

    sil = os.path.join(work, "s.wav")
    run(["ffmpeg", "-y", "-v", "error", "-f", "lavfi", "-i", "anullsrc=r=44100:cl=stereo", "-t", "0.6", sil])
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
         f"afade=t=out:st={total-2:.2f}:d=3,aformat=channel_layouts=stereo[bg]", "-map", "[bg]", amb])
    mix = os.path.join(work, "mix.wav")
    run(["ffmpeg", "-y", "-v", "error", "-i", voice, "-i", amb, "-filter_complex",
         "[0]apad=pad_dur=1.5[v];[v][1]amix=inputs=2:duration=first:weights=1 0.6,volume=1.8", mix])

    # 3) picture segments with slow zoom
    segs = []
    for i, (sc, d) in enumerate(zip(scenes, durs)):
        img = sc["image"] if os.path.isabs(sc["image"]) else os.path.join(base, sc["image"])
        n = int(d * FPS) + 1
        if i == len(scenes) - 1:
            z = (f"zoompan=z='1.1+0.2*on/{n}':x='iw/2-(iw/zoom/2)':y='ih/2-(ih/zoom/2)':d={n}:s={W}x{H}:fps={FPS},"
                 "eq=brightness=-0.06:saturation=0.7")
        elif i % 2 == 0:
            z = f"zoompan=z='1+0.12*on/{n}':x='iw/2-(iw/zoom/2)':y='ih/2-(ih/zoom/2)':d={n}:s={W}x{H}:fps={FPS}"
        else:
            z = f"zoompan=z='1.12-0.12*on/{n}':x='iw/2-(iw/zoom/2)':y='ih/2-(ih/zoom/2)':d={n}:s={W}x{H}:fps={FPS}"
        seg = os.path.join(work, f"seg{i}.mp4")
        run(["ffmpeg", "-y", "-v", "error", "-loop", "1", "-i", img, "-vf",
             f"scale={W*2}:{H*2}:force_original_aspect_ratio=increase,crop={W*2}:{H*2},{z},"
             f"fade=t=in:d=0.4,fade=t=out:st={d-0.4:.2f}:d=0.4,format=yuv420p",
             "-t", f"{d:.3f}", "-r", str(FPS), seg])
        segs.append(seg)
    with open(os.path.join(work, "vlist.txt"), "w") as f:
        for s in segs:
            f.write(f"file '{s}'\n")
    slides = os.path.join(work, "slides.mp4")
    run(["ffmpeg", "-y", "-v", "error", "-f", "concat", "-safe", "0", "-i",
         os.path.join(work, "vlist.txt"), "-c", "copy", slides])

    # 4) captions
    ass = ["[Script Info]", f"PlayResX: {W}", f"PlayResY: {H}", "", "[V4+ Styles]",
           "Format: Name, Fontname, Fontsize, PrimaryColour, SecondaryColour, OutlineColour, BackColour, Bold, Italic, "
           "Underline, StrikeOut, ScaleX, ScaleY, Spacing, Angle, BorderStyle, Outline, Shadow, Alignment, MarginL, "
           "MarginR, MarginV, Encoding",
           "Style: Cap,Poppins,82,&H00FFFFFF,&H00FFFFFF,&H00000000,&H80000000,1,0,0,0,100,100,0,0,1,6,2,5,80,80,0,1",
           "Style: Title,Poppins,92,&H000000FF,&H00FFFFFF,&H00000000,&H80000000,1,0,0,0,100,100,2,0,1,7,3,8,60,60,260,1",
           "", "[Events]", "Format: Layer, Start, End, Style, Name, MarginL, MarginR, MarginV, Effect, Text",
           f"Dialogue: 0,{ts(0)},{ts(3.0)},Title,,0,0,0,,{{\\fad(300,400)}}{story['title'].upper()}"]
    t = 0.0
    for i, sc in enumerate(scenes):
        speak = durs[i] - 0.6 - (1.5 if i == len(scenes) - 1 else 0)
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

    # 5) final render
    run(["ffmpeg", "-y", "-v", "error", "-i", slides, "-i", mix, "-vf", f"subtitles={cap}:fontsdir={FONT_DIR}",
         "-c:v", "libx264", "-preset", "veryfast", "-crf", "21", "-c:a", "aac", "-b:a", "160k", "-shortest",
         "-movflags", "+faststart", out_path])
    print(f"done: {out_path} ({dur(out_path):.1f}s)")


if __name__ == "__main__":
    main(sys.argv[1], sys.argv[2])
