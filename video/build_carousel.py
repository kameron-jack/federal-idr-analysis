"""Build the LinkedIn carousel (PDF document post, 1080x1350 slides) in the house style.

Every number is read from outputs/results.json. Visuals are frames cut from the rendered video
(content/personal/video/linkedin_ep2.mp4), so the carousel always matches the film.

  python video/build_carousel.py     -> content/personal/carousel/ep2_carousel.pdf (+ one PNG per slide)
"""
import json
import subprocess
from pathlib import Path

import imageio_ffmpeg
from PIL import Image
from playwright.sync_api import sync_playwright

ROOT = Path(__file__).resolve().parents[1]
OUT = ROOT / "content" / "personal" / "carousel"
MP4 = ROOT / "content" / "personal" / "video" / "linkedin_ep2.mp4"
R = json.load(open(ROOT / "outputs" / "results.json", encoding="utf-8"))["results"]
CFG = json.load(open(ROOT / "content" / "config.json", encoding="utf-8"))
d = lambda k: str(R[k]["display"])
n0 = lambda v: f"{round(v):,}"

# (video time, crop top, crop bottom) for each visual
SHOTS = {"dispute": (6.2, 440, 1260), "wins": (10.4, 480, 1280), "join": (19.9, 390, 1290), "match": (26.2, 390, 1290),
         "waffle": (33.4, 400, 1290), "offers": (37.0, 390, 1290), "lookup": (46.4, 390, 1290)}


def shots():
    ff = imageio_ffmpeg.get_ffmpeg_exe()
    for name, (t, y0, y1) in SHOTS.items():
        raw = OUT / f"_raw_{name}.png"
        subprocess.run([ff, "-y", "-loglevel", "error", "-ss", str(t), "-i", str(MP4), "-frames:v", "1", str(raw)], check=True)
        Image.open(raw).crop((0, y0, 1080, y1)).save(OUT / f"shot_{name}.png")
        raw.unlink()


def slides():
    BC = R["Q04"]["extra"]["by_cat"]
    X, J = R["X02"]["extra"], R["J01"]["extra"]
    reasons = ["The 90-day cooling-off period isn't over", "A state law or All-Payer Model applies instead"]
    return [
        dict(cls="cover", eb="Healthcare analytics project",
             h=f"Providers win <em>{d('CTX_85')}</em> of surprise-billing disputes.",
             s=f"I rebuilt CMS's number from {R['F01']['extra']['spoken']} public claim lines, then looked at eligibility, offers and outcomes by service.",
             stats=[(d("CTX_85"), "CMS's headline", "decided disputes only", "#4F46E5"), (d("E03"), "Every closed dispute", f"incl. the {d('E02')} ruled ineligible", "#B45309")],
             foot="Swipe →"),
        dict(eb="How federal IDR works", h="Two offers. One arbiter. <em>No middle ground.</em>",
             s="When a provider and a health plan can't agree on an out-of-network bill, each makes an offer and an independent arbiter picks one.",
             img="dispute"),
        dict(eb="The headline", h=f"The provider's offer wins <em>{d('CTX_85')}</em> of the time",
             s=f"CMS · {n0(R['CTX_PD']['extra']['h2_2025'])} decisions, Jul–Dec 2025. Disputes filed rose {R['CTX_VOL']['extra']['growth_pct']}% in six months.",
             img="wins"),
        dict(eb="The method", h=f"I rebuilt it from <em>{d('F01')}</em> raw claim lines",
             s=f"Two public CMS files, joined on service code: {n0(J['rows_in'])} rows in, {n0(J['rows_out'])} out. Nothing dropped.",
             img="join"),
        dict(eb="The check", h=f"My result: <em>{R['F03']['value']:.1f}%</em>. CMS: {d('F04')}.",
             s=f"{d('F02')} decisions, rebuilt independently from the raw files. Same answer.", img="match"),
        dict(eb="Findings", h=f"<em class='w'>{d('E02')}</em> of closed disputes never reached a decision",
             s=f"They were ruled ineligible first. Counting every closed dispute, the provider side won {d('E03')}.",
             img="waffle"),
        dict(eb="Findings", h=f"Winning offers: <em>{BC[0]['median'] / 100:.1f}×</em> to <em>{BC[-1]['median'] / 100:.1f}×</em> the plan's rate",
             s=f"Median winning offer ÷ the QPA, by service type. From {BC[0]['cat'].lower()} to {BC[-1]['cat'].lower()}: one overall number won't fit your practice.",
             img="offers"),
        dict(eb="What to do", h="Before you file, check <em>eligibility</em>",
             s=f"Then look up your own service and state. Emergency care in {X['state']}: {d('X02')} of {n0(X['n'])} past decisions went to the provider side.",
             rows=reasons, img="lookup"),
        dict(cls="end", eb="Healthcare analytics project",
             h="The full breakdown and live dashboard are <em>on my profile</em>",
             s="Built in Python from public CMS data: a traceable claims ledger, an independent recompute, an interactive dashboard and a video walkthrough.",
             ask="Where do you think this is wrong? I'd like to hear it."),
    ]


