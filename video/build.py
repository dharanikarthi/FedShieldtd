"""Build the narrated FedShield explainer video.

    python video/build.py            # needs: the app running on 127.0.0.1:8000, ffmpeg, edge-tts, playwright + Edge

1. narration: one clip per segment (Microsoft neural voice via edge-tts)
2. music: a soft ambient pad generated here (no downloaded audio)
3. picture: one continuous browser recording; film scenes (video/film.html) and live app footage,
   each held for the length of its narration
4. mix: narration at its segment's start time + music at low volume -> video/FedShield_explainer.mp4
"""
import asyncio
import json
import subprocess
import time
import urllib.request
import wave
from pathlib import Path

import numpy as np

HERE = Path(__file__).resolve().parent
OUT = HERE / "out"
BASE = "http://127.0.0.1:8000"
VOICE = "en-IN-NeerjaNeural"
GAP = 1.1          # seconds of picture after each narration line
SR = 44100


def dur(p):
    return float(subprocess.check_output(["ffprobe", "-v", "error", "-show_entries", "format=duration", "-of", "csv=p=0", str(p)]))


async def tts(segs):
    import edge_tts
    for s in segs:
        p = OUT / f"{s['id']}.mp3"
        if not p.exists():
            await edge_tts.Communicate(s["text"], VOICE, rate="-4%").save(str(p))
        s["audio"], s["dur"] = str(p), dur(p)


def music(seconds, path):
    """Slow pad: Am - F - C - G, 6 s per chord, soft attack, gentle high shimmer."""
    t = np.arange(int(seconds * SR)) / SR
    chords = [[220.0, 261.63, 329.63], [174.61, 220.0, 261.63], [261.63, 329.63, 392.0], [196.0, 246.94, 293.66]]
    out = np.zeros_like(t)
    seg = 6.0
    for k in range(int(seconds // seg) + 1):
        a, b = int(k * seg * SR), int(min((k + 1) * seg + 1.5, seconds) * SR)
        if a >= len(t):
            break
        tt = t[a:b] - k * seg
        env = np.minimum(1, tt / 1.8) * np.minimum(1, np.maximum(0, (seg + 1.5 - tt) / 1.8))
        for f in chords[k % 4]:
            for det in (0.997, 1.003):
                out[a:b] += env * 0.06 * np.sin(2 * np.pi * f * det * tt) + env * 0.012 * np.sin(2 * np.pi * 2 * f * det * tt)
        out[a:b] += env * 0.015 * np.sin(2 * np.pi * chords[k % 4][0] / 2 * tt)
    shimmer = 0.006 * np.sin(2 * np.pi * 880 * t) * (0.5 + 0.5 * np.sin(2 * np.pi * 0.25 * t))
    out = out + shimmer
    fade = np.minimum(1, np.minimum(t / 3, (seconds - t) / 4))
    out = (out * fade) / (np.abs(out).max() + 1e-9) * 0.5
    stereo = np.stack([out, np.roll(out, 400)], 1)
    with wave.open(str(path), "wb") as w:
        w.setnchannels(2); w.setsampwidth(2); w.setframerate(SR)
        w.writeframes((stereo * 32767).astype("<i2").tobytes())


def _try(fn):
    try:
        fn()
    except Exception as e:                          # a missed click must not abort the whole recording
        print("  (skipped an action:", type(e).__name__, ")")


def record(segs):
    from playwright.sync_api import sync_playwright
    req = urllib.request.Request(f"{BASE}/api/login", data=json.dumps({"username": "bank_c", "password": "fedshield"}).encode(),
                                 headers={"content-type": "application/json"})
    sess = json.loads(urllib.request.urlopen(req).read())
    film = (HERE / "film.html").as_uri()
    with sync_playwright() as p:
        b = p.chromium.launch(channel="msedge", headless=True)
        ctx = b.new_context(viewport={"width": 1600, "height": 900}, record_video_dir=str(OUT), record_video_size={"width": 1600, "height": 900})
        pg = ctx.new_page()
        t_video = time.monotonic()                     # the recording starts with the page
        pg.goto(BASE + "/")
        pg.evaluate("s => localStorage.setItem('fedshield.session', JSON.stringify(s))", sess)
        pg.goto(f"{BASE}/alerts"); pg.wait_for_timeout(3000)    # warm the app caches before filming
        for s in segs:
            if s["kind"] == "film":
                pg.goto(f"{film}?s={s['id']}#{s['id']}")
            else:
                pg.goto(BASE + s["path"]); pg.wait_for_timeout(600)
            s["start"] = time.monotonic() - t_video
            hold = s["dur"] + GAP
            t0 = time.monotonic()
            if s["id"] == "sim":
                _try(lambda: pg.get_by_role("button", name="Launch scam").click(timeout=8000))
            elif s["id"] == "triage":
                _try(lambda: pg.locator("text=missed alone").first.click(timeout=8000))
                pg.wait_for_timeout(5500)
                _try(lambda: pg.get_by_role("tab", name="Money flow").click(timeout=8000)); pg.wait_for_timeout(4500)
                _try(lambda: pg.get_by_role("tab", name="Why").click(timeout=8000)); pg.wait_for_timeout(3500)
                _try(lambda: pg.get_by_role("button", name="Hold outbound debits (lien)").click(timeout=8000))
            elif s["id"] == "impact":
                pg.wait_for_timeout(5000)
                _try(lambda: pg.locator("main nav[aria-label=Sections] button").nth(4).click(timeout=8000))
            elif s["id"] == "onboard":
                _try(lambda: pg.get_by_role("button", name="▶ Run onboarding").click(timeout=8000))
            left = hold - (time.monotonic() - t0)
            if left > 0:
                pg.wait_for_timeout(int(left * 1000))
        total = time.monotonic() - t_video
        vid = pg.video.path()
        ctx.close(); b.close()
    return vid, total


def main():
    OUT.mkdir(exist_ok=True)
    segs = json.loads((HERE / "script.json").read_text(encoding="utf-8"))
    asyncio.run(tts(segs))
    print("narration:", round(sum(s["dur"] for s in segs), 1), "s")
    vid, total = record(segs)
    music(total + 1, OUT / "music.wav")
    lead = segs[0]["start"] - 0.4                  # cut the login warm-up at the start
    inputs = ["-ss", f"{lead:.2f}", "-i", vid, "-i", str(OUT / "music.wav")]
    filt, labels = [], []
    for i, s in enumerate(segs):
        inputs += ["-i", s["audio"]]
        ms = int(max(0, (s["start"] - lead + 0.35)) * 1000)
        filt.append(f"[{i + 2}:a]adelay={ms}|{ms},volume=1.25[n{i}]")
        labels.append(f"[n{i}]")
    filt.append(f"[1:a]atrim=start={lead:.2f},asetpts=PTS-STARTPTS,volume=0.16[m]")
    filt.append(f"{''.join(labels)}[m]amix=inputs={len(segs) + 1}:normalize=0:duration=longest[a]")
    final = HERE / "FedShield_explainer.mp4"
    cmd = ["ffmpeg", "-y", "-loglevel", "error", *inputs, "-filter_complex", ";".join(filt), "-map", "0:v", "-map", "[a]",
           "-c:v", "libx264", "-preset", "medium", "-crf", "24", "-pix_fmt", "yuv420p", "-r", "25",
           "-c:a", "aac", "-b:a", "160k", "-shortest", "-movflags", "+faststart", str(final)]
    subprocess.run(cmd, check=True)
    print("video:", final, round(dur(final), 1), "s", round(final.stat().st_size / 1e6, 1), "MB")


if __name__ == "__main__":
    main()
