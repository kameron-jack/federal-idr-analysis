"""Deterministic renderer for kit episodes.

Serves the project over a local HTTP server (so the episode and the page it films share an origin), opens the
episode in headless Chromium, and steps time one frame at a time:

  1. advance the page clock by 1/fps (Playwright's clock: Date, timers, requestAnimationFrame and performance.now, in
     every frame of the page; the kit sets the page's CSS animations to the same clock through the Web Animations API),
  2. call KIT.frame(t), which moves the camera, captions and cursor, and delivers the cursor's clicks, drags and
     typing to the page as DOM events, so the page's own code handles them,
  3. capture the frame.

Rendering is slower than real time but every run produces the same frames.
"""
import functools
import http.server
import json
import subprocess
import threading
import time
from pathlib import Path

import imageio_ffmpeg
from playwright.sync_api import sync_playwright


class _Quiet(http.server.SimpleHTTPRequestHandler):
    def log_message(self, *a):
        pass


def serve(root):
    srv = http.server.ThreadingHTTPServer(("127.0.0.1", 0), functools.partial(_Quiet, directory=str(root)))
    threading.Thread(target=srv.serve_forever, daemon=True).start()
    return srv


def render(root, page, out_mp4, W, H, fps=30, data=None, at=None, on_done=None):
    """Render page (path under root) to out_mp4 (video only). Returns {total, captions, cues}.
    at: list of times -> write PNG stills next to out_mp4 instead of a video (frames are still stepped in order)."""
    root, out_mp4 = Path(root), Path(out_mp4)
    srv = serve(root)
    url = f"http://127.0.0.1:{srv.server_address[1]}/{page}"
    t0 = time.time()
    with sync_playwright() as pw:
        b = pw.chromium.launch(args=["--hide-scrollbars", "--force-color-profile=srgb", "--disable-lcd-text", "--font-render-hinting=none"])
        ctx = b.new_context(viewport={"width": W, "height": H}, device_scale_factor=1)
        if data is not None:
            ctx.add_init_script("window.DATA = " + json.dumps(data, ensure_ascii=False) + ";")
        pg = ctx.new_page()
        pg.clock.install(time=1_800_000_000_000)          # every frame of the page, the film's iframe included, runs on this clock
        pg.goto(url)
        for _ in range(300):
            pg.clock.run_for(100)
            if pg.evaluate("!!(window.EPISODE && EPISODE.total > 0 && document.getElementById('app').contentDocument.readyState === 'complete')"):
                break
        pg.evaluate("EPISODE.ready()")
        pg.clock.run_for(2500)                             # let the page's own load-time animations finish
        info = pg.evaluate("({total: EPISODE.total, captions: EPISODE.captions.map(c => ({t: c.t, eb: c.eb, html: c.html}))})")
        total = info["total"]
        n = round(total * fps)
        stills = sorted(at or [])
        ff = None
        if not stills:
            ff = subprocess.Popen([imageio_ffmpeg.get_ffmpeg_exe(), "-y", "-loglevel", "error", "-f", "image2pipe", "-framerate", str(fps), "-c:v", "mjpeg", "-i", "-",
                                   "-vf", "scale=out_range=tv,format=yuv420p", "-color_range", "tv", "-colorspace", "bt709", "-color_primaries", "bt709", "-color_trc", "bt709",
                                   "-c:v", "libx264", "-preset", "slow", "-crf", "17", "-pix_fmt", "yuv420p", "-profile:v", "high", "-movflags", "+faststart", str(out_mp4)],
                                  stdin=subprocess.PIPE)
            last = n
        else:
            last = round(max(stills) * fps) + 1
        cues = []
        for i in range(last):
            t = i / fps
            if i:
                pg.clock.run_for(1000 / fps)
            try:
                r = pg.evaluate("t => EPISODE.frame(t)", t)
            except Exception as e:
                raise RuntimeError(f"frame {t:.2f}s: {e}") from None
            cues += r["cues"]
            if stills:
                if any(abs(t - s) < .5 / fps for s in stills):
                    pg.screenshot(path=str(out_mp4.parent / f"at_{t:05.1f}.png"))
            else:
                ff.stdin.write(pg.screenshot(type="jpeg", quality=95))
            if i and i % (fps * 10) == 0:
                print(f"  {t:.0f}s rendered ({time.time() - t0:.0f}s)", flush=True)
        if ff:
            ff.stdin.close()
            ff.wait()
        if on_done:
            on_done(pg)
        b.close()
    srv.shutdown()
    return {"total": n / fps if not stills else total, "captions": info["captions"], "cues": cues, "seconds": round(time.time() - t0)}


def mux(video, wav, out):
    subprocess.run([imageio_ffmpeg.get_ffmpeg_exe(), "-y", "-loglevel", "error", "-i", str(video), "-i", str(wav), "-map", "0:v", "-map", "1:a",
                    "-c:v", "copy", "-c:a", "aac", "-b:a", "192k", "-ar", "48000", "-shortest", "-movflags", "+faststart", str(out)], check=True)