CSS = """
@page { size: 1080px 1350px; margin: 0; }
body { --f: "Segoe UI Variable Display", "Segoe UI", system-ui, sans-serif; }
* { box-sizing: border-box; margin: 0; padding: 0; }
body { background: #F6F7FB; font-family: "Segoe UI Variable Display", "Segoe UI", system-ui, sans-serif; color: #0F172A; -webkit-font-smoothing: antialiased; }
.sl { position: relative; width: 1080px; height: 1350px; overflow: hidden; page-break-after: always; display: flex; flex-direction: column; padding: 92px 80px 110px;
  background: #F6F7FB; }
.sl::after { content: ""; position: absolute; inset: 0; pointer-events: none; opacity: 0;
  background-image: url("data:image/svg+xml;utf8,<svg xmlns='http://www.w3.org/2000/svg' width='200' height='200'><filter id='n'><feTurbulence type='fractalNoise' baseFrequency='.9' numOctaves='2'/></filter><rect width='100%' height='100%' filter='url(%23n)'/></svg>"); }
.top { display: flex; justify-content: space-between; align-items: center; font: 650 24px/1 var(--f); letter-spacing: .14em; text-transform: uppercase; color: #4F46E5; }
.top .pg { color: #94A3B8; letter-spacing: .06em; }
h1 { font: 760 72px/1.04 "Segoe UI Variable Display", "Segoe UI", sans-serif; letter-spacing: -.03em; margin-top: 34px; }
h1 em { font-style: normal; color: #4F46E5; } h1 em.w { color: #B45309; }
.s { font: 450 34px/1.32 "Segoe UI Variable Display", "Segoe UI", sans-serif; color: #475569; margin-top: 22px; }
.vis { flex: 1; min-height: 0; margin: 34px -80px 0; display: flex; align-items: flex-start; justify-content: center; }
.vis img { max-width: 100%; max-height: 100%; object-fit: contain; }
.rows { margin-top: 30px; display: grid; gap: 16px; }
.row { display: flex; align-items: center; gap: 22px; padding: 22px 28px; border-radius: 22px; background: #fff; border: 1px solid #E4E7EE; box-shadow: 0 8px 24px -10px rgba(15,23,42,.12); font: 600 36px/1.2 var(--f); }
.row b { width: 52px; height: 52px; border-radius: 14px; background: #F59E0B; color: #422006; display: grid; place-items: center; font: 800 30px/1 var(--f); flex: none; }
.sig { position: absolute; left: 80px; bottom: 40px; display: flex; align-items: center; gap: 14px; font: 600 26px/1 var(--f); color: #1E293B; }
.sig i { font-style: normal; width: 44px; height: 44px; border-radius: 12px; display: grid; place-items: center; font: 800 19px/1 var(--f); background: #4F46E5; color: #fff; }
.sig b { font-weight: 600; } .sig span { color: #64748B; font-weight: 500; }
.foot { position: absolute; right: 80px; bottom: 44px; font: 650 28px/1 var(--f); color: #4F46E5; }
.stats { display: grid; grid-template-columns: 1fr 1fr; gap: 24px; margin-top: auto; margin-bottom: 40px; }
.st { padding: 36px 38px; border-radius: 28px; background: #fff; border: 1px solid #E4E7EE; box-shadow: 0 1px 2px rgba(15,23,42,.04), 0 12px 32px -8px rgba(15,23,42,.10); }
.st .v { font: 780 150px/1 var(--f); letter-spacing: -.04em; }
.st .l { font: 700 38px/1.2 var(--f); margin-top: 18px; }
.st .m { font: 450 30px/1.3 var(--f); color: #475569; margin-top: 6px; }
.cover h1 { font-size: 96px; margin-top: 60px; }
.end { justify-content: flex-start; }
.end h1 { font-size: 86px; margin-top: 120px; }
.end .ask { margin-top: 70px; padding: 34px 38px; border-radius: 26px; background: #EEF2FF; border: 1px solid #C7D2FE; font: 650 40px/1.25 var(--f); }
.end .who { margin-top: auto; font: 700 46px/1.1 var(--f); }
.end .who div { font: 450 30px/1.3 var(--f); color: #475569; margin-top: 10px; }
.end .disc { font: 450 24px/1.3 var(--f); color: #94A3B8; margin-top: 26px; }
"""


