"""Media for the LinkedIn article, one light SaaS visual system.

  cover.png                    article cover / Featured card (4K still): title + dashboard panel
  anim_N_*.gif                 auto-playing animations, in story order (they play as the reader scrolls)
  anim_N_*_hd.png              4K still of each animation's final frame (carousel, slides)

Every number comes from outputs/results.json.
  python video/build_article_media.py   -> content/personal/article/
"""
import json
import re
import shutil
import subprocess
import tempfile
from pathlib import Path

import imageio_ffmpeg
from playwright.sync_api import sync_playwright

ROOT = Path(__file__).resolve().parents[1]
OUT = ROOT / "content" / "personal" / "article"
R = json.load(open(ROOT / "outputs" / "results.json", encoding="utf-8"))["results"]
CFG = json.load(open(ROOT / "content" / "config.json", encoding="utf-8"))
FF = imageio_ffmpeg.get_ffmpeg_exe()
n0 = lambda v: f"{round(v):,}"
NAME = f"{CFG['author']}, {CFG.get('credential', '')}".rstrip(", ")
INIT = "".join(w[0] for w in CFG["author"].split())[:2].upper()
SRC = "Source: CMS Federal IDR Public Use File and Supplemental Tables, Jul–Dec 2025"
W, H = 1920, 1080
FPS, ANIM_S, GIF_W = 25, 7.0, 1600

# light SaaS palette
BG, CARD, LINE, INK, MUT, DIM = "#F6F7FB", "#FFFFFF", "#E4E7EE", "#0F172A", "#475569", "#94A3B8"
ACC, ACC_S, AMB, AMB_T, PLAN, GRN = "#4F46E5", "#E0E7FF", "#F59E0B", "#B45309", "#94A3B8", "#059669"
SH = "0 1px 2px rgba(15,23,42,.04), 0 8px 24px rgba(15,23,42,.06)"

