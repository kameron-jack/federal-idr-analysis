/* Series engine: the launch-film layer that sits on top of the motion kit. Reused by every episode.
 *
 *   const S = SERIES.create(k, {chapters: ["The hook", "What is IDR", ...]})
 *   S.head(t0, t1, chapterIndex, html, sub)   kinetic headline (word-by-word reveal) + chapter bar; also the caption track
 *   S.mk(html, cls, style, parent)            make an element in the fx layer (stage coords)
 *   S.anim(el, keys)                          keyframes [[0,{o,x,y,s,c,w,rx}], [t, {...}, dur], ...] (eased, 0.5 s default)
 *   S.show(a, b, f)                           keys for: fade in at a, out at b
 *   S.count(el, t0, dur, to, fmt)             count-up that lands exactly on `to`
 *   S.callout(t0, t1, sel, html, {side, dx, dy})  label chip anchored to a page element (follows the camera)
 *   S.mark(t0, t1, sel, pad)                  glowing outline around a page element
 *   S.win(keys)                               3D transform keys for the app window ({rx, s, y, o})
 *   S.episode(total)                          the object the renderer drives (window.EPISODE)
 * Everything is a pure function of t, so renders are deterministic.
 */
(function () {
  "use strict";
  const clamp = v => Math.max(0, Math.min(1, v));
  const ease = x => x < .5 ? 4 * x * x * x : 1 - Math.pow(-2 * x + 2, 3) / 2;      // in-out cubic
  const expo = x => x >= 1 ? 1 : 1 - Math.pow(2, -10 * x);                           // out-expo, for reveals
  const E = (t, a, d) => ease(clamp((t - a) / d));

  function create(k, opts) {
    const stage = document.getElementById("stage");
    const CH = opts.chapters;
    // background: dot grid and two slow glows
    const bg = document.createElement("div"); bg.id = "bg";
    bg.innerHTML = '<div class="grid"></div><div class="glow a"></div><div class="glow b"></div>';
    stage.insertBefore(bg, stage.firstChild);
    const fx = document.createElement("div"); fx.id = "fx"; stage.appendChild(fx);
    const hud = document.createElement("div"); hud.id = "hud"; stage.appendChild(hud);
    bg.insertAdjacentHTML("beforeend", '<div class="vig"></div>');
    const glowA = bg.querySelector(".glow.a"), glowB = bg.querySelector(".glow.b");
    // signature: always on screen, so the film stays attributable wherever it travels
    const grain = document.createElement("div"); grain.id = "grain"; stage.appendChild(grain);
    if (opts.signature) {
      const sg = document.createElement("div"); sg.id = "sig";
      sg.innerHTML = `<div class="mono">${opts.signature.mono}</div><span>${opts.signature.name}${opts.signature.cred ? `<span class="cr">, ${opts.signature.cred}</span>` : ""}</span>`;
      stage.appendChild(sg);
      if (opts.signature.tag) { const s2 = document.createElement("div"); s2.id = "sig2"; s2.textContent = opts.signature.tag; stage.appendChild(s2); }
    }

    const A = [], U = [], HEADS = [];
    const DEF = {x: 0, y: 0, s: 1, o: 0, c: 1, w: null, rx: 0, r: 0};
    function mk(html, cls, st, parent) {
      const el = document.createElement("div");
      el.className = "a " + (cls || "");
      el.innerHTML = html;
      Object.assign(el.style, st || {});
      (parent || fx).appendChild(el);
      return el;
    }
    const anim = (el, keys) => { A.push({el, keys}); return el; };
    function stateAt(keys, t) {
      const s = Object.assign({}, DEF, keys[0][1]);
      for (let i = 1; i < keys.length; i++) {
        const [k0, p, d] = keys[i];
        const e = E(t, k0, d == null ? .5 : d);
        if (e <= 0) break;
        for (const q in p) s[q] = s[q] + (p[q] - s[q]) * e;
      }
      return s;
    }
    function apply(el, s) {
      el.style.opacity = s.o.toFixed(3);
      el.style.visibility = s.o < .002 ? "hidden" : "";
      el.style.transform = `translate(${s.x.toFixed(2)}px, ${s.y.toFixed(2)}px) scale(${s.s.toFixed(4)})` + (s.r ? ` rotate(${s.r.toFixed(2)}deg)` : "");
      if (s.w != null) el.style.width = s.w.toFixed(2) + "px";
      el.style.clipPath = s.c < 1 ? `inset(0 ${((1 - s.c) * 100).toFixed(2)}% 0 0)` : "";
    }
    const box = (l, t, w, h) => ({left: l + "px", top: t + "px", width: w == null ? "" : w + "px", height: h == null ? "" : h + "px"});
    const show = (a, b, f = .45) => [[0, {o: 0}], [a, {o: 1}, f], [b, {o: 0}, f]];

    // ---------------------------------------------------------------- chapter bar + kinetic headlines
    const chap = document.createElement("div"); chap.className = "chap"; hud.appendChild(chap);
    const prog = document.createElement("div"); prog.className = "prog"; prog.innerHTML = CH.map(() => "<i><b></b></i>").join(""); hud.appendChild(prog);
    const bars = [...prog.querySelectorAll("b")];
    function head(t0, t1, ci, html, sub, o = {}) {
      const el = document.createElement("div"); el.className = "head " + (o.cls || "");
      Object.assign(el.style, o.style || {});
      if (o.hidden) el.style.display = "none";
      // wrap each word (outside tags) in a mask so it can rise into place
      let wi = 0;
      const words = html.replace(/(<[^>]+>)|([^\s<]+)/g, (m, tag, w) => tag ? tag : `<span class="w"><span data-i="${wi++}">${w}</span></span>`);
      el.innerHTML = `<div class="h">${words}</div>${sub ? `<div class="sub">${sub}</div>` : ""}`;
      hud.appendChild(el);
      const ws = [...el.querySelectorAll(".w > span")], sb = el.querySelector(".sub");
      HEADS.push({t0, t1, ci, html, sub, el, ws, sb, st: o.stagger || .045, bar: o.bar !== false});
      return el;
    }
    function renderHud(t) {
      let ci = -1;
      for (const h of HEADS) {
        const on = t >= h.t0 - .05 && t < h.t1 + .4;
        h.el.style.visibility = on ? "" : "hidden";
        if (!on) continue;
        if (t < h.t1 && h.bar) ci = h.ci;
        const out = E(t, h.t1, .35);
        h.el.style.opacity = (1 - out).toFixed(3);
        h.el.style.transform = `translateY(${(-out * 24).toFixed(1)}px)`;
        h.ws.forEach((w, i) => { const k = expo(clamp((t - h.t0 - i * h.st) / .55)); w.style.transform = `translateY(${((1 - k) * 105).toFixed(1)}%)`; });
        if (h.sb) { const k = E(t, h.t0 + .25 + h.ws.length * h.st, .5); h.sb.style.opacity = k.toFixed(3); h.sb.style.transform = `translateY(${((1 - k) * 14).toFixed(1)}px)`; }
      }
      // chapter label + progress (each chapter's bar fills across its own span)
      const spans = CH.map((_, i) => { const hs = HEADS.filter(h => h.ci === i && h.bar); return hs.length ? [Math.min(...hs.map(h => h.t0)), Math.max(...hs.map(h => h.t1))] : null; });
      const cur = ci >= 0 ? ci : (() => { let c = -1; spans.forEach((s, i) => { if (s && t >= s[0]) c = i; }); return c; })();
      const HB = HEADS.filter(h => h.bar); const vis = HB.length && t >= Math.min(...HB.map(h => h.t0)) && t < Math.max(...HB.map(h => h.t1)) + .2;
      chap.style.opacity = prog.style.opacity = vis && cur >= 0 ? "1" : "0";
      if (cur >= 0 && chap.dataset.c !== String(cur)) { chap.dataset.c = cur; chap.innerHTML = `<span class="n">${String(cur + 1).padStart(2, "0")}</span>${CH[cur]}`; }
      bars.forEach((b, i) => { const s = spans[i]; const k = !s ? 0 : clamp((t - s[0]) / Math.max(.1, s[1] - s[0])); b.style.transform = `scaleX(${k.toFixed(3)})`; });
    }

    // ---------------------------------------------------------------- page-anchored overlays
    function callout(t0, t1, sel, html, o = {}) {
      const el = mk(`<i></i><span>${html}</span>`, "callout", {}, hud);
      U.push(t => {
        const k = Math.min(E(t, t0, .4), 1 - E(t, t1, .3));
        if (k <= 0) { el.style.visibility = "hidden"; return; }
        const r = k_.rect(sel); if (!r) { el.style.visibility = "hidden"; return; }
        el.style.visibility = "";
        const side = o.side || "top", bw = el.offsetWidth, bh = el.offsetHeight;
        let x = r.x + r.w / 2 - bw / 2, y = side === "top" ? r.y - bh - 18 : r.y + r.h + 18;
        if (side === "right") { x = r.x + r.w + 18; y = r.y + r.h / 2 - bh / 2; }
        if (side === "left") { x = r.x - bw - 18; y = r.y + r.h / 2 - bh / 2; }
        if (side === "in") { x = Math.max(r.x, 60) + 20; y = Math.max(r.y, 430) + 18; }
        x = Math.max(48, Math.min(1080 - 48 - bw, x + (o.dx || 0))); y += o.dy || 0;
        el.style.left = x.toFixed(1) + "px"; el.style.top = y.toFixed(1) + "px";
        el.style.opacity = k.toFixed(3); el.style.transform = `translateY(${((1 - k) * 12).toFixed(1)}px) scale(${(.96 + .04 * k).toFixed(3)})`;
      });
    }
    function mark(t0, t1, sel, pad = 10) {
      const el = mk("", "hl", {}, hud);
      U.push(t => {
        const k = Math.min(E(t, t0, .35), 1 - E(t, t1, .3));
        if (k <= 0) { el.style.visibility = "hidden"; return; }
        const r = k_.rect(sel); if (!r) { el.style.visibility = "hidden"; return; }
        const p = pad + (1 - k) * 10;
        Object.assign(el.style, {visibility: "", left: r.x - p + "px", top: r.y - p + "px", width: r.w + 2 * p + "px", height: r.h + 2 * p + "px", opacity: k.toFixed(3)});
      });
    }
    function count(el, t0, dur, to, fmt) { U.push(t => { el.textContent = fmt(to * expo(clamp((t - t0) / dur))); }); }
    let WK = null;
    const winKeys = keys => { WK = keys; };
    const k_ = k;

    function frame(t) {
      const out = k.frame(t);
      // background drift
      glowA.style.transform = `translate(${(-180 + 120 * Math.sin(t / 9)).toFixed(1)}px, ${(-260 + 80 * Math.cos(t / 11)).toFixed(1)}px)`;
      grain.style.transform = `translate(${(Math.floor(t * 24) * 37 % 200) - 100}px, ${(Math.floor(t * 24) * 53 % 200) - 100}px)`;
      glowB.style.transform = `translate(${(520 + 100 * Math.cos(t / 10)).toFixed(1)}px, ${(640 + 90 * Math.sin(t / 8)).toFixed(1)}px)`;
      if (WK) { const s = stateAt(WK, t); k.window.style.transform = `perspective(2200px) translateY(${s.y.toFixed(1)}px) rotateX(${s.rx.toFixed(2)}deg) scale(${s.s.toFixed(4)})`; k.window.style.opacity = s.o.toFixed(3); }
      for (const {el, keys} of A) apply(el, stateAt(keys, t));
      for (const f of U) f(t);
      renderHud(t);
      return out;
    }
    function episode(total) {
      k.finish(total);
      const plain = h => h.replace(/<[^>]+>/g, "").replace(/&nbsp;/g, " ");
      const caps = [];
      HEADS.slice().sort((a, b) => a.t0 - b.t0).forEach(h => { caps.push({t: h.t0, eb: CH[h.ci], html: plain(h.html) + (h.sub ? (/[.!?:]$/.test(plain(h.html).trim()) ? " " : ". ") + plain(h.sub) : "")}); caps.push({t: h.t1 + .3, eb: CH[h.ci], html: ""}); });
      caps.sort((a, b) => a.t - b.t);
      // drop the blank that sits under the next caption's start
      const captions = caps.filter((c, i) => c.html || !caps.some((d, j) => j !== i && d.html && Math.abs(d.t - c.t) < .35));
      return {rect: k.rect, total, captions, ready: k.ready, frame, heads: HEADS.map(h => ({t0: h.t0, t1: h.t1, chapter: CH[h.ci], text: plain(h.html), sub: h.sub ? plain(h.sub) : ""}))};
    }
    return {mk, anim, show, box, head, callout, mark, count, win: winKeys, episode, fx, hud, E, expo};
  }
  window.SERIES = {create};
})();
