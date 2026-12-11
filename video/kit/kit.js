/* Product-demo motion kit.
 *
 * Films a real web page (in a same-origin iframe) the way a screen-recorded product demo is edited:
 * a camera that scrolls and zooms the live page, a cursor that moves to real elements and clicks them (the kit
 * dispatches mouse, pointer, input and change events to the element under the cursor, so the page's own handlers
 * do the work: hovers, toggles, filters, typing), a focus ring that tracks an element,
 * captions, and an end card. Nothing on the page is mocked: every state shown is a state the page reached.
 *
 * Time is explicit. The renderer calls KIT.frame(t) for t = 0, 1/fps, 2/fps ... in order; the page's own clock,
 * timers and CSS animations are stepped by the renderer in lockstep, so every render is identical.
 *
 * Episode API (all times in seconds):
 *   const k = KIT.create({W, H, src, vw, title, layouts})
 *   k.head(t, eyebrow, html)          caption; swaps with a short slide
 *   k.cam(t, dur, target)             camera move; target {sel, pad, zmax, zmin, top, fixed, dx, dy, dip} or {z, x, y} (page coords);
 *                                     dip pulls back mid-move (0.2 = 20% wider at the midpoint), the cut between two sections
 *   k.layout(t, dur, name)            move/resize the app window between named layouts
 *   k.cursor(t, dur, target)          move the cursor to {sel, ax, ay} (fraction of the element box), or {hide:true}/{show:true}
 *   k.click(t) / k.down(t) / k.up(t)  mouse buttons at the cursor
 *   k.tap(t)                          the cursor's press animation and sound only (native controls whose popups can't be filmed:
 *                                     pair it with k.key(t, "ArrowDown"), which steps a focused select like the keyboard does)
 *   k.type(t, text, cps)              keyboard input, one character at a time
 *   k.key(t, name)                    one key press (e.g. Escape)
 *   k.js(t, fn)                       run fn(win, doc) inside the page (for native controls the renderer can't draw, e.g. a select's popup)
 *   k.ring(t0, t1, sel, pad)          focus ring that tracks an element
 *   k.scroll(t, dur, sel, to)         scroll an inner scroll container (e.g. a side panel) to a child selector or a pixel offset
 *   k.title(t0, t1, html)             opening title block: children reveal in sequence from t0, the block leaves at t1
 *   k.end(t, html)                    end card
 *   k.cue(t, kind, arg)               sound cue (clicks, keys and large camera moves add their own)
 *   k.rect(sel)                       stage-space box of a page element in the current frame (anchor overlays to the page)
 */