def page(s, i, n):
    init = "".join(w[0] for w in CFG["author"].split())[:2].upper()
    cred = CFG.get("credential", "")
    sig = f'<div class="sig"><i>{init}</i><b>{CFG["author"]}<span>{", " + cred if cred else ""}</span></b></div>'
    top = f'<div class="top"><span>{s["eb"]}</span><span class="pg">{i:02d} / {n:02d}</span></div>'
    body = f'<h1>{s["h"]}</h1><div class="s">{s["s"]}</div>'
    if s.get("rows"):
        body += '<div class="rows">' + "".join(f'<div class="row"><b>{k + 1}</b>{r}</div>' for k, r in enumerate(s["rows"])) + "</div>"
    if s.get("stats"):
        body += '<div class="stats">' + "".join(f'<div class="st"><div class="v" style="color:{c}">{v}</div><div class="l">{a}</div><div class="m">{b}</div></div>' for v, a, b, c in s["stats"]) + "</div>"
    if s.get("img"):
        body += f'<div class="vis"><img src="shot_{s["img"]}.png"></div>'
    if s.get("cls") == "end":
        body += (f'<div class="ask">{s["ask"]}</div><div class="who">{CFG["author"]}{", " + cred if cred else ""}<div>{CFG["role"]}</div>'
                 f'<div class="disc">Aggregate public data (CMS). Not legal or billing advice. Views are my own.</div></div>')
        sig = ""
    foot = f'<div class="foot">{s["foot"]}</div>' if s.get("foot") else ""
    return f'<section class="sl {s.get("cls", "")}">{top}{body}{sig}{foot}</section>'


def main():
    OUT.mkdir(parents=True, exist_ok=True)
    shots()
    S = slides()
    html = f'<!DOCTYPE html><html><head><meta charset="utf-8"><style>{CSS}</style></head><body>{"".join(page(s, i + 1, len(S)) for i, s in enumerate(S))}</body></html>'
    src = OUT / "_carousel.html"
    src.write_text(html, encoding="utf-8")
    with sync_playwright() as p:
        b = p.chromium.launch()
        pg = b.new_page(viewport={"width": 1080, "height": 1350})
        pg.goto(src.as_uri())
        pg.wait_for_load_state("networkidle")
        for i, el in enumerate(pg.query_selector_all("section.sl")):
            el.screenshot(path=str(OUT / f"slide_{i + 1:02d}.png"))
        pg.pdf(path=str(OUT / "ep2_carousel.pdf"), width="1080px", height="1350px", print_background=True)
        b.close()
    print(f"wrote {len(S)} slides -> {(OUT / 'ep2_carousel.pdf').relative_to(ROOT)}")


if __name__ == "__main__":
    main()
