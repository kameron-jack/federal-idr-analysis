import sys
from pathlib import Path
from playwright.sync_api import sync_playwright
import json
C = Path(sys.argv[1]); OUT = Path(sys.argv[2])
R = json.load(open(Path(__file__).resolve().parents[2] / "outputs" / "results.json", encoding="utf-8"))["results"]
_m = [c["median"] / 100 for c in R["Q04"]["extra"]["by_cat"]]
lo, hi = min(_m), max(_m)
u = lambda n: (C / n).resolve().as_uri()
html = f"""<!DOCTYPE html><html><head><meta charset="utf-8"><style>
*{{box-sizing:border-box;margin:0;padding:0}}
body{{width:1920px;height:1080px;overflow:hidden;background:#F4F6FB;font-family:"Segoe UI Variable Display","Segoe UI",system-ui,sans-serif;color:#0F172A;position:relative}}
.grid{{position:absolute;inset:0;background-image:linear-gradient(#E6EAF2 1px,transparent 1px),linear-gradient(90deg,#E6EAF2 1px,transparent 1px);background-size:48px 48px;opacity:.55;
  -webkit-mask-image:linear-gradient(90deg,#000 0,#000 30%,transparent 60%)}}
.wash{{position:absolute;right:-200px;top:-260px;width:1300px;height:1000px;background:radial-gradient(closest-side,rgba(79,70,229,.13),transparent)}}
.left{{position:absolute;left:96px;top:0;bottom:0;width:600px;display:flex;flex-direction:column;justify-content:center}}
.eye{{display:flex;align-items:center;gap:12px;font:700 19px/1 var(--f,inherit);letter-spacing:.16em;text-transform:uppercase;color:#4F46E5}}
.eye i{{width:10px;height:10px;border-radius:3px;background:#4F46E5}}
h1{{font-weight:780;font-size:72px;line-height:1.03;letter-spacing:-.035em;margin-top:26px}}
h1 em{{font-style:normal;color:#4F46E5}}
.sub{{font-size:25px;line-height:1.42;color:#475569;margin-top:26px;max-width:560px}}
.stats{{display:flex;gap:14px;margin-top:40px}}
.st{{background:#fff;border:1px solid #E2E6EE;border-radius:16px;padding:16px 20px;box-shadow:0 1px 2px rgba(15,23,42,.04),0 10px 26px -14px rgba(15,23,42,.18)}}
.st b{{display:block;font-size:34px;font-weight:760;letter-spacing:-.02em;color:#0F172A}}
.st b.a{{color:#4F46E5}} .st b.w{{color:#B45309}}
.st span{{font-size:15px;color:#64748B}}
.sig{{position:absolute;left:96px;bottom:54px;display:flex;align-items:center;gap:14px;font-size:20px;font-weight:600;color:#1E293B}}
.sig i{{font-style:normal;width:40px;height:40px;border-radius:11px;background:#4F46E5;color:#fff;display:grid;place-items:center;font-size:16px;font-weight:800}}
.sig span{{color:#64748B;font-weight:500}}
.win{{position:absolute;left:760px;top:92px;width:1240px;height:820px;border-radius:16px;background:#fff;overflow:hidden;
  box-shadow:0 2px 4px rgba(15,23,42,.05),0 40px 90px -30px rgba(15,23,42,.35),0 0 0 1px rgba(15,23,42,.08)}}
.bar{{height:40px;background:#F8FAFC;border-bottom:1px solid #E5E8EF;display:flex;align-items:center;padding:0 16px;gap:8px}}
.bar i{{width:11px;height:11px;border-radius:50%;background:#E2E8F0}}
.bar .u{{margin-left:18px;height:24px;width:430px;border-radius:7px;background:#fff;border:1px solid #E5E8EF;font-size:12.5px;color:#94A3B8;display:flex;align-items:center;padding:0 12px}}
.win img{{display:block;width:1240px}}
.card{{position:absolute;background:#fff;border-radius:14px;overflow:hidden;
  box-shadow:0 2px 4px rgba(15,23,42,.06),0 30px 70px -24px rgba(15,23,42,.40),0 0 0 1px rgba(15,23,42,.08)}}
.card{{padding:16px 18px 10px}} .card img{{display:block;width:100%}}
.c1{{left:740px;top:652px;width:540px}}
.c2{{left:1310px;top:742px;width:570px}}
.tag{{position:absolute;left:14px;top:12px;font-size:12px;font-weight:700;letter-spacing:.08em;text-transform:uppercase;color:#4F46E5;background:#EEF2FF;border-radius:6px;padding:4px 8px}}
</style></head><body>
<div class="grid"></div><div class="wash"></div>
<div class="left">
  <div class="eye"><i></i>Healthcare analytics project</div>
  <h1>Inside the Federal <em>IDR Dispute</em> System</h1>
  <div class="sub">I rebuilt CMS's surprise-billing outcomes from {R['F01']['display']} public claim lines, then built the dashboard to explore them.</div>
  <div class="stats">
    <div class="st"><b class="a">{R['F04']['display']}</b><span>matches CMS</span></div>
    <div class="st"><b class="w">{R['E02']['display']}</b><span>ruled ineligible</span></div>
    <div class="st"><b>{lo:.1f}–{hi:.0f}×</b><span>offer vs QPA</span></div>
  </div>
</div>
<div class="sig"><i>KJ</i>Kameron Jackson, M.S. <span>· Healthcare Data Analyst</span></div>
<div class="win"><div class="bar"><i></i><i></i><i></i><div class="u">Federal IDR dashboard · public CMS data</div></div><img src="{u('top.png')}"></div>
<div class="card c1"><img src="{u('offers_c.png')}"></div>
<div class="card c2"><img src="{u('tool_c.png')}"></div>
</body></html>"""
(C / "cover.html").write_text(html, encoding="utf-8")
with sync_playwright() as p:
    b = p.chromium.launch(); pg = b.new_page(viewport={"width": 1920, "height": 1080}, device_scale_factor=2)
    pg.goto((C / "cover.html").resolve().as_uri()); pg.wait_for_timeout(800)
    pg.screenshot(path=str(OUT)); b.close()
