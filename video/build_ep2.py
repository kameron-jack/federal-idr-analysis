"""Render the hybrid cut (video/ep2/episode.html): animated explainer + live dashboard walkthrough.
1080x1350, 30 fps, music bed and UI sound, captions burned in. Numbers come from outputs/results.json.

  python video/build_hybrid.py               full render: MP4 with sound, SRT, cover
  python video/build_hybrid.py --stills      one still per caption (+ explainer midpoints) -> video/hybrid/stills/
  python video/build_hybrid.py --at=3,12.5   stills at given times
  python video/build_hybrid.py --resound     rebuild sound, captions and cover on the last picture render
"""
import json
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent / "kit"))
sys.path.insert(0, str(Path(__file__).resolve().parent))
import audio  # noqa: E402
import render  # noqa: E402
from build_motion import caption_spans, frame_at, plain, ts  # noqa: E402

ROOT = Path(__file__).resolve().parents[1]
OUT = ROOT / "content" / "personal" / "video"
STILLS = ROOT / "video" / "ep2" / "stills"
W, H, FPS = 1080, 1350, 30
HOOK = 0   # length of the opening hook in video/ep2/episode.js (OFF)
PAGE, NAME = "video/ep2/episode.html", "linkedin_ep2"


def data():
    R = json.load(open(ROOT / "outputs" / "results.json", encoding="utf-8"))
    S = json.load(open(ROOT / "content" / "config.json", encoding="utf-8"))
    return dict(R, author=S["author"], role=S["role"], credential=S.get("credential", ""), series=S.get("series", ""))


def write_srt(spans, total):
    srt = "\n".join(f"{i}\n{ts(s['a'] + .1)} --> {ts(s['b'] - .05)}\n{s['text']}\n" for i, s in enumerate(spans, 1))
    (OUT / f"{NAME}.srt").write_text(srt, encoding="utf-8")
    json.dump(spans, open(OUT / f"{NAME}_timeline.json", "w", encoding="utf-8"), indent=1, ensure_ascii=False)


def main():
    OUT.mkdir(parents=True, exist_ok=True)
    D = data()
    at = next((a.split("=", 1)[1] for a in sys.argv if a.startswith("--at=")), None)
    if "--stills" in sys.argv or at:
        STILLS.mkdir(parents=True, exist_ok=True)
        if at:
            times = [float(v) for v in at.split(",")]
        else:
            [f.unlink() for f in STILLS.glob("at_*.png")]
            caps = render.render(ROOT, PAGE, STILLS / "probe.mp4", W, H, FPS, data=D, at=[0.2])["captions"]
            times = sorted({round(c["t"] + 1.4, 1) for c in caps if plain(c["html"])} | {0.6, 1.6, 3.4, 6.4, 9.8, 12.6, 15.4, 18.9, 19.7, 20.8, 23.4, 26.0, 29.0, 32.6, 36.8, 40.0, 43.0, 46.2, 50.5})
        r = render.render(ROOT, PAGE, STILLS / "stills.mp4", W, H, FPS, data=D, at=times)
        print("stills:", len(times), "in", r["seconds"], "s")
        return
    tmp, cache = ROOT / "video" / f"_{NAME}_video.mp4", ROOT / "video" / f"_{NAME}_render.json"
    if "--resound" in sys.argv and tmp.exists() and cache.exists():
        r = json.load(open(cache, encoding="utf-8"))
    else:
        r = render.render(ROOT, PAGE, tmp, W, H, FPS, data=D)
        json.dump(r, open(cache, "w", encoding="utf-8"))
    total = r["total"]
    spans = caption_spans(r["captions"], total)
    sections, last = [(0, "Intro")], None
    for c in r["captions"]:
        if c["eb"] != last:
            sections.append((c["t"], c["eb"]))
            last = c["eb"]
    end_at = next((c["t"] for c in r["captions"] if not plain(c["html"])), None)
    wav = ROOT / "video" / f"_{NAME}_score.wav"
    print("sound:", audio.render(total, sections, r["cues"], wav, end_at=end_at, drums_from=7.2 + HOOK))
    mp4 = OUT / f"{NAME}.mp4"
    render.mux(tmp, wav, mp4)
    wav.unlink()
    frame_at(mp4, 25.6 + HOOK, OUT / f"{NAME}_cover.png")
    write_srt(spans, total)
    print(f"wrote {mp4.relative_to(ROOT)}: {total:.1f} s, rendered in {r['seconds']} s")


if __name__ == "__main__":
    main()
