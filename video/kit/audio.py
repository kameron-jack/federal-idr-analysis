"""Music bed and UI sound design for kit episodes, synthesised in numpy (no samples, no stock audio).

Bed: a restrained product-launch groove. A soft pad, a muted plucked arpeggio, a low pulse on the beat and a
quiet off-beat shaker; the chord changes with each caption section. Sound design comes from the render itself:
every real click, key press and large camera move the renderer performed becomes a cue at that exact time.
Mixed to sit under a voiceover: about -19 dBFS RMS, peaks under -2 dBFS.
"""
import wave

import numpy as np

SR = 48000
BPM = 96
rng = np.random.default_rng(20261209)


def hz(n):
    return 440.0 * 2 ** ((n - 69) / 12)


def lp(x, fc, order=2):
    n = len(x)
    f = np.fft.rfftfreq(n, 1 / SR)
    return np.fft.irfft(np.fft.rfft(x) / np.sqrt(1 + (f / fc) ** (2 * order)), n)


def hp(x, fc):
    n = len(x)
    f = np.fft.rfftfreq(n, 1 / SR)
    return np.fft.irfft(np.fft.rfft(x) * (f / fc) ** 2 / (1 + (f / fc) ** 2), n)


# Chord per section (root position voicings, MIDI). Bright but unsentimental: I - vi - IV - V colours in D.
SECTIONS = {
    "Intro":          [50, 57, 62, 66, 69],      # D
    "The problem":    [47, 54, 59, 62, 66],      # Bm
    "The data":       [43, 50, 55, 59, 62],      # G
    "The analysis":   [45, 52, 57, 61, 64],      # A
    "Findings":       [43, 50, 55, 59, 66],      # Gmaj7
    "Drill down":     [47, 54, 59, 62, 69],      # Bm add
    "Why it matters": [40, 47, 55, 59, 62],      # Em7
    "Explore":        [43, 50, 57, 59, 66],      # G add9
    "The dashboard":  [47, 54, 59, 62, 66],      # Bm   (short cut)
    "Traceable":      [43, 50, 55, 59, 62],      # G
    "Your shelf":     [43, 50, 57, 59, 66],      # G add9
    "The source":     [47, 54, 59, 62, 66],      # Bm
    "The headline":   [43, 50, 55, 59, 62],      # G
    "Digging in":     [45, 52, 57, 61, 64],      # A
    "What to do":     [43, 50, 57, 59, 66],      # G add9
    "":               [50, 57, 62, 66, 69],      # D, resolve
}


def env_adsr(n, a=.004, d=.18, s=.0, r=.05):
    t = np.arange(n) / SR
    e = np.minimum(1, t / max(a, 1e-4)) * (s + (1 - s) * np.exp(-np.maximum(0, t - a) / d))
    tail = np.clip((n / SR - t) / r, 0, 1)
    return e * tail


def pluck(f0, dur=.32, bright=1.0):
    n = int(dur * SR)
    t = np.arange(n) / SR
    x = sum(a * np.sin(2 * np.pi * f0 * m * t) * np.exp(-t * (6 + 9 * m / bright)) for m, a in [(1, 1), (2, .5), (3, .22), (4, .1)])
    return x * env_adsr(n, .003, .12)


def pad_voice(f0, n):
    t = np.arange(n) / SR
    x = np.zeros(n)
    for det in (-.08, .0, .08):
        ph = 2 * np.pi * f0 * (1 + det / 100) * t + rng.uniform(0, 6.28)
        x += np.sin(ph) + .25 * np.sin(2 * ph)
    return x


def kick():
    n = int(.32 * SR)
    t = np.arange(n) / SR
    f = 46 + 70 * np.exp(-t / .035)
    return np.sin(2 * np.pi * np.cumsum(f) / SR) * np.exp(-t / .12)


def shaker():
    n = int(.06 * SR)
    t = np.arange(n) / SR
    return hp(rng.normal(0, 1, n), 6000) * np.exp(-t / .014)


def click(vel=1.0):
    n = int(.04 * SR)
    t = np.arange(n) / SR
    x = .6 * np.sin(2 * np.pi * 2300 * t) * np.exp(-t / .006) + .5 * hp(rng.normal(0, 1, n), 3000) * np.exp(-t / .002)
    return x * vel


def key(vel=1.0):
    n = int(.03 * SR)
    t = np.arange(n) / SR
    f = rng.uniform(1700, 2600)
    return (.35 * np.sin(2 * np.pi * f * t) * np.exp(-t / .004) + .4 * hp(rng.normal(0, 1, n), 2500) * np.exp(-t / .0025)) * vel


def whoosh(amount=.5):
    dur = .28 + .25 * amount
    n = int(dur * SR)
    t = np.arange(n) / SR
    x = lp(hp(rng.normal(0, 1, n), 400), 2600)
    e = np.sin(np.pi * np.clip(t / dur, 0, 1)) ** 2
    return x / (np.abs(x).max() + 1e-9) * e * (.10 + .14 * amount)