CSS = f"""
* {{ box-sizing: border-box; margin: 0; padding: 0; }}
body {{ --f: "Segoe UI Variable Display", "Segoe UI", system-ui, sans-serif; font-family: var(--f); color: {INK}; background: {BG};
  -webkit-font-smoothing: antialiased; font-feature-settings: "tnum" 1, "lnum" 1; }}
.c {{ position: relative; width: {W}px; height: {H}px; overflow: hidden; background: {BG}; padding: 96px 120px 0; }}
.eb {{ display: inline-flex; align-items: center; gap: 12px; font: 650 22px/1 var(--f); letter-spacing: .14em; text-transform: uppercase; color: {ACC}; }}
.eb::before {{ content: ""; width: 10px; height: 10px; border-radius: 3px; background: {ACC}; }}
h2 {{ font: 720 58px/1.1 var(--f); letter-spacing: -.022em; margin-top: 20px; max-width: 1640px; }}
h2 em {{ font-style: normal; color: {ACC}; }} h2 em.w {{ color: {AMB_T}; }}
.sub {{ font: 450 29px/1.4 var(--f); color: {MUT}; margin-top: 14px; max-width: 1400px; }}
.card {{ background: {CARD}; border: 1px solid {LINE}; border-radius: 22px; box-shadow: {SH}; }}
.foot {{ position: absolute; left: 120px; right: 120px; bottom: 44px; display: flex; justify-content: space-between; align-items: center;
  font: 450 21px/1.3 var(--f); color: {DIM}; }}
.mk {{ display: flex; align-items: center; gap: 12px; color: {MUT}; font-weight: 600; }}
.mk i {{ font-style: normal; width: 36px; height: 36px; border-radius: 10px; background: {ACC}; color: #fff; display: grid; place-items: center; font: 800 15px/1 var(--f); }}
.lbl {{ font: 600 24px/1.25 var(--f); color: {MUT}; }}
.big {{ font: 760 84px/1 var(--f); letter-spacing: -.03em; }}
.chip {{ display: inline-flex; align-items: center; gap: 10px; padding: 12px 22px; border-radius: 999px; font: 650 24px/1 var(--f); }}
@keyframes gx {{ from {{ transform: scaleX(0); }} to {{ transform: scaleX(1); }} }}
@keyframes gy {{ from {{ transform: scaleY(0); }} to {{ transform: scaleY(1); }} }}
@keyframes fu {{ from {{ opacity: 0; transform: translateY(22px); }} to {{ opacity: 1; transform: none; }} }}
@keyframes pop {{ from {{ opacity: 0; transform: scale(.5); }} to {{ opacity: 1; transform: scale(1); }} }}
@keyframes mv {{ from {{ transform: none; }} to {{ transform: translate(var(--tx), var(--ty)); }} }}
@keyframes dim {{ to {{ opacity: .3; }} }}
@keyframes ring {{ from {{ box-shadow: 0 0 0 0 rgba(79,70,229,0); }} to {{ box-shadow: 0 0 0 8px rgba(79,70,229,.16); border-color: {ACC}; }} }}
@keyframes type {{ from {{ clip-path: inset(0 100% 0 0); }} to {{ clip-path: inset(0 0 0 0); }} }}
@keyframes press {{ 0% {{ transform: scale(1); }} 50% {{ transform: scale(.94); }} 100% {{ transform: scale(1); }} }}
.gx {{ transform-origin: left center; animation: gx 1s cubic-bezier(.16,1,.3,1) both; animation-delay: var(--d, 0s); }}
.gy {{ transform-origin: center bottom; animation: gy 1s cubic-bezier(.16,1,.3,1) both; animation-delay: var(--d, 0s); }}
.fu {{ animation: fu .7s cubic-bezier(.16,1,.3,1) both; animation-delay: var(--d, 0s); }}
.pop {{ animation: pop .5s cubic-bezier(.34,1.56,.64,1) both; animation-delay: var(--d, 0s); }}
.mv {{ animation: mv 1s cubic-bezier(.65,0,.35,1) both; animation-delay: var(--d, 0s); }}
.dim {{ animation: dim .5s ease both; animation-delay: var(--d, 0s); }}
.ring {{ animation: ring .5s ease both; animation-delay: var(--d, 0s); }}
.type {{ animation: type .7s steps(18) both; animation-delay: var(--d, 0s); }}
.press {{ animation: press .3s ease both; animation-delay: var(--d, 0s); }}
"""


def mark():
    return f'<span class="mk"><i>{INIT}</i>{NAME}</span>'


def foot(src=SRC, d=.2):
    return f'<div class="foot fu" style="--d:{d}s"><span>{src}</span>{mark()}</div>'


def closed_parts():
    e = R["E02"]["extra"]
    prov = R["F04"]["extra"]["prov"]
    assert n0(prov) in R["E03"]["statement"]
    return e, [("Provider side won", prov, ACC), ("Plan side won or split", e["pd"] - prov, PLAN),
               ("Ruled ineligible", e["ineligible"], AMB), ("Other closure", e["other"], "#CBD5E1")]


def waffle_cells():
    e, parts = closed_parts()
    pct = [round(v / e["closed"] * 100) for _, v, _ in parts]
    pct[1] = 100 - pct[0] - pct[2] - pct[3]
    return [(pct[0], ACC), (pct[1], PLAN), (pct[3], "#CBD5E1"), (pct[2], AMB)]


def waffle(cells, size, gap, animate=False, start=.3):
    cols = []
    for n, c in cells:
        cols += [c] * n
    cols = (cols + ["#E2E8F0"] * 100)[:100]
    sq = "".join(f'<i class="{"pop" if animate else ""}" style="--d:{start + ((k // 10) + (k % 10)) * .03:.3f}s;width:{size}px;height:{size}px;border-radius:{max(3, size // 5)}px;background:{c}"></i>'
                 for k, c in enumerate(cols))
    return f'<div style="display:grid;grid-template-columns:repeat(10,{size}px);gap:{gap}px">{sq}</div>'


