#!/usr/bin/env python3
"""Build a scary-story video from a story JSON file.

Usage:
    python3 make_video.py story.json out.mp4

story.json:
{
  "title": "THE LAST BUS",
  "lang": "en",
  "format": "short",                  # "short" = 1080x1920 (Shorts), "long" = 1280x720 @24fps (normal video)
  "narration": "/tmp/narration.wav",  # ONE audio file with the whole story (Speko/ElevenLabs). Optional.
                                      # For long videos a LIST of parts in order: ["/tmp/n1.wav", "/tmp/n2.wav"]
  "words": "/tmp/words.json",         # word timings of that file: [[word, start_ms, end_ms], ...] (Speko
                                      # audio_transcribe with word_timestamps). Optional but recommended.
                                      # With several parts: a list of word files, one per part, same order.
  "scenes": [
    {"text": "One or two spoken sentences.", "image": "path/to/image.jpg",
     "fx": "fog,rain,lightning,grain,vignette",          # optional, see fx.py
     "door": [440, 735, 612, 1175],                      # optional: closed door rectangle (x1,y1,x2,y2) in the
                                                         # image's own 1080x1920 pixels, for fx "door"/"eyes"
     "figure": [600, 1110, 200],                         # optional: feet x,y and height of a silhouette (fx "figure")
     "eyes": [330, 1300, 70],                            # optional: x,y,size of glowing eyes (fx "eyes", no door)
     "pov": [540, 950],                                  # optional: first-person walk towards x,y (fx "pov")
     "door_hinge": "split",                              # optional: "left" (default), "right", "split" (bus/double doors)
     "door_behind": "../assets/images/empty-bus-handprints.jpg"}  # optional: what shows behind the opened door
  ]
}
Paths are relative to the JSON file. Without "narration" the free Google voice (gTTS) reads the story.
Scenes crossfade into each other; the ambience and the voice run without breaks.
"""
import difflib, json, os, re, subprocess, sys, tempfile

HERE = os.path.dirname(os.path.abspath(__file__))
FONT_DIR = "/usr/share/fonts/truetype/google-fonts"
XF = 0.6  # crossfade seconds
AUTO_FX = [
    "fog,dust,flicker,grain,vignette",
    "rain,lightning,fog,grain,vignette",
    "fog,flicker,dust,grain,vignette",
    "shake,flicker,grain,vignette",
    "fog,glitch,flicker,grain,vignette",
]
NUM = {"ten": "10", "one": "1", "two": "2", "three": "3", "four": "4", "five": "5", "six": "6",
       "seven": "7", "eight": "8", "nine": "9", "twenty": "20", "hundred": "100"}


def run(cmd):
    subprocess.run(cmd, check=True)


def dur(path):
    return float(subprocess.check_output(["ffprobe", "-v", "error", "-show_entries", "format=duration",
                                          "-of", "csv=p=0", path]))