def blip(f=1320, vel=1.0):
    n = int(.12 * SR)
    t = np.arange(n) / SR
    return (np.sin(2 * np.pi * f * t) + .3 * np.sin(2 * np.pi * 2 * f * t)) * np.exp(-t / .03) * env_adsr(n, .002, 1) * vel


def place(buf, sig, at, gain=1.0):
    i = int(round(at * SR))
    if i < 0:
        sig, i = sig[-i:], 0
    j = min(len(buf), i + len(sig))
    if i < len(buf):
        buf[i:j] += gain * sig[: j - i]


def reverb(x, secs=1.6, mix=.18):
    n = int(secs * SR)
    t = np.arange(n) / SR
    ir = lp(rng.normal(0, 1, n), 5000) * np.exp(-t * 6.9 / secs)
    ir[: int(.01 * SR)] = 0
    ir /= np.sqrt((ir ** 2).sum())
    size = 1 << (len(x) + n - 1).bit_length()
    wet = np.fft.irfft(np.fft.rfft(x, size) * np.fft.rfft(ir, size), size)[: len(x)]
    return (1 - mix) * x + mix * wet


def bed(total, sections, drums_from=2.9, drums_to=None):
    """sections: [(t, name)] in time order."""
    n = int(total * SR)
    beat = 60 / BPM
    music, drums = np.zeros(n), np.zeros(n)
    t = np.arange(n) / SR
    spans = []
    for i, (a, name) in enumerate(sections):
        b = sections[i + 1][0] if i + 1 < len(sections) else total
        spans.append((a, b, SECTIONS.get(name, SECTIONS[""])))
    for a, b, ch in spans:
        e = np.clip((t - a + .25) / .5, 0, 1) * np.clip((b + .25 - t) / .5, 0, 1)
        for kx, note in enumerate(ch[:4]):
            music += pad_voice(hz(note), n) * e * (.06 if kx == 0 else .035)
    music = lp(music, 1800)
    # arpeggio: 8th notes over the current chord, up-down, every bar a different inversion
    step, i = beat / 2, 0
    while i * step < total - .2:
        at = i * step
        ch = next((c for a, b, c in spans if a <= at < b), spans[-1][2])
        pat = [1, 2, 3, 4, 3, 2, 4, 3]
        note = ch[pat[i % 8]] + (12 if (i // 8) % 4 == 3 and i % 8 in (2, 6) else 0)
        acc = 1.0 if i % 2 == 0 else .65
        place(music, pluck(hz(note), bright=.9), at, .20 * acc)
        i += 1
    # pulse
    end = drums_to or total
    b0 = int(np.ceil(drums_from / beat))
    for j in range(b0, int(end / beat)):
        at = j * beat
        place(drums, kick(), at, .55 if j % 2 == 0 else .32)
        place(drums, shaker(), at + beat / 2, .07)
        place(drums, shaker(), at + beat * .75, .035)
    return music, drums


def render(total, sections, cues, path, end_at=None, drums_from=2.9):
    n = int(total * SR)
    music, drums = bed(total, sections, drums_from=drums_from, drums_to=end_at)
    fx = np.zeros(n)
    for c in cues:
        k, at = c["kind"], c["t"]
        if k == "click":
            place(fx, click(), at, .55)
        elif k == "release":
            place(fx, click(.4), at, .3)
        elif k == "key":
            place(fx, key(), at, .32)
        elif k == "whoosh":
            place(fx, whoosh(c.get("arg") or .5), at - .05, .6)
        elif k == "caption":
            place(fx, blip(1568, .5), at, .06)
        elif k == "start":
            place(fx, kick(), at, .45)
            place(fx, blip(784, .6), at, .2)
        elif k == "resolve":
            for j, m in enumerate([62, 66, 69, 74]):
                place(fx, pluck(hz(m), 1.6, 1.4), at + j * .06, .22)
    t = np.arange(n) / SR
    mix = reverb(music + drums * .7, mix=.18) + fx
    mix *= np.clip(t / .05, 0, 1) * np.clip((total - t) / 1.6, 0, 1)
    mix = np.tanh(mix * 1.3) / 1.3
    mix *= 10 ** (-19 / 20) / np.sqrt((mix ** 2).mean())
    pk = np.abs(mix).max()
    if pk > 10 ** (-2 / 20):
        mix *= 10 ** (-2 / 20) / pk
    d = int(.009 * SR)
    st = np.stack([mix, np.concatenate([np.zeros(d), mix[:-d]]) * .3 + mix * .7], 1)
    pcm = (np.clip(st, -1, 1) * 32767).astype("<i2")
    with wave.open(str(path), "wb") as w:
        w.setnchannels(2)
        w.setsampwidth(2)
        w.setframerate(SR)
        w.writeframes(pcm.tobytes())
    return {"rms_db": float(round(20 * np.log10(np.sqrt((st ** 2).mean())), 1)), "peak_db": float(round(20 * np.log10(np.abs(st).max()), 1))}