(function () {
  "use strict";
  const cl = (x, a = 0, b = 1) => Math.min(b, Math.max(a, x));
  const P = (t, a, d) => d <= 0 ? (t >= a ? 1 : 0) : cl((t - a) / d);
  const lerp = (a, b, k) => a + (b - a) * k;
  // Ease: a fast-start, soft-landing curve close to the ones UI frameworks use for navigation.
  const E = {
    move: x => x < .5 ? 8 * x * x * x * x : 1 - Math.pow(-2 * x + 2, 4) / 2,
    out: x => 1 - Math.pow(1 - x, 3),
    outq: x => 1 - Math.pow(1 - x, 5),
  };
  const ARROW = `<svg width="30" height="30" viewBox="0 0 30 30"><path d="M3 2.5 L3 23.5 L8.6 18.4 L12.4 27 L16.2 25.3 L12.5 16.9 L20 16.9 Z" fill="#0B1220" stroke="#fff" stroke-width="1.8" stroke-linejoin="round"/></svg>`;

  function create(o) {
    const W = o.W, H = o.H, VW = o.vw, LAY = o.layouts;
    const stage = document.getElementById("stage");
    stage.style.width = W + "px"; stage.style.height = H + "px";
    document.documentElement.style.width = document.body.style.width = W + "px";
    stage.innerHTML = `<div class="cap" id="capA"><div class="eb"></div><div class="tx"></div></div><div class="cap" id="capB"><div class="eb"></div><div class="tx"></div></div>
      <div id="win"><div class="bar"><i></i><i></i><i></i><span>${o.title || ""}</span></div><div class="vp"><iframe id="app" src="${o.src}" scrolling="no"></iframe><div class="ov"></div></div></div>
      <div id="title"></div><div id="end"></div><div id="cursor">${ARROW}<i class="rip"></i></div>${o.progress ? '<div id="prog"></div>' : ""}`;
    const win = stage.querySelector("#win"), vp = win.querySelector(".vp"), ifr = win.querySelector("iframe"), ov = win.querySelector(".ov");
    const cur = stage.querySelector("#cursor"), rip = cur.querySelector(".rip"), endEl = stage.querySelector("#end"), titleEl = stage.querySelector("#title"), prog = stage.querySelector("#prog");
    const caps = [stage.querySelector("#capA"), stage.querySelector("#capB")];
    const L0 = LAY[o.layout || Object.keys(LAY)[0]];
    // the iframe's own viewport height is fixed (resizing it would re-lay-out the page mid-shot)
    const VH = Math.round((L0[3] - 40) / (L0[2] / VW));
    ifr.style.width = VW + "px"; ifr.style.height = VH + "px";

    const T = {titles: [], heads: [], cams: [], lays: [], curs: [], btn: [], types: [], jss: [], rings: [], ends: [], cues: [], scrolls: [], keys: []};
    const api = {
      W, H, VW, VH, iframe: ifr, captions: T.heads,
      head: (t, eb, html, step) => T.heads.push({t, eb, html, step}),
      cam: (t, dur, target) => T.cams.push({t, dur, target}),
      layout: (t, dur, name) => T.lays.push({t, dur, name}),
      cursor: (t, dur, target) => T.curs.push({t, dur, target}),
      click: t => T.btn.push({t, kind: "click"}),
      down: t => T.btn.push({t, kind: "down"}),
      up: t => T.btn.push({t, kind: "up"}),
      tap: t => T.btn.push({t, kind: "tap"}),
      type: (t, text, cps = 18) => T.types.push({t, text, cps}),
      key: (t, name) => T.keys.push({t, name}),
      js: (t, fn) => T.jss.push({t, fn}),
      ring: (t0, t1, sel, pad = 8) => T.rings.push({t0, t1, sel, pad}),
      scroll: (t, dur, sel, to) => T.scrolls.push({t, dur, sel, to}),
      title: (t0, t1, html) => T.titles.push({t: t0, t1, html}),
      end: (t, html) => T.ends.push({t, html}),
      cue: (t, kind, arg) => T.cues.push({t, kind, arg}),
      total: 0,
      ready: null,
      frame: null,
    };
    const byT = a => a.sort((x, y) => x.t - y.t);

    // ------------------------------------------------------------ state
    const S = {lay: L0.slice(), cam: {scroll: 0, cx: VW / 2, cy: VH / 2, z: 1}, cur: [W * .62, H * .78], curVis: 0, prevT: -1};
    const app = () => ifr.contentWindow, doc = () => ifr.contentDocument;
    const docH = () => doc().documentElement.scrollHeight;
    const base = () => (S.lay[2]) / VW;                       // iframe px -> stage px at zoom 1
    const vpW = () => S.lay[2], vpH = () => S.lay[3] - 40;
    const q = sel => typeof sel === "string" ? doc().querySelector(sel) : (typeof sel === "function" ? sel(doc()) : sel);

    function clampCam(c) {
      const s = base() * c.z, hw = vpW() / (2 * s), hh = vpH() / (2 * s);
      c.scroll = cl(c.scroll, 0, Math.max(0, docH() - VH));
      c.cx = cl(c.cx, hw, VW - hw); c.cy = cl(c.cy, hh, VH - hh);
      return c;
    }
    function resolveCam(tg) {
      const c = {...S.cam};
      if (tg.z != null) c.z = tg.z;
      if (tg.sel) {
        const el = q(tg.sel); if (!el) throw new Error("camera target not found: " + tg.sel);
        // pageTop: measure the element where it sits with the page scrolled to the top (a sticky element measured
        // mid-page would be read at its stuck position)
        const sy0 = app().scrollY; if (tg.pageTop) app().scrollTo({top: 0, behavior: "instant"});
        const r = el.getBoundingClientRect(), pad = tg.pad == null ? 28 : tg.pad, sy = app().scrollY;
        if (tg.pageTop) app().scrollTo({top: sy0, behavior: "instant"});
        // fit the element; a top-aligned target fits by width only (tall cards are read from the top down)
        if (tg.z == null) c.z = cl((tg.top ? vpW() / (r.width + 2 * pad) : Math.min(vpW() / (r.width + 2 * pad), vpH() / (r.height + 2 * pad))) / base(), tg.zmin || 1, tg.zmax || 2.4);
        const s = base() * c.z;
        if (tg.fixed) { c.scroll = sy; c.cx = r.left + r.width / 2; c.cy = r.top + r.height / 2; }
        else {
          const top = r.top + sy, mid = top + r.height / 2;
          const fy = tg.top ? top - pad + vpH() / (2 * s) : mid;      // focus point in page coords
          c.scroll = cl(fy - VH / 2, 0, Math.max(0, docH() - VH)); c.cx = r.left + r.width / 2; c.cy = fy - c.scroll;
          // keep a sticky header (o.sticky) above the shot: scroll the page less and look lower in the viewport,
          // so the camera frames the same content without the stuck bar covering it
          const st = o.sticky && doc().querySelector(o.sticky);
          if (st && !st.contains(el)) {
            const hb = st.getBoundingClientRect().height + 2, visTop = c.cy - vpH() / (2 * s);
            if (visTop < hb) { const sh = Math.min(hb - visTop, c.scroll); c.scroll -= sh; c.cy += sh; }
          }
        }
      }
      if (tg.x != null) c.cx = tg.x;
      if (tg.y != null) { c.scroll = cl(tg.y - VH / 2, 0, Math.max(0, docH() - VH)); c.cy = tg.y - c.scroll; }
      c.cx += tg.dx || 0; c.cy += tg.dy || 0;
      return clampCam(c);
    }
    // iframe viewport coords -> stage coords
    const toStage = (x, y) => { const s = base() * S.cam.z; return [S.lay[0] + vpW() / 2 + (x - S.cam.cx) * s, S.lay[1] + 40 + vpH() / 2 + (y - S.cam.cy) * s]; };
    const fromStage = (x, y) => { const s = base() * S.cam.z; return [S.cam.cx + (x - S.lay[0] - vpW() / 2) / s, S.cam.cy + (y - S.lay[1] - 40 - vpH() / 2) / s]; };
    const toVp = (x, y) => { const s = base() * S.cam.z; return [vpW() / 2 + (x - S.cam.cx) * s, vpH() / 2 + (y - S.cam.cy) * s]; };
    const elPoint = (tg) => { const el = q(tg.sel); if (!el) throw new Error("cursor target not found: " + tg.sel); const r = el.getBoundingClientRect();
      return toStage(r.left + r.width * (tg.ax == null ? .5 : tg.ax) + (tg.dx || 0), r.top + r.height * (tg.ay == null ? .5 : tg.ay) + (tg.dy || 0)); };

    // segments resolve lazily, when their start time is first reached (the page has changed by then)
    function seg(list, t, resolve, apply) {
      let a = null; for (const s of list) if (t >= s.t) a = s;
      if (!a) return;
      if (!a.res) a.res = resolve(a);
      apply(a, a.dur > 0 ? P(t, a.t, a.dur) : 1);
    }

    function renderCaption(t) {
      let i = -1; T.heads.forEach((h, j) => { if (t >= h.t) i = j; });
      // A and B alternate so the outgoing caption can leave while the next arrives
      caps.forEach((c, n) => {
        const j = i - ((i - n) % 2 + 2) % 2;               // most recent head index with parity n
        const h = T.heads[j];
        if (!h || (!h.eb && !h.html)) { c.style.opacity = 0; return; }
        if (c.dataset.j !== String(j)) { c.dataset.j = j; c.querySelector(".eb").innerHTML = `<i></i>${h.eb}${h.step ? ` <span class="step">· ${h.step}</span>` : ""}`; c.querySelector(".tx").innerHTML = h.html; }
        const top = o.capTop || 78;
        if (j === i) { const k = E.out(P(t, h.t + .08, .38)); c.style.opacity = k; c.style.transform = `translateY(${(1 - k) * 18}px)`; c.style.top = top + "px"; }
        else { const nx = T.heads[j + 1], k = nx ? E.out(P(t, nx.t, .2)) : 0; c.style.opacity = 1 - k; c.style.transform = `translateY(${-k * 10}px)`; c.style.top = top + "px"; }
      });
    }

    // ------------------------------------------------------------ input, delivered as DOM events to the page under the cursor
    function input(out) {
      const D = doc(), W2 = app();
      if (!out.mouse && S.hover) {   // the cursor left the frame: the element under it gets its leave events (tooltips close)
        const o = {bubbles: true, cancelable: true, composed: true, view: W2, relatedTarget: null};
        ["pointerout", "pointerleave", "mouseout", "mouseleave"].forEach(n => S.hover.dispatchEvent(new (n.startsWith("pointer") ? W2.PointerEvent : W2.MouseEvent)(n, {...o, bubbles: !n.endsWith("leave")})));
        S.hover = null; S.lastIn = null;
      }
      if (out.mouse) {
        const [x, y] = fromStage(out.mouse[0], out.mouse[1]);
        const el = D.elementFromPoint(x, y), o = {bubbles: true, cancelable: true, composed: true, clientX: x, clientY: y, view: W2, button: 0, buttons: S.held ? 1 : 0};
        const moved = !S.lastIn || Math.abs(S.lastIn[0] - x) + Math.abs(S.lastIn[1] - y) > .3;
        S.lastIn = [x, y];
        if (el !== S.hover) { if (S.hover) S.hover.dispatchEvent(new W2.MouseEvent("mouseout", {...o, relatedTarget: el})); if (el) el.dispatchEvent(new W2.MouseEvent("mouseover", o)); S.hover = el; }
        if (el && moved) { el.dispatchEvent(new W2.PointerEvent("pointermove", o)); el.dispatchEvent(new W2.MouseEvent("mousemove", o)); }
        if (el && (out.down || out.click)) {
          el.dispatchEvent(new W2.PointerEvent("pointerdown", {...o, buttons: 1})); el.dispatchEvent(new W2.MouseEvent("mousedown", {...o, buttons: 1}));
          const f = el.closest("input, textarea, select, button, a, summary, [tabindex]"); if (f) f.focus({preventScroll: true});
          S.held = true; S.downEl = el;
        }
        const rng = S.held && S.downEl && S.downEl.matches && S.downEl.matches("input[type=range]") ? S.downEl : null;
        if (rng) { const r = rng.getBoundingClientRect(), lo = +rng.min, hi = +rng.max, st = +rng.step || 1;
          const v = Math.round((lo + cl((x - r.left) / r.width) * (hi - lo)) / st) * st; if (+rng.value !== v) { rng.value = v; rng.dispatchEvent(new W2.Event("input", {bubbles: true})); } }
        if (out.click || out.up) {
          const tg = S.downEl || el;
          if (tg) { tg.dispatchEvent(new W2.PointerEvent("pointerup", o)); tg.dispatchEvent(new W2.MouseEvent("mouseup", o));
            if (rng) rng.dispatchEvent(new W2.Event("change", {bubbles: true}));
            else if (out.click && tg === el) tg.dispatchEvent(new W2.MouseEvent("click", o)); }
          S.held = false; S.downEl = null;
        }
      }
      const ae = D.activeElement;
      for (const ch of out.type) { if (ae && "value" in ae) { ae.value += ch; ae.dispatchEvent(new W2.InputEvent("input", {bubbles: true, data: ch, inputType: ch === "\n" ? "insertLineBreak" : "insertText"})); } }
      for (const name of out.keys) {
        if (ae && ae.tagName === "SELECT" && (name === "ArrowDown" || name === "ArrowUp")) {
          const i = cl(ae.selectedIndex + (name === "ArrowDown" ? 1 : -1), 0, ae.options.length - 1);
          if (i !== ae.selectedIndex) { ae.selectedIndex = i; ae.dispatchEvent(new W2.Event("input", {bubbles: true})); ae.dispatchEvent(new W2.Event("change", {bubbles: true})); }
        } else if (ae && ae.tagName === "SELECT" && name.length === 1) {
          // type-ahead, as a focused native select does: jump to the next option whose label starts with the letter
          const n = ae.options.length, ch = name.toLowerCase();
          for (let k = 1; k <= n; k++) { const j = (ae.selectedIndex + k) % n;
            if (ae.options[j].text.trim().toLowerCase().startsWith(ch)) { ae.selectedIndex = j; ae.dispatchEvent(new W2.Event("input", {bubbles: true})); ae.dispatchEvent(new W2.Event("change", {bubbles: true})); break; } }
        } else (ae || D).dispatchEvent(new W2.KeyboardEvent("keydown", {key: name, bubbles: true}));
      }
    }

    function frame(t) {
      const out = {mouse: null, click: false, down: false, up: false, type: "", keys: [], cues: []};
      const prev = S.prevT; S.prevT = t;
      const fired = (x) => x > prev && x <= t;
      // window layout
      seg(T.lays, t, s => ({from: S.lay.slice(), to: LAY[s.name]}), (s, k) => { const e = E.move(k); S.lay = s.res.from.map((v, i) => lerp(v, s.res.to[i], e)); });
      const [lx, ly, lw, lh] = S.lay;
      Object.assign(win.style, {left: lx + "px", top: ly + "px", width: lw + "px", height: lh + "px", borderRadius: (o.radius == null ? 18 : o.radius) + "px"});
      // page-side actions due this frame
      T.jss.forEach(a => { if (fired(a.t)) a.fn(app(), doc()); });
      // inner scroll containers
      T.scrolls.forEach(sc => { if (t < sc.t) return; const el = q(sc.sel); if (!el) return;
        if (!sc.res) { const tgt = typeof sc.to === "number" ? sc.to : (() => { const c = q(sc.to); return c ? el.scrollTop + c.getBoundingClientRect().top - el.getBoundingClientRect().top - 12 : 0; })();
          sc.res = {from: el.scrollTop, to: Math.max(0, Math.min(tgt, el.scrollHeight - el.clientHeight))}; }
        if (t <= sc.t + sc.dur + .05) el.scrollTop = lerp(sc.res.from, sc.res.to, E.move(P(t, sc.t, sc.dur))); });
      // camera
      seg(T.cams, t, s => { const from = {...S.cam}, to = resolveCam(s.target);
          const dist = Math.hypot((to.scroll + to.cy) - (from.scroll + from.cy), to.cx - from.cx) * base() + Math.abs(Math.log(to.z / from.z)) * 400;
          if (dist > 260 && s.dur > .3) out.cues.push({t: s.t, kind: "whoosh", arg: Math.min(1, dist / 1400)});
          return {from, to, dip: s.target.dip || 0}; },
        (s, k) => { const e = E.move(k), f = s.res.from, g = s.res.to;
          S.cam = clampCam({scroll: lerp(f.scroll, g.scroll, e), cx: lerp(f.cx, g.cx, e), cy: lerp(f.cy, g.cy, e), z: Math.exp(lerp(Math.log(f.z), Math.log(g.z), e) - s.res.dip * Math.sin(Math.PI * e))}); });
      const c = S.cam, s = base() * c.z;
      if (Math.abs(app().scrollY - c.scroll) > .25) app().scrollTo({top: c.scroll, behavior: "instant"});
      ifr.style.transform = `translate(${vpW() / 2 - c.cx * s}px,${vpH() / 2 - c.cy * s}px) scale(${s})`;
      // focus rings, tracked every frame
      T.rings.forEach((r, i) => {
        let el = ov.children[i]; if (!el) { el = document.createElement("div"); el.className = "ring"; ov.appendChild(el); }
        const k = Math.min(E.out(P(t, r.t0, .28)), 1 - E.out(P(t, r.t1, .22)));
        if (k <= 0 || t < r.t0) { el.style.opacity = 0; return; }
        const n = q(r.sel); if (!n) { el.style.opacity = 0; return; }
        const b = n.getBoundingClientRect(), [x0, y0] = toVp(b.left, b.top), [x1, y1] = toVp(b.right, b.bottom), p = r.pad + (1 - k) * 6;
        Object.assign(el.style, {left: x0 - p + "px", top: y0 - p + "px", width: x1 - x0 + 2 * p + "px", height: y1 - y0 + 2 * p + "px", opacity: k});
      });
      // cursor
      seg(T.curs, t, sg => ({from: S.cur.slice(), vis: S.curVis}), (sg, k) => {
        const tg = sg.target;
        if (tg.hide) { S.curVis = sg.res.vis * (1 - E.out(k)); return; }
        if (tg.show) { S.curVis = Math.max(sg.res.vis, E.out(k)); }
        else S.curVis = Math.max(sg.res.vis, E.out(P(k, 0, .35)));
        const to = tg.sel ? elPoint(tg) : (tg.x != null ? [tg.x, tg.y] : sg.res.from), e = E.move(k);
        const f = sg.res.from, d = Math.hypot(to[0] - f[0], to[1] - f[1]), arc = Math.sin(Math.PI * e) * Math.min(60, d * .12);
        const nx = -(to[1] - f[1]) / (d || 1), ny = (to[0] - f[0]) / (d || 1);
        S.cur = [lerp(f[0], to[0], e) + nx * arc, lerp(f[1], to[1], e) + ny * arc];
      });
      let press = 0, rk = -1;
      T.btn.forEach(b => {
        if (fired(b.t)) { if (b.kind !== "tap") out[b.kind] = true; out.cues.push({t: b.t, kind: b.kind === "up" ? "release" : "click"}); }
        if (b.kind !== "up" && t >= b.t && t < b.t + .5) { press = Math.max(press, 1 - P(t, b.t, .16)); rk = P(t, b.t, .45); }
      });
      const held = (() => { let h = false; T.btn.forEach(b => { if (t >= b.t) h = b.kind === "down" ? true : b.kind === "up" ? false : h; }); return h; })();
      cur.style.opacity = S.curVis;
      cur.style.transform = `translate(${S.cur[0] - 3}px,${S.cur[1] - 3}px)`;
      cur.querySelector("svg").style.transform = `scale(${held ? .88 : 1 - .12 * press})`;
      if (rk >= 0 && rk < 1) { const r = 10 + 34 * E.out(rk); Object.assign(rip.style, {width: r + "px", height: r + "px", opacity: (1 - rk) * .8}); } else rip.style.opacity = 0;
      out.mouse = S.curVis > 0.01 ? [Math.round(S.cur[0] * 100) / 100, Math.round(S.cur[1] * 100) / 100] : null;
      // keyboard
      T.types.forEach(ty => { for (let i = 0; i < ty.text.length; i++) { const at = ty.t + i / ty.cps; if (fired(at)) { out.type += ty.text[i]; out.cues.push({t: at, kind: "key"}); } } });
      T.keys.forEach(kk => { if (fired(kk.t)) { out.keys.push(kk.name); out.cues.push({t: kk.t, kind: "key"}); } });
      input(out);
      // the page's CSS animations and transitions run on the stepped clock: pause each and set its time explicitly
      const now = app().performance.now();
      for (const an of doc().getAnimations()) { if (an._k == null) { an._k = now - (an.currentTime || 0); an.pause(); } an.currentTime = Math.max(0, now - an._k); }
      // captions, end card, explicit cues
      renderCaption(t);
      let en = null; T.ends.forEach(e => { if (t >= e.t) en = e; });
      if (en) { if (endEl.dataset.t !== String(en.t)) { endEl.dataset.t = en.t; endEl.innerHTML = en.html; }
        [...endEl.children].forEach((ch, i) => { const k = E.out(P(t, en.t + .1 + i * .09, .5)); ch.style.opacity = k; ch.style.transform = `translateY(${(1 - k) * 16}px)`; });
        endEl.style.opacity = 1; endEl.style.top = (o.endTop || 120) + "px"; }
      else endEl.style.opacity = 0;
      let ti = null; T.titles.forEach(x => { if (t >= x.t) ti = x; });
      if (ti && t < ti.t1 + .7) {
        if (titleEl.dataset.t !== String(ti.t)) { titleEl.dataset.t = ti.t; titleEl.innerHTML = ti.html; }
        [...titleEl.children].forEach((ch, i) => { const k = E.outq(P(t, ti.t + .15 + i * .16, .9));
          if (ch.classList.contains("rule")) { ch.style.transform = `scaleX(${k})`; ch.style.opacity = k > 0 ? 1 : 0; }
          else { ch.style.opacity = k; ch.style.transform = `translateY(${(1 - k) * 22}px)`; } });
        const x = E.move(P(t, ti.t1, .7));
        titleEl.style.opacity = 1 - x; titleEl.style.transform = `translateY(${-x * 60}px)`; titleEl.style.top = (o.titleTop || 200) + "px";
      } else titleEl.style.opacity = 0;
      T.heads.forEach(h => { if (fired(h.t) && h.t > 0) out.cues.push({t: h.t, kind: "caption"}); });
      T.cues.forEach(c2 => { if (fired(c2.t)) out.cues.push({t: c2.t, kind: c2.kind, arg: c2.arg}); });
      if (prog) prog.style.width = (W * cl(t / api.total)) + "px";
      return out;
    }

    // stage-space box of a page element as currently filmed (for overlays anchored to the page: callouts, highlights).
    // Call after frame(t). Returns null if the element is missing.
    api.rect = sel => { const el = q(sel); if (!el) return null; const r = el.getBoundingClientRect();
      const [x0, y0] = toStage(r.left, r.top), [x1, y1] = toStage(r.right, r.bottom); return {x: x0, y: y0, w: x1 - x0, h: y1 - y0}; };
    api.window = win;
    api.frame = frame;
    api.finish = (total) => { api.total = total; ["titles", "heads", "cams", "lays", "curs", "btn", "jss", "ends", "cues", "scrolls"].forEach(k => byT(T[k])); };
    api.ready = () => new Promise(res => {
      const go = () => { const d = doc(); d.fonts.ready.then(() => res(true)); };
      if (ifr.contentDocument && ifr.contentDocument.readyState === "complete" && ifr.contentWindow.location.href !== "about:blank") go(); else ifr.addEventListener("load", go, {once: true});
    });
    return api;
  }
  window.KIT = {create, ease: E};
})();