def ts(t):
    h = int(t // 3600); m = int(t % 3600 // 60); s = t % 60
    return f"{h}:{m:02d}:{s:05.2f}"


def norm(w):
    w = re.sub(r"[^a-z0-9']", "", w.lower())
    return NUM.get(w, w)


def word_times(story_words, tr, total):
    """Give every story word a (start, end) in seconds, using the transcript where it matches."""
    n = len(story_words)
    times = [None] * n
    if tr:
        a = [norm(w) for w in story_words]
        b = [norm(w[0]) for w in tr]
        sm = difflib.SequenceMatcher(a=a, b=b, autojunk=False)
        for blk in sm.get_matching_blocks():
            for k in range(blk.size):
                t = tr[blk.b + k]
                times[blk.a + k] = (t[1] / 1000, max(t[2], t[1] + 80) / 1000)
    known = [i for i, t in enumerate(times) if t]
    if not known:
        step = total / max(1, n)
        return [(i * step, (i + 1) * step) for i in range(n)]
    for i in range(n):
        if times[i]:
            continue
        prev = max([k for k in known if k < i], default=None)
        nxt = min([k for k in known if k > i], default=None)
        s0 = times[prev][1] if prev is not None else 0.0
        s1 = times[nxt][0] if nxt is not None else total
        lo = prev if prev is not None else -1
        hi = nxt if nxt is not None else n
        st = s0 + (s1 - s0) * (i - lo) / (hi - lo)
        times[i] = (st, st + max(0.15, (s1 - s0) / (hi - lo)))
    return times


def main(story_path, out_path):
    story = json.load(open(story_path))
    base = os.path.dirname(os.path.abspath(story_path))
    rel = lambda p: p if os.path.isabs(p) else os.path.join(base, p)
    scenes = story["scenes"]
    lang = story.get("lang", "en")
    fmt = story.get("format", "short")
    W, H = (1080, 1920) if fmt == "short" else (1280, 720)
    fps = 30 if fmt == "short" else 24
    work = tempfile.mkdtemp(prefix="scary_")
    lead = 0.4  # silence before the first word

    # 1) one continuous narration track
    voice = os.path.join(work, "voice.wav")
    if story.get("narration"):
        parts = story["narration"] if isinstance(story["narration"], list) else [story["narration"]]
        wparts = story.get("words") or []
        wparts = wparts if isinstance(wparts, list) and wparts and isinstance(wparts[0], str) else (
            [story["words"]] if story.get("words") else [])
        joined = os.path.join(work, "joined.wav")
        if len(parts) == 1:
            run(["ffmpeg", "-y", "-v", "error", "-i", rel(parts[0]), "-ar", "44100", "-ac", "1", joined])
        else:
            pause = os.path.join(work, "pause.wav")
            run(["ffmpeg", "-y", "-v", "error", "-f", "lavfi", "-i", "anullsrc=r=44100:cl=mono", "-t", "0.35", pause])
            lst = os.path.join(work, "nlist.txt")
            with open(lst, "w") as f:
                for k, pth in enumerate(parts):
                    norm_p = os.path.join(work, f"np{k}.wav")
                    run(["ffmpeg", "-y", "-v", "error", "-i", rel(pth), "-ar", "44100", "-ac", "1", norm_p])
                    f.write(f"file '{norm_p}'\n" + (f"file '{pause}'\n" if k < len(parts) - 1 else ""))
            run(["ffmpeg", "-y", "-v", "error", "-f", "concat", "-safe", "0", "-i", lst, "-c", "pcm_s16le", joined])
        run(["ffmpeg", "-y", "-v", "error", "-i", joined, "-af",
             f"adelay={int(lead*1000)}|{int(lead*1000)},aecho=0.8:0.4:40:0.08,volume=1.3",
             "-ar", "44100", "-ac", "2", voice])
        tr = None
        if wparts:
            tr, off = [], 0.0
            for k, wp in enumerate(wparts):
                for w in json.load(open(rel(wp))):
                    tr.append([w[0], w[1] + off * 1000, w[2] + off * 1000])
                if k < len(parts) - 1:
                    off += dur(rel(parts[k])) + 0.35
    else:
        from gtts import gTTS
        mp3 = os.path.join(work, "g.mp3")
        gTTS(" ".join(s["text"] for s in scenes), lang=lang, tld="co.uk" if lang == "en" else "com").save(mp3)
        run(["ffmpeg", "-y", "-v", "error", "-i", mp3, "-af",
             f"asetrate=24000*0.88,aresample=44100,adelay={int(lead*1000)}|{int(lead*1000)},"
             "aecho=0.8:0.5:50:0.15,volume=1.6", "-ar", "44100", "-ac", "2", voice])
        tr = None
    vdur = dur(voice)
    total = vdur + 1.8

    words, owner = [], []
    for i, sc in enumerate(scenes):
        for w in sc["text"].split():
            words.append(w); owner.append(i)
    if tr:
        tr = [[w[0], w[1] + lead * 1000, w[2] + lead * 1000] for w in tr]
    times = word_times(words, tr, vdur)

    starts = []
    for i in range(len(scenes)):
        first = owner.index(i)
        starts.append(0.0 if i == 0 else max(0.0, times[first][0] - 0.25))
    ends = starts[1:] + [total]
    durs = [e - s for s, e in zip(starts, ends)]

    # 2) ambience under everything, then mix
    amb = os.path.join(work, "amb.wav")
    run(["ffmpeg", "-y", "-v", "error", "-f", "lavfi", "-i", f"anoisesrc=c=brown:a=0.08:r=44100:d={total+1:.2f}",
         "-f", "lavfi", "-i", f"sine=f=55:r=44100:d={total+1:.2f}", "-filter_complex",
         f"[0]lowpass=f=400[n];[1]volume=0.15,tremolo=f=0.2:d=0.7[s];[n][s]amix=2,afade=t=in:d=1.5,"
         f"afade=t=out:st={max(0, total-2):.2f}:d=2,aformat=channel_layouts=stereo[bg]", "-map", "[bg]", amb])
    mix = os.path.join(work, "mix.wav")
    run(["ffmpeg", "-y", "-v", "error", "-i", voice, "-i", amb, "-filter_complex",
         f"[0]apad=whole_dur={total:.2f}[v];[v][1]amix=inputs=2:duration=first:weights=1 0.45,volume=1.8", mix])

    # 3) animated scenes (fx.py), each a bit longer so they can crossfade
    segs, sfx = [], []
    for i, (sc, d) in enumerate(zip(scenes, durs)):
        fx = sc.get("fx") or AUTO_FX[i % len(AUTO_FX)]
        length = d + (XF if i < len(scenes) - 1 else 0)
        seg = os.path.join(work, f"seg{i}.mp4")
        extra = []
        if sc.get("pov") and "pov" in fx:
            extra += ["--pov", ",".join(str(v) for v in sc["pov"])]
            sfx.append(("steps", starts[i]))
        if sc.get("figure") and "figure" in fx:
            extra += ["--figure", ",".join(str(v) for v in sc["figure"])]
        if sc.get("eyes") and "eyes" in fx and not sc.get("door"):
            extra += ["--eyes", ",".join(str(v) for v in sc["eyes"])]
            sfx.append(("hit", starts[i] + 0.6 * length))
        if "shadow" in fx:
            sfx.append(("hit", starts[i] + 0.45 * length))
        if sc.get("door") and ("door" in fx or "eyes" in fx):
            extra += ["--door", ",".join(str(v) for v in sc["door"]), "--door-start", "0.15", "--door-end", "0.6",
                      "--door-hinge", sc.get("door_hinge", "left")]
            if sc.get("door_behind"):
                extra += ["--door-behind", rel(sc["door_behind"])]
            if "door" in fx:
                sfx.append(("hiss" if sc.get("door_hinge") == "split" else "creak", starts[i] + 0.15 * length))
            if "eyes" in fx:
                sfx.append(("hit", starts[i] + 0.68 * length))
        run([sys.executable, "-I", os.path.join(HERE, "fx.py"), rel(sc["image"]), seg, f"{length:.3f}", fx,
             "--seed", str(i + 1), "--zoom", "in" if i % 2 == 0 else "out", "--size", f"{W}x{H}",
             "--fps", str(fps), *extra])
        segs.append(seg)
    if sfx:
        creak = os.path.join(work, "creak.wav"); hit = os.path.join(work, "hit.wav")
        steps = os.path.join(work, "steps.wav"); hiss = os.path.join(work, "hiss.wav")
        run(["ffmpeg", "-y", "-v", "error", "-f", "lavfi", "-i", "anoisesrc=c=white:a=0.5:d=1.6", "-af",
             "bandpass=f=3500:w=3000,afade=t=in:d=0.05,afade=t=out:st=0.3:d=1.3,volume=1.4", hiss])
        run(["ffmpeg", "-y", "-v", "error", "-f", "lavfi", "-i",
             "aevalsrc='0.8*(random(0)-0.5)*exp(-28*mod(t,0.55))':d=6:s=44100", "-af",
             "lowpass=f=320,highpass=f=40,volume=2.2,afade=t=out:st=5:d=1", steps])
        run(["ffmpeg", "-y", "-v", "error", "-f", "lavfi", "-i",
             "aevalsrc='0.35*sin(2*PI*t*(140+70*sin(2*PI*2.3*t)+25*sin(2*PI*11*t)))*(0.5+0.5*sin(2*PI*17*t))"
             "*(0.6+0.4*random(0))':d=3.6:s=44100", "-af",
             "highpass=f=90,lowpass=f=2500,aecho=0.8:0.6:30:0.3,afade=t=in:d=0.3,afade=t=out:st=3.1:d=0.5", creak])
        run(["ffmpeg", "-y", "-v", "error", "-f", "lavfi", "-i",
             "aevalsrc='0.9*sin(2*PI*45*t)*exp(-2.2*t)+0.3*sin(2*PI*90*t)*exp(-4*t)':d=2.5:s=44100", hit])
        ins, parts = ["-i", mix], []
        for k, (kind, at) in enumerate(sfx):
            ins += ["-i", {"creak": creak, "hit": hit, "steps": steps, "hiss": hiss}[kind]]
            ms = int(at * 1000)
            vol = {"creak": "0.9", "hit": "1.3", "steps": "1.0", "hiss": "0.8"}[kind]
            parts.append(f"[{k+1}]adelay={ms}|{ms},volume={vol},aformat=channel_layouts=stereo[s{k}]")
        mix2 = os.path.join(work, "mix2.wav")
        run(["ffmpeg", "-y", "-v", "error", *ins, "-filter_complex",
             ";".join(parts) + ";[0]" + "".join(f"[s{k}]" for k in range(len(sfx))) +
             f"amix=inputs={len(sfx)+1}:duration=first:normalize=0[out]", "-map", "[out]", mix2])
        mix = mix2
    inputs, chain = [], []
    for s in segs:
        inputs += ["-i", s]
    last = "[0:v]"
    for i in range(1, len(segs)):
        out = f"[x{i}]"
        chain.append(f"{last}[{i}:v]xfade=transition=fade:duration={XF}:offset={starts[i]:.3f}{out}")
        last = out
    chain.append(f"{last}fade=t=in:d=0.5,fade=t=out:st={total-0.8:.2f}:d=0.8,format=yuv420p[vout]")
    slides = os.path.join(work, "slides.mp4")
    run(["ffmpeg", "-y", "-v", "error", *inputs, "-filter_complex", ";".join(chain), "-map", "[vout]",
         "-c:v", "libx264", "-preset", "veryfast", "-crf", "18", "-maxrate", "12000k", "-bufsize", "24000k", slides])

    # 4) captions: up to 3 words at a time, timed to the real words
    cap_size, title_size, title_margin = (82, 92, 260) if fmt == "short" else (46, 64, 60)
    cap_align, cap_margin = (5, 0) if fmt == "short" else (2, 60)
    ass = ["[Script Info]", f"PlayResX: {W}", f"PlayResY: {H}", "", "[V4+ Styles]",
           "Format: Name, Fontname, Fontsize, PrimaryColour, SecondaryColour, OutlineColour, BackColour, Bold, Italic, "
           "Underline, StrikeOut, ScaleX, ScaleY, Spacing, Angle, BorderStyle, Outline, Shadow, Alignment, MarginL, "
           "MarginR, MarginV, Encoding",
           f"Style: Cap,Poppins,{cap_size},&H00FFFFFF,&H00FFFFFF,&H00000000,&H80000000,1,0,0,0,100,100,0,0,1,6,2,{cap_align},80,80,{cap_margin},1",
           f"Style: Title,Poppins,{title_size},&H000000FF,&H00FFFFFF,&H00000000,&H80000000,1,0,0,0,100,100,2,0,1,7,3,8,60,60,{title_margin},1",
           "", "[Events]", "Format: Layer, Start, End, Style, Name, MarginL, MarginR, MarginV, Effect, Text",
           f"Dialogue: 0,{ts(0)},{ts(3.0)},Title,,0,0,0,,{{\\fad(300,400)}}{story['title'].upper()}"]
    j = 0
    while j < len(words):
        k = min(j + 3, len(words))
        for m in range(j, k):
            if words[m].endswith((".", "!", "?", ":")):
                k = m + 1; break
        st = times[j][0]
        en = times[k][0] if k < len(words) else times[-1][1] + 0.4
        if k < len(words):
            en = min(en, times[k - 1][1] + 0.6)
        ass.append(f"Dialogue: 1,{ts(st)},{ts(max(en, st + 0.25))},Cap,,0,0,0,,{' '.join(words[j:k]).upper()}")
        j = k
    cap = os.path.join(work, "cap.ass")
    open(cap, "w").write("\n".join(ass) + "\n")

    # 5) final render (bitrate capped: Shorts < ~30 MB, long videos < 95 MB for GitHub)
    vq = (["-crf", "23", "-maxrate", "4000k", "-bufsize", "8000k"] if fmt == "short"
          else ["-crf", "26", "-maxrate", "1200k", "-bufsize", "2400k"])
    run(["ffmpeg", "-y", "-v", "error", "-i", slides, "-i", mix, "-vf", f"subtitles={cap}:fontsdir={FONT_DIR}",
         "-c:v", "libx264", "-preset", "veryfast", *vq, "-c:a", "aac", "-b:a", "160k", "-shortest",
         "-movflags", "+faststart", out_path])
    print(f"done: {out_path} ({dur(out_path):.1f}s, {os.path.getsize(out_path)/1e6:.1f} MB)")


if __name__ == "__main__":
    main(sys.argv[1], sys.argv[2])
