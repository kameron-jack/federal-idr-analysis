/* Episode 2 · Inside the Federal IDR. Series house style (video/series/), filmed on the live dashboard (video/kit/).
 * Cut: context in ~11 s (the dispute, the arbiter, the 85%), then the method on the real dashboard, then the
 * findings, then what to do. Every number on screen comes from outputs/results.json (window.DATA).
 */
(function () {
  "use strict";
  const R = DATA.results, LIN = DATA.lineage, META = DATA.meta;
  const d = id => String(R[id].display);
  const n0 = v => Math.round(v).toLocaleString("en-US");
  const x1 = v => (v / 100).toFixed(1) + "×";
  const BC = R.Q04.extra.by_cat, LO = BC[0], HI = BC[BC.length - 1];
  const X = R.X02.extra, VOL = R.CTX_VOL.extra;
  const [FEE_OLD, FEE_NEW] = R.CTX_FEE.display.split("→").map(s => s.trim());
  const RULE_YEAR = (R.CTX_RULE.statement.match(/Register \w+ \d+, (\d{4})/) || [, ""])[1];
  const PERIOD_YEAR = META.period.match(/(\d{4})\s*$/)[1];
  const follow = LIN.lines.find(l => l.cat === "Emergency department");
  const rng = s => s.split("-").map(x => x.trim());
  const rEm = LIN.ranges.find(r => r.specialty === "Emergency department"), rSu = LIN.ranges.find(r => r.specialty === "Surgery");
  const MINE = R.F03.value, WON = Math.round(R.E03.value), INEL = Math.round(R.E02.value), DEC = Math.round(MINE);
  const initials = DATA.author.split(/\s+/).map(w => w[0]).join("").slice(0, 2).toUpperCase();

  const OFF = 0;   // the hook plays first; every later cue is written in its original time and shifted here
  const k0 = KIT.create({
    W: 1080, H: 1350, vw: 1280, src: "/dashboard/index.html", title: "Federal IDR · Dashboard",
    layouts: {hidden: [40, 1500, 1000, 860], framed: [40, 400, 1000, 860]},
    layout: "hidden", sticky: "nav.filters",
  });
  const sh = keys => keys.map((kk, i) => i === 0 ? kk : [kk[0] + OFF].concat(kk.slice(1)));
  const k = Object.assign(Object.create(k0), {
    cam: (t, ...a) => k0.cam(t + OFF, ...a), cursor: (t, ...a) => k0.cursor(t + OFF, ...a), click: (t, ...a) => k0.click(t + OFF, ...a),
    cue: (t, ...a) => k0.cue(t + OFF, ...a), layout: (t, ...a) => k0.layout(t + OFF, ...a), js: (t, ...a) => k0.js(t + OFF, ...a), key: (t, ...a) => k0.key(t + OFF, ...a),
  });
  const S = SERIES.create(k0, {
    chapters: ["What is IDR", "The method", "The findings", "What to do"],
    signature: {mono: initials, name: DATA.author, cred: DATA.credential, tag: ""},
  });
  const {mk, show, box} = S;
  const anim = (el, keys) => S.anim(el, sh(keys));
  const head = (t0, t1, ...a) => S.head(t0 + OFF, t1 + OFF, ...a);
  const callout = (t0, t1, ...a) => S.callout(t0 + OFF, t1 + OFF, ...a);
  const mark = (t0, t1, ...a) => S.mark(t0 + OFF, t1 + OFF, ...a);
  const card = sel => doc => doc.querySelector(sel).closest(".card");
  const step = n => `#lin-steps [data-lstep="${n}"]`;
  const overview = {sel: "#lineage", top: true, pad: 12};
  const lastBar = sel => doc => { const r = doc.querySelectorAll(sel + " svg.hb rect[data-tip]"); return r[r.length - 1]; };
  const G = (a, b) => anim(mk("", "", box(0, 0, 1080, 1350)), show(a, b, .35));
  const pop = (t, extra) => [[0, Object.assign({o: 0, y: 26, s: .96}, extra || {})], [t, {o: 1, x: 0, y: 0, s: 1}, .5]];
  const IC = {
    doc: '<svg width="40" height="40" viewBox="0 0 24 24" fill="none" stroke="#fff" stroke-width="2.4" stroke-linecap="round"><path d="M12 5v14M5 12h14"/></svg>',
    plan: '<svg width="40" height="40" viewBox="0 0 24 24" fill="none" stroke="#fff" stroke-width="2" stroke-linejoin="round"><path d="M12 3l8 3v6c0 5-3.5 8-8 9-4.5-1-8-4-8-9V6z"/></svg>',
    arb: '<svg width="42" height="42" viewBox="0 0 24 24" fill="none" stroke="#fff" stroke-width="1.9" stroke-linecap="round" stroke-linejoin="round"><path d="M12 3v18M7 21h10M5 7h14M5 7l-3 7a3 3 0 006 0zM19 7l-3 7a3 3 0 006 0z"/></svg>',
  };
  const node = (ic, bgc, t, s) => `<div class="ic" style="background:${bgc}">${ic}</div><div><div class="t">${t}</div>${s ? `<div class="s">${s}</div>` : ""}</div>`;
  k.cam(0, 0, overview);

  k0.cue(0.05, "start");

  // =============================================================== 01 · what is IDR (0 - 11.0)
  // A: the disagreement. Provider and plan face off over one out-of-network bill.
  const PORTAL_YEAR = (R.CTX_PORTAL.display.match(/(\d{4})/) || [, ""])[1];
  head(0.1, 3.6, 0, "A provider and a plan disagree on an <em>out-of-network</em> bill", `Since ${PORTAL_YEAR}, a federal process settles it: IDR.`);
  const g1 = G(0.15, 7.0);
  anim(mk(node(IC.doc, "#6366F1", "Provider", "sent the bill"), "glass node", box(60, 560, 440), g1), pop(0.3, {x: -60}));
  anim(mk(node(IC.plan, "#475569", "Health plan", "pays the bill"), "glass node", box(580, 560, 440), g1), pop(0.45, {x: 60}));
  const BILL = '<svg width="44" height="44" viewBox="0 0 24 24" fill="none" stroke="#fff" stroke-width="1.9" stroke-linejoin="round"><path d="M6 2h9l4 4v16H6z"/><path d="M9 11h7M9 15h7M9 7h3"/></svg>';
  const bill = anim(mk(`<div style="display:flex;align-items:center;gap:22px"><div class="ic" style="width:76px;height:76px;border-radius:20px;background:var(--s-tile);display:grid;place-items:center">${BILL}</div><div><div style="font:650 40px/1.1 var(--s-font)">Out-of-network bill</div><div style="font:450 30px/1.25 var(--s-font);color:var(--s-mut);margin-top:4px">How much should the plan pay?</div></div></div>`,
    "glass", Object.assign(box(220, 820, 640), {padding: "26px 30px"}), g1),
    [[0, {o: 0, y: 40, s: .94}], [0.8, {o: 1, y: 0, s: 1}, .5], [1.5, {x: -26}, .22], [1.72, {x: 26}, .22], [1.94, {x: -26}, .22], [2.16, {x: 26}, .22], [2.38, {x: 0}, .22], [3.6, {o: 0, y: 30, s: .9}, .35]]);
  // the argument, in two bubbles
  anim(mk(`<span class="pill" style="border-color:#6366F1">“Pay more”</span>`, "", box(150, 470), g1), [[0, {o: 0, y: 16}], [1.35, {o: 1, y: 0}, .3], [3.5, {o: 0}, .3]]);
  anim(mk(`<span class="pill">“Pay less”</span>`, "", box(700, 470), g1), [[0, {o: 0, y: 16}], [1.85, {o: 1, y: 0}, .3], [3.5, {o: 0}, .3]]);
  anim(mk(`<span class="pill warn">✕ No agreement</span>`, "", box(370, 1020), g1), [[0, {o: 0, s: 1.4, r: -8}], [2.55, {o: 1, s: 1, r: -4}, .25], [3.5, {o: 0}, .3]]);
  k.cue(1.4, "click"); k.cue(1.9, "click"); k.cue(2.55, "click");

  // B: two offers, one arbiter, one pick
  head(3.8, 7.0, 0, "Each side makes an offer. An arbiter picks <em>one</em>.", "No splitting the difference: it's one offer or the other.");
  anim(mk(`<span class="pill acc">Provider's offer</span>`, "", box(130, 760), g1), [[0, {o: 0, y: -30}], [4.1, {o: 1, y: 0}, .4], [4.9, {x: 110, y: 230, s: .95}, .6], [6.0, {s: 1.12}, .25], [6.25, {s: 1}, .25]]);
  anim(mk(`<span class="pill">Plan's offer</span>`, "", box(690, 760), g1), [[0, {o: 0, y: -30}], [4.3, {o: 1, y: 0}, .4], [4.9, {x: -110, y: 230, s: .95}, .6], [5.9, {o: .25, y: 290}, .4]]);
  anim(mk(node(IC.arb, "#4F46E5", "Independent arbiter", "federal IDR entity"), "glass node", Object.assign(box(230, 1110, 620), {boxShadow: "var(--s-ring-strong)"}), g1), pop(4.6));
  anim(mk(`<span class="pill acc" style="box-shadow:var(--s-glow-pill)">✓ Picked</span>`, "", box(250, 900), g1), [[0, {o: 0, s: .7}], [5.95, {o: 1, s: 1}, .3]]);
  k.cue(5.95, "click");

  // C: repeat it a million times. 20 disputes, 17 go to the provider = 85%.
  head(7.2, 11.0, 0, `According to CMS, the provider's offer wins <em>${d("CTX_85")}</em> of the time`, `CMS · ${n0(R.CTX_PD.extra.h2_2025)} decisions, Jul–Dec ${PERIOD_YEAR}`);
  const g2 = G(7.25, 10.95);
  anim(mk("", "big", Object.assign(box(0, 520, 1080), {textAlign: "center", fontSize: "250px", color: "var(--s-big)", textShadow: "var(--s-glow-text)"}), g2), [[0, {o: 0, s: .85}], [8.9, {o: 1, s: 1}, .5]]).textContent = d("CTX_85");
  const WINS = Math.round(parseFloat(d("CTX_85")) / 5), CW = 152, CH = 76, CG = 20, CX = (1080 - (5 * CW + 4 * CG)) / 2, CY = 830;
  const chips = [];
  for (let i = 0; i < 20; i++) {
    const c = mk("", "", Object.assign(box(CX + (i % 5) * (CW + CG), CY + Math.floor(i / 5) * (CH + 18), CW, CH),
      {borderRadius: "16px", display: "grid", placeItems: "center", font: "700 34px/1 var(--s-font)", color: "#fff"}), g2);
    chips.push(c);
  }
  // spread the 3 plan wins through the grid so it reads as "most, not all"
  const planIdx = [6, 13, 19].slice(0, 20 - WINS);
  const chipU = t => chips.forEach((c, i) => {
    const q = S.expo(Math.max(0, Math.min(1, (t - 7.4 - i * .07) / .35)));
    const prov = !planIdx.includes(i);
    c.style.opacity = q.toFixed(3); c.style.transform = `scale(${(.6 + .4 * q).toFixed(3)})`;
    c.style.background = q > .5 ? (prov ? "var(--s-prov)" : "var(--s-slate)") : "var(--s-empty)";
    c.style.boxShadow = q > .5 && prov ? "var(--s-glow-cell)" : "none";
    c.textContent = q > .5 ? (prov ? "✓" : "–") : "";
  });
  const sw = c => `<i style="display:inline-block;width:24px;height:24px;border-radius:6px;background:${c};margin-right:10px;vertical-align:-3px"></i>`;
  anim(mk(`<div style="display:flex;justify-content:center;gap:40px;font:600 32px/1.2 var(--s-font)"><span>${sw("var(--s-prov)")}Provider's offer picked</span><span>${sw("var(--s-slate)")}Plan's offer picked</span></div>`, "", box(0, 1222, 1080), g2), [[0, {o: 0}], [9.2, {o: 1}, .35]]);
  k.cue(8.9, "whoosh", .5);

  // =============================================================== 02 · the method (11.2 - 27.0)
  head(11.2, 13.6, 1, "So I took a <em>deeper look</em> at the data", `Rebuilt from ${R.F01.extra.spoken} raw CMS claim lines`);
  k.layout(11.25, 1.2, "framed");
  S.win(sh([[0, {o: 0, rx: 26, s: .86, y: 60}], [11.25, {o: 1, rx: 0, s: 1, y: 0}, 1.4], [27.2, {o: 0, s: .94, y: 40}, .55], [34.5, {o: 0, s: 1, y: 0}, .3], [38.6, {o: .22}, .35], [41.5, {o: 1}, .35], [47.4, {o: 1, s: .6, y: 150, rx: 0}, 1.0]]));
  k.cue(11.25, "whoosh", .8);

  head(13.8, 16.8, 1, "Step 1 · Two public <em>CMS</em> files");
  k.cursor(13.6, .55, {sel: step(1)});
  k.click(14.2);
  k.cam(14.5, .75, {sel: "#lin-a", top: true, pad: 10, zmax: 2.0});
  k.cursor(14.6, .3, {hide: true});
  callout(14.9, 16.0, "#lin-a", `${d("F01")} decided claim lines`, {side: "in"});
  k.cam(15.8, .6, {sel: "#lin-b", top: true, pad: 10, zmax: 2.0});
  callout(16.1, 16.9, "#lin-b", "CMS service-code ranges", {side: "in"});

  head(17.0, 21.4, 1, `Step 2 · Join on service code`, `${n0(R.J01.extra.rows_in)} lines in, ${n0(R.J01.extra.rows_out)} out. Nothing dropped.`);
  k.cam(16.9, .7, overview);
  k.cursor(17.0, .5, {sel: step(2)});
  k.click(17.6);
  k.cursor(17.9, .3, {hide: true});
  anim(mk("", "", Object.assign(box(0, 380, 1080, 970), {background: "var(--s-scrim)"})), show(17.8, 21.3, .35));
  const P = anim(mk("", "glass", Object.assign(box(70, 430, 940, 800), {background: "var(--s-panel)", overflow: "hidden"})), [[0, {o: 0, y: 36, s: .97}], [17.85, {o: 1, y: 0, s: 1}, .6], [21.05, {o: 0, y: -20, s: .985}, .4]]);
  const C1 = 50, C2 = 380, C3 = 580, ROW = 64, AT = 150, BT = 340;
  const t40 = "font:500 38px/1.2 var(--s-font)";
  const lab = s => `<span style="font:650 26px/1 var(--s-font);letter-spacing:.08em;text-transform:uppercase;color:var(--s-acc)">${s}</span>`;
  const colh = (s, x, y) => mk(`<span style="font:650 20px/1 var(--s-font);letter-spacing:.12em;text-transform:uppercase;color:var(--s-dim)">${s}</span>`, "", box(x, y), P);
  mk(lab("Claim line · CMS public use file"), "", box(C1, 44), P);
  colh("Dispute", C1, 104); colh("Code", C2, 104); colh("Service type", C3 + 20, 104);
  const rowA = anim(mk("", "", box(0, AT, 940, ROW), P), [[0, {o: 0, y: 14}], [18.05, {o: 1, y: 0}, .45]]);
  anim(mk("", "", Object.assign(box(24, -4, 892, ROW), {background: "rgba(99,102,241,.08)", borderRadius: "14px"}), rowA), [[0, {o: 0}], [18.55, {o: 1}, .35]]);
  mk(`<span style="${t40}">${LIN.dispute}</span>`, "", box(C1, 10), rowA);
  mk(`<span style="${t40}" class="mono">${follow.code}</span>`, "", box(C2, 10), rowA);
  anim(mk(`<span class="pill acc mono" style="font-size:36px;padding:4px 18px">${follow.code}</span>`, "", box(C2 - 20, 4), rowA), [[0, {o: 0, s: .92}], [18.6, {o: 1, s: 1}, .35]]);
  anim(mk(`<span style="display:inline-block;width:250px;height:54px;border:2px dashed rgba(100,116,139,.45);border-radius:14px"></span>`, "", box(C3 + 20, 6), rowA), [[0, {o: 0}], [18.15, {o: 1}, .3], [19.9, {o: 0}, .2]]);
  anim(mk(`<span class="pill acc" style="font-size:34px;padding:6px 20px">Emergency</span>`, "", box(C3 + 20, 6), rowA), [[0, {o: 0, s: .86}], [19.95, {o: 1, s: 1}, .4]]);
  mk(lab("Code ranges · CMS Table 14"), "", box(C1, 262), P);
  colh("Code range", C1, 320); colh("Service type", C3 + 20, 320);
  const ORDER = ["Anesthesia", "Surgery", "Radiology", "Emergency department"];
  const RR = ORDER.map(n => LIN.ranges.find(r => r.specialty === n)).filter(Boolean);
  const HIT = RR.findIndex(r => r.specialty === "Emergency department");
  anim(mk("", "", Object.assign(box(24, BT - 4, 892, ROW), {background: "rgba(99,102,241,.10)", borderRadius: "14px", boxShadow: "inset 0 0 0 2px rgba(99,102,241,.35)"}), P),
    [[0, {o: 0, y: 0}], [18.85, {o: 1}, .2], [19.0, {y: HIT * ROW}, .55], [19.6, {o: 0}, .2]]);
  anim(mk("", "", Object.assign(box(24, BT + HIT * ROW - 4, 892, ROW), {background: "rgba(99,102,241,.18)", borderRadius: "14px", boxShadow: "0 0 0 2px #6366F1"}), P), [[0, {o: 0, s: .985}], [19.5, {o: 1, s: 1}, .25]]);
  RR.forEach((r, i) => {
    const row = anim(mk("", "", box(0, BT + i * ROW, 940, ROW), P), [[0, {o: 0, y: 14}], [18.2 + i * .08, {o: 1, y: 0}, .45]]);
    const [a, b] = rng(r.range);
    mk(`<span style="${t40}" class="mono">${a} – ${b}</span>`, "", box(C1, 8), row);
    const nm = r.specialty === "Emergency department" ? "Emergency" : r.specialty;
    const dim = mk(`<span style="${t40};color:var(--s-mut)">${nm}</span>`, "", box(C3 + 20, 8), row);
    if (i === HIT) anim(dim, [[0, {o: 1}], [19.5, {o: 0}, .2]]);
    if (i === HIT) anim(mk(`<span style="${t40};color:var(--s-acc)">${nm}</span>`, "", box(C3 + 20, 8), row), [[0, {o: 0}], [19.5, {o: 1}, .25]]);
  });
  const yA = AT + ROW / 2 - 2, yB = BT + HIT * ROW + ROW / 2 - 4, XR = 862;
  mk(`<svg width="940" height="800" style="overflow:visible;position:absolute;left:0;top:0"><path d="M ${XR} ${yB} C ${XR + 58} ${yB}, ${XR + 58} ${yA}, ${XR} ${yA}" fill="none" stroke="#6366F1" stroke-width="4" stroke-linecap="round"/>
      <circle cx="${XR}" cy="${yB}" r="7" fill="#6366F1"/><circle cx="${XR}" cy="${yA}" r="7" fill="#6366F1"/></svg>`, "", box(0, 0), P);
  const JP = P.querySelector("svg path"), JC = P.querySelectorAll("svg circle"), JL = (JP.getTotalLength && JP.getTotalLength()) || 520;
  JP.style.strokeDasharray = JL.toFixed(1);
  const joinU = t => {
    const q = S.E(t, 19.6, .45);
    JP.style.strokeDashoffset = (JL * (1 - q)).toFixed(1);
    JC[0].style.opacity = S.E(t, 19.55, .15).toFixed(3); JC[1].style.opacity = S.E(t, 19.98, .15).toFixed(3);
  };
  anim(mk(`<div style="font:600 32px/1.2 var(--s-font);color:var(--s-mut)">${n0(R.J01.extra.rows_in)} in · ${n0(R.J01.extra.rows_out)} out</div>
      <div style="font:760 64px/1.05 var(--s-font);margin-top:4px;color:var(--s-ink)">${d("J01")} <span style="color:var(--s-acc)">typed</span></div>`, "glass",
    Object.assign(box(170, 618, 600), {padding: "20px 30px", textAlign: "center", background: "var(--s-panel)", boxShadow: "var(--s-ring-strong)"}), P),
    [[0, {o: 0, y: 24}], [20.3, {o: 1, y: 0}, .5]]);
  k.cue(18.6, "click"); k.cue(19.5, "click"); k.cue(20.3, "click");
  k.cam(21.2, .8, {sel: "#lin-j", z: 1.28, dy: -70});

  head(21.6, 24.0, 1, `Step 3 · Aggregate to <em>${d("F02")}</em> disputes`);
  k.cam(21.5, .6, overview);
  k.cursor(21.6, .45, {sel: step(3)});
  k.click(22.15);
  k.cursor(22.4, .3, {hide: true});
  k.cam(22.45, .8, {sel: "#lin-roll", z: 1.17, dy: -190});
  callout(22.9, 24.1, "#lin-roll", `${LIN.dispute}: ${LIN.lines.length} lines → 1 dispute`, {side: "in", dy: -84});

  head(24.2, 27.0, 1, `Result: <em>${MINE.toFixed(1)}%.</em> CMS: ${d("F04")}.`, "Rebuilt independently. Same answer.");
  k.cam(24.1, 1.0, {sel: "#kpis", pad: 20, dip: .2});
  k.js(24.5, win => { win.document.querySelectorAll("[data-countup]").forEach(e => delete e.dataset.done); win.__DASH__.countUp(); });
  mark(25.2, 26.95, "#kpis .kpi", 8);
  callout(25.4, 26.95, "#kpis .kpi", "✓ Matches CMS", {side: "bottom"});
  k.cue(25.4, "click");

  // =============================================================== 03 · the findings (27.2 - 38.4)
  head(27.2, 30.4, 2, "But 85% only counts <em>decided</em> disputes");
  head(30.6, 34.4, 2, `Every closed dispute: <em>${d("E03")}</em> won, ${d("E02")} ineligible`);
  const g5 = G(27.4, 34.4);
  const CELL = 58, GAP = 12, WX = (1080 - (10 * CELL + 9 * GAP)) / 2, WY = 420;
  const cells = [];
  for (let i = 0; i < 100; i++) cells.push(mk("", "", Object.assign(box(WX + (i % 10) * (CELL + GAP), WY + Math.floor(i / 10) * (CELL + GAP), CELL, CELL), {borderRadius: "12px"}), g5));
  anim(mk(`<div class="lab" style="text-align:center"><b style="color:var(--s-acc)">${DEC} of every 100</b> decided disputes</div>`, "", box(0, 1140, 1080), g5), [[0, {o: 0}], [28.4, {o: 1}, .35], [30.6, {o: 0}, .3]]);
  anim(mk(`<div style="display:flex;justify-content:center;gap:34px;font:600 34px/1.2 var(--s-font)"><span>${sw("var(--s-prov)")}Provider won</span><span>${sw("var(--s-excl)")}Ineligible</span><span>${sw("var(--s-slate)")}Plan won or other closure</span></div>
      <div class="lab" style="text-align:center;font-size:30px;margin-top:12px">1 square = 1% of ${n0(R.E02.extra.closed)} closed disputes</div>`, "", box(0, 1130, 1080), g5), [[0, {o: 0}], [31.4, {o: 1}, .35]]);
  const mix = (a, b, q) => a.map((v, i) => Math.round(v + (b[i] - v) * q));
  const LIGHT = document.documentElement.classList.contains("light");
  const C_P = LIGHT ? [79, 70, 229] : [99, 102, 241], C_X = [245, 158, 11], C_N = LIGHT ? [203, 213, 225] : [51, 65, 85];
  const waffleU = t => cells.forEach((el, i) => {
    const r = Math.floor(i / 10), c = i % 10;
    const kin = S.expo(Math.max(0, Math.min(1, (t - 27.5 - (r + c) * .03) / .45)));
    el.style.transform = `scale(${(.4 + .6 * kin).toFixed(3)})`; el.style.opacity = kin.toFixed(3);
    const A1 = i < DEC ? C_P : C_N, B1 = i < WON ? C_P : i >= 100 - INEL ? C_X : C_N;
    const q = S.E(t, 30.9 + (9 - r) * .055, .4);
    el.style.background = `rgb(${mix(A1, B1, q).join(",")})`;
    el.style.boxShadow = (B1 === C_X && q > .5) ? "var(--s-glow-amb)" : (i < DEC && q < .5 ? "var(--s-glow-cell)" : "none");
  });
  k.cue(30.9, "whoosh", .4);

  head(34.6, 38.4, 2, `Winning offers: <em>${x1(LO.median)}</em> to <em>${x1(HI.median)}</em> the QPA`, "Median winning offer ÷ QPA (qualifying payment amount), by service type");
  k.cam(34.4, 0, {sel: card("#of-cat"), top: true, pad: 14, zmax: 1.55});
  // a clean, purpose-built chart: one bar per service type, sweeping out, then the two ends light up
  const g8 = G(34.55, 38.45);
  const PX = 60, PY = 400, PW = 960, RH = 56, LBL = 300, BX = 340, BW = 390, MX = HI.median / 100;
  mk("", "glass", Object.assign(box(PX, PY, PW, 70 + BC.length * RH + 40), {background: "var(--s-panel)"}), g8);
  const qx = PX + BX + BW / MX;
  mk(`<div style="position:absolute;left:0;top:0;width:0;height:${BC.length * RH + 16}px;border-left:2px dashed rgba(100,116,139,.45)"></div>
      <div style="position:absolute;left:-60px;top:-34px;width:120px;text-align:center;font:600 20px/1 var(--s-font);color:var(--s-mut)">QPA = 1×</div>`, "", box(qx, PY + 64), g8);
  BC.forEach((c, i) => {
    const t0 = 34.8 + i * .07, end = i === 0 || i === BC.length - 1, w = Math.max(6, BW * (c.median / 100) / MX);
    const row = anim(mk("", "", box(PX, PY + 70 + i * RH, PW, RH), g8),
      [[0, {o: 0, y: 12}], [t0, {o: 1, y: 0}, .45]].concat(end ? [] : [[36.5, {o: .35}, .45]]));
    mk(`<span style="font:${end ? 650 : 500} 25px/1 var(--s-font);color:var(--s-ink)">${c.cat}</span>`, "", Object.assign(box(28, 15, LBL), {whiteSpace: "nowrap", overflow: "hidden", textOverflow: "ellipsis"}), row);
    mk("", "", Object.assign(box(BX, 14, BW, 28), {background: "var(--s-empty)", borderRadius: "8px"}), row);
    anim(mk("", "", Object.assign(box(BX, 14, 0, 28), {borderRadius: "8px", background: end ? "linear-gradient(90deg,#6366F1,#4F46E5)" : "var(--s-prov)"}), row),
      [[0, {o: 1, w: 0}], [t0 + .1, {w: w}, .8]]);
    anim(mk(`<span style="font:700 25px/1 var(--s-font);color:${end ? "var(--s-acc)" : "var(--s-ink)"}">${x1(c.median)}</span>`, "", box(BX + 14, 16), row),
      [[0, {o: 0, x: 0}], [t0 + .1, {x: w}, .8], [t0 + .55, {o: 1}, .3]]);
  });
  [[0, "Lowest"], [BC.length - 1, "Highest"]].forEach(([i, s]) =>
    anim(mk(`<span class="pill acc" style="font-size:20px;padding:4px 14px">${s}</span>`, "", box(PX + BX + BW + 110, PY + 70 + i * RH + 10), g8), pop(36.6 + (i ? .15 : 0))));
  k.cue(36.6, "click");

  // =============================================================== 04 · what to do (38.6 - 47.6)
  head(38.6, 41.4, 3, "Before filing: check <em>eligibility</em>", "CMS's top reasons a dispute is ruled ineligible:");
  const g6 = G(38.65, 41.4);
  ["The 90-day cooling-off period isn't over", "A state law or All-Payer Model applies"].forEach((s, i) =>
    anim(mk(`<div style="display:flex;align-items:center;gap:24px"><span style="width:56px;height:56px;border-radius:16px;background:#F59E0B;color:#1A1204;display:grid;place-items:center;font:800 34px/1 var(--s-font)">${i + 1}</span><span style="font:600 42px/1.2 var(--s-font)">${s}</span></div>`,
      "glass", Object.assign(box(80, 580 + i * 170, 920), {padding: "32px 36px"}), g6), pop(38.9 + i * .3, {x: -30})));
  k.cam(41.4, 0, {sel: "#tool .tool", pad: 16, zmax: 1.6});

  head(41.6, 44.6, 3, "Then look up <em>your</em> service and state");
  k.cursor(41.7, .45, {sel: "#t-cat", ax: .5});
  k.click(42.25);
  k.key(42.5, "ArrowDown");
  k.cursor(42.65, .4, {sel: "#t-state", ax: .5});
  k.click(43.15);
  k.key(43.4, "A"); k.key(43.58, "A"); k.key(43.76, "A");
  k.cursor(43.9, .4, {sel: "#t-go"});
  k.click(44.4);
  head(44.8, 47.6, 3, `Emergency · ${X.state}: <em>${d("X02")}</em> of ${n0(X.n)} past decisions`, "Past outcomes with the sample size, not a prediction.");
  mark(44.9, 47.5, "#t-res", 10);
  k.cursor(45.4, .3, {hide: true});

  // =============================================================== close (47.4 - 54): the dashboard settles into a product card
  head(47.9, 53.6, 3, "Live dashboard, methodology, code and data sources: on my profile.", "", {hidden: true, bar: false});
  k.cam(47.3, .9, {sel: "#kpis", top: true, pad: 40});
  const g7 = G(47.6, 55);
  anim(mk(`<div style="font:650 24px/1 var(--s-font);letter-spacing:.16em;text-transform:uppercase;color:var(--s-acc)">Healthcare analytics project</div>
      <div style="font:760 84px/1.0 var(--s-font);letter-spacing:-.035em;margin-top:20px">Inside the Federal<br>IDR Dispute System</div>`, "", Object.assign(box(0, 96, 1080), {textAlign: "center"}), g7), pop(47.7));
  [[d("F04"), "rebuilt, matches CMS"], [d("E03"), "won, of all closed disputes"], [d("E02"), "ruled ineligible"]].forEach(([v, l], i) =>
    anim(mk(`<div style="font:760 54px/1 var(--s-font);letter-spacing:-.02em;color:var(--s-acc)">${v}</div><div style="font:500 24px/1.25 var(--s-font);color:var(--s-mut);margin-top:10px">${l}</div>`,
      "glass", Object.assign(box(80 + i * 316, 330, 288), {padding: "24px 26px"}), g7), pop(48.1 + i * .1)));
  // showcase: the live dashboard in the centre (the camera keeps moving inside it), two real screens floating in front
  k.cam(49.9, 1.6, overview);
  const shot = (src, l, tp, w, r, t0) => anim(mk(`<img src="${src}" style="display:block;width:100%;border-radius:16px">`, "",
      Object.assign(box(l, tp, w), {borderRadius: "16px", background: "#fff", boxShadow: "0 30px 60px -18px rgba(30,27,75,.35), 0 0 0 1px rgba(99,102,241,.14)", overflow: "hidden"}), g7),
    [[0, {o: 0, y: 60, s: .94, r: r * 2}], [t0, {o: 1, y: 0, s: 1, r: r}, .8], [t0 + 1.6, {y: -10}, 2.2], [t0 + 3.8, {y: 0}, 2.2]]);
  shot("/video/cover/offers_c.png", 36, 690, 410, -3, 48.7);
  shot("/video/cover/tool_c.png", 636, 760, 410, 3, 49.0);
  const tag = (txt, l, tp, t0) => anim(mk(`<span class="pill" style="font-size:22px;padding:6px 16px;background:#fff;box-shadow:0 8px 20px -8px rgba(30,27,75,.3)">${txt}</span>`, "", box(l, tp), g7), pop(t0));
  tag("Offers by service type", 52, 642, 49.3);
  tag("Outcome lookup", 760, 712, 49.5);
  tag("Data lineage &amp; filters", 400, 506, 49.1);
  anim(mk(`<div style="display:flex;align-items:center;justify-content:center;gap:22px">
        <div style="width:72px;height:72px;border-radius:20px;background:#4F46E5;color:#fff;display:grid;place-items:center;font:760 30px/1 var(--s-font);letter-spacing:.02em">${initials}</div>
        <div style="text-align:left"><div style="font:700 40px/1.1 var(--s-font)">${DATA.author}${DATA.credential ? `<span style="color:var(--s-mut);font-weight:500">, ${DATA.credential}</span>` : ""}</div>
        <div style="font:450 28px/1.3 var(--s-font);color:var(--s-mut);margin-top:4px">${DATA.role} · Dashboard, methods &amp; code on my profile</div></div></div>
      <div style="font:450 21px/1.3 var(--s-font);color:var(--s-dim);margin-top:26px;text-align:center">Not legal or billing advice. Views are my own. Based on public CMS data.</div>`, "",
    Object.assign(box(0, 1110, 1080), {}), g7), pop(48.9));
  k.cue(47.6, "resolve");
  const SIG = document.getElementById("sig"); if (SIG) anim(SIG, [[0, {o: 1}], [47.5, {o: 0}, .4]]);

  const EP = S.episode(54 + OFF);
  const frame0 = EP.frame;
  EP.frame = t => { const o = frame0(t); chipU(t - OFF); waffleU(t - OFF); joinU(t - OFF); return o; };
  window.EPISODE = EP;
})();