# ---------------- cover ----------------
def cover():
    bc = R["Q04"]["extra"]["by_cat"]
    pick = [bc[0], bc[1], bc[len(bc) // 2], bc[-2], bc[-1]]
    mx = bc[-1]["median"]
    bars = "".join(f'<div style="display:flex;align-items:center;gap:12px;height:30px"><div style="width:190px;text-align:right;font:500 15px/1 var(--f);color:{MUT};white-space:nowrap">{b["cat"]}</div>'
                   f'<div style="flex:1"><div style="height:14px;border-radius:4px;width:{b["median"] / mx * 100:.1f}%;background:{ACC if b in (bc[0], bc[-1]) else "#A5B4FC"}"></div></div>'
                   f'<div style="width:52px;font:700 15px/1 var(--f)">{b["median"] / 100:.1f}×</div></div>' for b in pick)
    x = R["CTX_ELIG"]["extra"]
    trend = "".join(f'<div style="flex:1;display:flex;flex-direction:column;align-items:center;justify-content:flex-end;height:100%"><div style="font:700 16px/1 var(--f);margin-bottom:6px">{v}%</div>'
                    f'<div style="width:46px;height:{v * 1.5}px;border-radius:5px 5px 0 0;background:{AMB if i else "#FCD34D"}"></div><div style="font:500 13px/1 var(--f);color:{DIM};margin-top:8px">{l}</div></div>'
                    for i, (l, v) in enumerate([("H1 '22", x["h1_2022"]), ("H2 '24", x["h2_2024"]), ("H2 '25", x["h2_2025"])]))
    kpi = lambda lab, val, col, note: f'<div class="card" style="flex:1;padding:18px 20px;border-radius:14px;box-shadow:none"><div style="font:600 14px/1.2 var(--f);color:{MUT}">{lab}</div><div style="font:760 40px/1 var(--f);color:{col};margin-top:10px">{val}</div><div style="font:500 13px/1.3 var(--f);color:{DIM};margin-top:6px">{note}</div></div>'
    side = "".join(f'<div style="height:12px;border-radius:4px;background:{"#E0E7FF" if i == 0 else "#EEF1F6"};width:{w}%;margin-bottom:16px"></div>' for i, w in enumerate([86, 70, 78, 62, 74, 66]))
    q = R["Q01"]["display"].replace("�", "×")
    x2 = R["X02"]["extra"]
    dash = f"""<div class="card" style="position:absolute;right:110px;top:110px;width:1020px;height:860px;border-radius:24px;overflow:hidden;box-shadow:0 2px 4px rgba(15,23,42,.05),0 30px 70px rgba(15,23,42,.12)">
      <div style="height:52px;border-bottom:1px solid {LINE};display:flex;align-items:center;gap:9px;padding:0 22px;background:#FBFCFE">
        <i style="width:12px;height:12px;border-radius:50%;background:#F87171"></i><i style="width:12px;height:12px;border-radius:50%;background:#FBBF24"></i><i style="width:12px;height:12px;border-radius:50%;background:#34D399"></i>
        <span style="margin-left:18px;font:600 15px/1 var(--f);color:{MUT}">Federal IDR Outcomes · Jul–Dec 2025</span></div>
      <div style="display:flex;height:808px">
        <div style="width:190px;border-right:1px solid {LINE};padding:26px 22px;background:#FBFCFE"><div style="font:700 13px/1 var(--f);letter-spacing:.12em;color:{DIM};margin-bottom:20px">VIEWS</div>{side}</div>
        <div style="flex:1;padding:24px 26px">
          <div style="display:flex;gap:14px">{kpi("Provider share, decided", R["F04"]["display"], ACC, f"{n0(R['F04']['extra']['total'])} decisions")}{kpi("Won, all closed", R["E03"]["display"], INK, f"{n0(R['E02']['extra']['closed'])} closed")}{kpi("Ruled ineligible", R["E02"]["display"], AMB_T, "of closed disputes")}{kpi("Median offer ÷ QPA", q, INK, "winning offer")}</div>
          <div style="display:flex;gap:14px;margin-top:14px">
            <div class="card" style="flex:1.35;padding:20px 22px;border-radius:14px;box-shadow:none"><div style="font:650 16px/1 var(--f);margin-bottom:16px">Winning offer ÷ QPA, by service</div>{bars}</div>
            <div class="card" style="flex:1;padding:20px 22px;border-radius:14px;box-shadow:none"><div style="font:650 16px/1 var(--f);margin-bottom:16px">Every closed dispute</div>{waffle(waffle_cells(), 19, 5)}</div></div>
          <div style="display:flex;gap:14px;margin-top:14px">
            <div class="card" style="flex:1;padding:20px 22px;border-radius:14px;box-shadow:none"><div style="font:650 16px/1 var(--f)">Found ineligible</div><div style="display:flex;align-items:flex-end;height:150px;margin-top:10px">{trend}</div></div>
            <div class="card" style="flex:1.35;padding:20px 22px;border-radius:14px;box-shadow:none"><div style="font:650 16px/1 var(--f)">Outcome lookup</div>
              <div style="display:flex;gap:10px;margin-top:16px"><div style="flex:1;border:1px solid {LINE};border-radius:8px;padding:10px 12px;font:500 14px/1 var(--f)">Emergency department</div><div style="width:110px;border:1px solid {LINE};border-radius:8px;padding:10px 12px;font:500 14px/1 var(--f)">Arkansas</div></div>
              <div style="display:flex;align-items:baseline;gap:12px;margin-top:20px"><span style="font:760 46px/1 var(--f);color:{ACC}">{R["X02"]["display"]}</span><span style="font:500 15px/1.3 var(--f);color:{MUT}">to the provider side<br>{n0(x2["n"])} past decisions</span></div>
              <div style="height:10px;border-radius:5px;background:#EEF1F6;margin-top:16px"><div style="height:10px;border-radius:5px;width:{x2["p"] / x2["n"] * 100:.0f}%;background:{ACC}"></div></div></div></div>
        </div></div></div>"""
    return f"""<div class="c" style="padding:150px 120px 0">
      <div class="eb">Healthcare analytics</div>
      <div style="font:760 88px/1.02 var(--f);letter-spacing:-.035em;margin-top:34px;width:640px">Inside the Federal IDR Dispute System</div>
      <div class="sub" style="font-size:31px;width:600px;margin-top:30px">What {R['F01']['display']} public claim lines say about surprise-billing disputes.</div>
      <div style="display:flex;gap:12px;margin-top:40px;width:620px;flex-wrap:wrap">
        <span class="chip" style="background:{ACC_S};color:{ACC}">No Surprises Act</span><span class="chip" style="background:#FEF3C7;color:{AMB_T}">CMS public data</span><span class="chip" style="background:#E2E8F0;color:{MUT}">Python · Dashboard</span></div>
      <div style="position:absolute;left:120px;bottom:70px">{mark()}</div>{dash}</div>"""


# ---------------- animations (story order) ----------------
def a1_process():
    node = lambda x, title, sub, ic, col, d: f"""<div class="card fu" style="--d:{d}s;position:absolute;left:{x}px;top:330px;width:430px;padding:30px 32px;display:flex;gap:20px;align-items:center">
      <i style="font-style:normal;width:64px;height:64px;border-radius:16px;background:{col};color:#fff;display:grid;place-items:center;font:700 30px/1 var(--f)">{ic}</i>
      <div><div style="font:700 34px/1.1 var(--f)">{title}</div><div style="font:500 23px/1.2 var(--f);color:{MUT};margin-top:6px">{sub}</div></div></div>"""
    chip = lambda x, txt, col, bg, d, tx, extra="": f"""<div class="mv" style="--d:{d}s;--tx:{tx}px;--ty:220px;position:absolute;left:{x}px;top:510px">
      <div class="{extra}" style="--d:{d + 1.4}s"><div class="chip fu" style="--d:{d - .5}s;background:{bg};color:{col};border:2px solid {col}40">{txt}</div></div></div>"""
    return f"""<div class="c"><div class="eb fu">How federal IDR works</div>
      <h2 class="fu" style="--d:.1s">Two offers. One arbiter. <em>No middle ground.</em></h2>
      {node(150, "Provider", "sent the bill", "+", ACC, .3)}{node(1340, "Health plan", "pays the bill", "≡", "#64748B", .45)}
      <div class="card fu" style="--d:.65s;position:absolute;left:745px;top:345px;width:430px;padding:26px 30px;text-align:center;border:2px dashed {LINE}">
        <div style="font:700 28px/1.2 var(--f)">Out-of-network bill</div><div style="font:500 22px/1.3 var(--f);color:{MUT};margin-top:6px">They can't agree on payment</div></div>
      {chip(250, "Provider's offer", ACC, ACC_S, 1.6, 470)}{chip(1440, "Plan's offer", "#475569", "#F1F5F9", 1.6, -330, "dim")}
      <div class="card fu" style="--d:1.2s;position:absolute;left:745px;top:840px;width:430px;padding:22px 30px;text-align:center">
        <div style="font:700 28px/1 var(--f)">Independent arbiter</div><div style="font:500 21px/1.2 var(--f);color:{MUT};margin-top:6px">picks one offer, as submitted</div></div>
      <div class="pop" style="--d:3.0s;position:absolute;left:676px;top:735px;width:42px;height:42px;border-radius:50%;background:{GRN};color:#fff;display:grid;place-items:center;font:800 24px/1 var(--f)">✓</div>
      <div class="fu" style="--d:3.3s;position:absolute;left:1340px;top:690px;width:460px">
        <div style="font:760 96px/1 var(--f);color:{ACC};letter-spacing:-.03em">{R['F04']['display']}</div>
        <div style="font:500 25px/1.35 var(--f);color:{MUT};margin-top:10px">CMS: share of its {n0(R['F04']['extra']['total'])} decisions that picked the provider side's offer</div></div>
      <div style="position:absolute;left:120px;bottom:44px">{mark()}</div></div>"""


def a2_rebuild():
    j = R["J01"]["extra"]
    step = lambda k, d, title, num, note: f"""<div class="card fu" style="--d:{d}s;flex:1 1 0;padding:40px 34px 48px;min-height:330px">
      <div style="display:flex;align-items:center;gap:12px"><i style="font-style:normal;width:40px;height:40px;border-radius:12px;background:{ACC_S};color:{ACC};display:grid;place-items:center;font:800 20px/1 var(--f)">{k}</i>
      <span style="font:700 27px/1.15 var(--f)">{title}</span></div>
      <div style="font:760 58px/1 var(--f);letter-spacing:-.02em;margin-top:40px;white-space:nowrap">{num}</div><div style="font:500 22px/1.35 var(--f);color:{MUT};margin-top:12px">{note}</div></div>"""
    arrow = lambda d: f'<div style="width:40px;display:flex;align-items:center"><div class="gx" style="--d:{d}s;height:3px;width:40px;background:#A5B4FC;border-radius:2px"></div></div>'
    return f"""<div class="c"><div class="eb fu">How I rebuilt the 85%</div>
      <h2 class="fu" style="--d:.1s">From raw claim lines to CMS's headline, <em>nothing dropped</em></h2>
      <div style="display:flex;margin-top:80px">
        {step(1, .3, "Load CMS files", n0(j['rows_in']), "claim lines decided in Q3 and Q4 2025")}{arrow(.7)}
        {step(2, .8, "Join on service code", f"{n0(j['rows_out'])} out", f"same rows in and out · {R['J01']['display']} matched a service type")}{arrow(1.2)}
        {step(3, 1.3, "Aggregate to disputes", R['F02']['display'], f"decisions in the public file (CMS counts {n0(R['F04']['extra']['total'])})")}{arrow(1.7)}
        {step(4, 1.8, "Count who prevailed", R['F04']['display'], "to the provider side, same as CMS")}</div>
      <div class="card fu" style="--d:2.4s;margin-top:60px;padding:28px 34px;display:inline-flex;align-items:center;gap:24px">
        <span style="font:600 20px/1 var(--f);color:{DIM};letter-spacing:.1em">EXAMPLE JOIN</span>
        <span style="font:600 26px/1 var(--f)">Code 99283</span><span style="color:{DIM};font-size:26px">→</span>
        <span style="font:600 26px/1 var(--f)">range 99281–99288</span><span style="color:{DIM};font-size:26px">→</span>
        <span class="chip" style="background:{ACC_S};color:{ACC}">Emergency department</span></div>
      <div class="pop" style="--d:3.0s;position:absolute;right:120px;top:806px"><span class="chip" style="background:#D1FAE5;color:{GRN};font-size:30px;padding:18px 30px">✓ Matches CMS: {R['F04']['display']}</span></div>
      {foot(d=.4)}</div>"""


def a3_counted():
    return f"""<div class="c"><div class="eb fu">Finding 1</div>
      <h2 class="fu" style="--d:.1s">The 85% only counts disputes that <em>reached a decision</em></h2>
      <div style="display:flex;gap:50px;margin-top:56px">
        <div class="card fu" style="--d:.2s;padding:40px 46px;flex:1;display:flex;gap:46px;align-items:center">{waffle([(85, ACC)], 40, 9, True, .4)}
          <div><div class="lbl">Decided disputes</div><div class="big fu" style="--d:1.3s;color:{ACC};margin-top:14px">85%</div><div style="font:500 23px/1.3 var(--f);color:{MUT};margin-top:10px">provider side</div></div></div>
        <div class="card fu" style="--d:1.2s;padding:40px 46px;flex:1;display:flex;gap:46px;align-items:center">{waffle(waffle_cells(), 40, 9, True, 1.5)}
          <div><div class="lbl">Every closed dispute</div><div class="big fu" style="--d:2.5s;color:{ACC};margin-top:14px">{R['E03']['display']}</div><div style="font:500 23px/1.3 var(--f);color:{MUT};margin-top:10px">provider side won</div>
          <div class="big fu" style="--d:2.8s;color:{AMB_T};margin-top:22px;font-size:64px">{R['E02']['display']}</div><div style="font:500 23px/1.3 var(--f);color:{MUT};margin-top:8px">ruled ineligible</div></div></div></div>
      {foot()}</div>"""


def a4_elig():
    x = R["CTX_ELIG"]["extra"]
    pts = [("Jan–Jun 2022", x["h1_2022"]), ("Jul–Dec 2024", x["h2_2024"]), ("Jul–Dec 2025", x["h2_2025"])]
    bars = "".join(f'<div style="flex:1;display:flex;flex-direction:column;align-items:center;justify-content:flex-end;height:100%">'
                   f'<div class="fu" style="--d:{.8 + i * .2:.1f}s;font:760 62px/1 var(--f);margin-bottom:16px;color:{AMB_T if i == 2 else INK}">{v}%</div>'
                   f'<div class="gy" style="--d:{.3 + i * .2:.1f}s;width:230px;height:{v * 5.6}px;border-radius:12px 12px 0 0;background:{AMB if i == 2 else "#FCD34D"}"></div>'
                   f'<div style="font:500 26px/1 var(--f);color:{MUT};padding-top:20px">{l}</div></div>' for i, (l, v) in enumerate(pts))
    return f"""<div class="c"><div class="eb fu">Finding 1 · Eligibility over time</div>
      <h2 class="fu" style="--d:.1s">Ineligible disputes fell from <em class="w">{x['h1_2022']}%</em> to <em class="w">{x['h2_2025']}%</em>. Still about 1 in 5.</h2>
      <div class="card fu" style="--d:.2s;margin-top:44px;height:640px;padding:50px 200px 40px;display:flex;align-items:flex-end">{bars}</div>
      {foot("Source: CMS, Supplemental Background on the Federal IDR Public Use File, Jul–Dec 2025")}</div>"""


def a5_offers():
    bc = R["Q04"]["extra"]["by_cat"]
    mx = max(b["median"] for b in bc)
    hi = (bc[0]["cat"], bc[-1]["cat"])
    rows = "".join(f'<div style="display:flex;align-items:center;gap:24px;height:44px"><div style="width:400px;text-align:right;font:500 25px/1 var(--f);color:{INK if b["cat"] in hi else MUT}">{b["cat"]}</div>'
                   f'<div style="flex:1;height:26px"><div class="gx" style="--d:{.4 + i * .07:.2f}s;height:26px;width:{b["median"] / mx * 100:.1f}%;border-radius:6px;background:{ACC if b["cat"] in hi else "#C7D2FE"}"></div></div>'
                   f'<div class="fu" style="--d:{.8 + i * .07:.2f}s;width:110px;font:700 26px/1 var(--f)">{b["median"] / 100:.1f}×</div></div>' for i, b in enumerate(bc))
    return f"""<div class="c" style="padding-top:80px"><div class="eb fu">Finding 3 · Median winning offer ÷ QPA</div>
      <h2 class="fu" style="--d:.1s;font-size:52px">From <em>{bc[0]['median'] / 100:.1f}×</em> for {bc[0]['cat'].lower()} to <em>{bc[-1]['median'] / 100:.1f}×</em> for {bc[-1]['cat'].lower()}</h2>
      <div class="card fu" style="--d:.2s;margin-top:30px;padding:26px 40px">{rows}</div>{foot()}</div>"""


def a6_speed():
    s = R["CTX_30D"]["extra"]
    t = [int(v) for v in re.search(r"from (\d+) business days in Q3 to (\d+)", R["T02"]["statement"]).groups()]
    card = lambda d, eb, a, b, la, lb, unit: f"""<div class="card fu" style="--d:{d}s;flex:1 1 0;padding:64px 70px">
      <div style="font:600 30px/1.3 var(--f);color:{MUT}">{eb}</div>
      <div style="display:flex;align-items:flex-end;gap:46px;margin-top:64px"><div><div style="font:720 130px/1 var(--f);color:{DIM}">{a}{unit}</div><div style="font:500 26px/1 var(--f);color:{DIM};margin-top:18px">{la}</div></div>
      <div class="fu" style="--d:{d + .4}s;font:400 64px/1.4 var(--f);color:{DIM}">→</div><div class="pop" style="--d:{d + .7}s"><div style="font:780 190px/1 var(--f);color:{GRN};letter-spacing:-.03em">{b}{unit}</div><div style="font:500 26px/1 var(--f);color:{MUT};margin-top:18px">{lb}</div></div></div></div>"""
    return f"""<div class="c"><div class="eb fu">Finding 4 · Speed</div><h2 class="fu" style="--d:.1s">Decisions got <em>faster</em> through 2025</h2>
      <div style="display:flex;gap:40px;margin-top:80px">{card(.3, "Decided within 30 business days", s['h1_2025'], s['h2_2025'], "Jan–Jun 2025", "Jul–Dec 2025", "%")}
      {card(.5, "Median business days to a decision", t[0], t[1], "Q3 2025", "Q4 2025", "")}</div>{foot()}</div>"""


def a7_lookup():
    x = R["X02"]["extra"]
    field = lambda lab, val, d, w: f"""<div style="width:{w}px"><div style="font:600 21px/1 var(--f);color:{MUT};margin-bottom:12px">{lab}</div>
      <div class="ring" style="--d:{d - .15}s;border:2px solid {LINE};border-radius:12px;padding:18px 20px;font:600 26px/1 var(--f);display:flex;justify-content:space-between;background:#fff">
      <span class="type" style="--d:{d}s;white-space:nowrap">{val}</span><span style="color:{DIM}">▾</span></div></div>"""
    return f"""<div class="c"><div class="eb fu">The lookup tool</div>
      <h2 class="fu" style="--d:.1s">Plan around <em>your</em> service and state, not the national number</h2>
      <div class="card fu" style="--d:.2s;margin-top:50px;padding:44px 50px;display:flex;gap:60px">
        <div style="width:560px;display:flex;flex-direction:column;gap:30px">
          {field("Service type", "Emergency department", .8, 560)}{field("State", "Arkansas", 1.6, 560)}
          <div class="press" style="--d:2.3s;align-self:flex-start;background:{ACC};color:#fff;border-radius:12px;padding:20px 34px;font:700 26px/1 var(--f)">Show outcomes</div></div>
        <div style="flex:1;border-left:1px solid {LINE};padding-left:60px">
          <div class="fu lbl" style="--d:2.7s">Provider side won</div>
          <div class="fu" style="--d:2.8s;display:flex;align-items:baseline;gap:22px;margin-top:14px"><span style="font:780 150px/1 var(--f);color:{ACC};letter-spacing:-.03em">{R['X02']['display']}</span>
            <span style="font:500 28px/1.35 var(--f);color:{MUT}">of {n0(x['n'])}<br>past decisions</span></div>
          <div style="height:18px;border-radius:9px;background:#EEF1F6;margin-top:30px"><div class="gx" style="--d:3.0s;height:18px;border-radius:9px;width:{x['p'] / x['n'] * 100:.1f}%;background:{ACC}"></div></div>
          <div class="fu" style="--d:3.4s;margin-top:40px"><div style="font:760 46px/1 var(--f)">{x['cp']}%</div><div style="font:500 22px/1.3 var(--f);color:{MUT};margin-top:8px">of {n0(x['cn'])} contested decisions</div></div>
          <div class="fu" style="--d:3.6s;font:500 22px/1.3 var(--f);color:{DIM};margin-top:36px">Past outcomes with the sample size, not a prediction.</div></div></div>
      {foot()}</div>"""


ANIMS = [("anim_1_how_idr_works", a1_process), ("anim_2_the_rebuild", a2_rebuild), ("anim_3_counted_two_ways", a3_counted),
         ("anim_4_eligibility_trend", a4_elig), ("anim_5_offers_by_service", a5_offers), ("anim_6_speed", a6_speed), ("anim_7_lookup", a7_lookup)]


def page_html(body):
    return f'<!DOCTYPE html><html><head><meta charset="utf-8"><style>{CSS}</style></head><body>{body}</body></html>'


def still(pg, body, path):
    pg.set_content(page_html(body))
    pg.evaluate("document.getAnimations().forEach(a => a.finish())")
    pg.wait_for_timeout(100)
    pg.screenshot(path=str(path))


def animate(pg, body, name):
    tmp = Path(tempfile.gettempdir()) / "kj_frames" / name
    shutil.rmtree(tmp, ignore_errors=True)
    tmp.mkdir(parents=True)
    pg.set_content(page_html(body))
    pg.wait_for_timeout(200)
    n = int(ANIM_S * FPS)
    for i in range(n):
        pg.evaluate(f"document.getAnimations().forEach(a => {{ a.pause(); a.currentTime = {i * 1000 / FPS}; }})")
        pg.screenshot(path=str(tmp / f"{i:04d}.png"))
    subprocess.run([FF, "-y", "-loglevel", "error", "-framerate", str(FPS), "-i", str(tmp / "%04d.png"), "-vf",
                    "split[a][b];[a]palettegen=max_colors=256:stats_mode=full[p];[b][p]paletteuse=dither=none:diff_mode=rectangle",
                    "-loop", "0", str(OUT / f"{name}.gif")], check=True)
    shutil.rmtree(tmp, ignore_errors=True)


def main(only=None):
    OUT.mkdir(parents=True, exist_ok=True)
    if not only:
        for f in list(OUT.glob("*")):
            if f.suffix in (".png", ".gif", ".mp4") and f.name != "cover.png":  # cover comes from video/cover/build_cover.py
                f.unlink()
    with sync_playwright() as p:
        b = p.chromium.launch()
        hi = b.new_page(viewport={"width": W, "height": H}, device_scale_factor=2)
        lo = b.new_page(viewport={"width": W, "height": H}, device_scale_factor=GIF_W / W)  # rasterize at the GIF size: no resampling blur
        for name, fn in ANIMS:
            if only and only != "stills" and not name.startswith(only):
                continue
            still(hi, fn(), OUT / f"{name}_hd.png")
            if only != "stills":
                animate(lo, fn(), name)
        b.close()
    print("wrote:", ", ".join(sorted(f.name for f in OUT.glob("*"))))


if __name__ == "__main__":
    import sys
    main(sys.argv[1] if len(sys.argv) > 1 else None)
