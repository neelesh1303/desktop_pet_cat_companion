"""Tiny synthesized cat sounds (no audio files needed).

Sounds are generated once into a cache folder as .wav files and played with
winsound, so this only makes noise on Windows. Everything fails silently.
"""
import math
import os
import random
import struct
import tempfile
import wave
from array import array

try:
    import winsound
except ImportError:  # not on Windows
    winsound = None

SR = 22050
VERSION = 2


def _envelope(i, n, attack, release):
    a, r = int(attack * SR), int(release * SR)
    if i < a:
        return i / a
    if i > n - r:
        return max(0.0, (n - i) / r)
    return 1.0


def _meow(dur, f_start, f_peak, f_end, form_start, form_end, vol=0.32, trill=0.0, seed=0):
    rnd = random.Random(seed)
    n = int(dur * SR)
    out = array('h')
    phases = [0.0] * 9
    for i in range(n):
        t = i / n
        # pitch contour: rise to a peak around 35% then fall
        if t < 0.35:
            f0 = f_start + (f_peak - f_start) * math.sin(t / 0.35 * math.pi / 2)
        else:
            f0 = f_peak + (f_end - f_peak) * ((t - 0.35) / 0.65) ** 1.3
        f0 *= 1 + 0.015 * math.sin(2 * math.pi * 7 * i / SR)
        formant = form_start + (form_end - form_start) * t
        s = 0.0
        for k in range(1, 9):
            fk = f0 * k
            amp = math.exp(-((fk - formant) / 700) ** 2) + 0.35 / k
            phases[k] += 2 * math.pi * fk / SR
            s += amp * math.sin(phases[k])
        s *= 0.3
        s += (rnd.random() - 0.5) * 0.04
        if trill:
            s *= 0.6 + 0.4 * math.sin(2 * math.pi * trill * i / SR) * (1 - t)
        s *= _envelope(i, n, 0.03, 0.12) * vol
        out.append(int(max(-1, min(1, s)) * 32767))
    return out


def _purr(dur=1.6, vol=0.22, seed=1):
    rnd = random.Random(seed)
    n = int(dur * SR)
    out = array('h')
    lp = 0.0
    for i in range(n):
        t = i / SR
        lp += 0.06 * ((rnd.random() - 0.5) - lp)          # low-passed rumble
        pulse = max(0.0, math.sin(2 * math.pi * 24 * t)) ** 3
        breath = 0.65 + 0.35 * math.sin(2 * math.pi * t / dur)  # loops cleanly
        tone = 0.35 * math.sin(2 * math.pi * 48 * t)
        s = (lp * 6 + tone) * pulse * breath * vol
        out.append(int(max(-1, min(1, s)) * 32767))
    return out


def _crunch(vol=0.25, seed=2):
    rnd = random.Random(seed)
    out = array('h')
    for burst in range(3):
        n = int(0.05 * SR)
        for i in range(n):
            s = (rnd.random() - 0.5) * (1 - i / n) ** 2 * vol * 2
            out.append(int(s * 32767))
        out.extend([0] * int(0.06 * SR))
    return out


def _pop(vol=0.25):
    n = int(0.12 * SR)
    out = array('h')
    ph = 0.0
    for i in range(n):
        t = i / n
        ph += 2 * math.pi * (350 + 900 * t) / SR
        out.append(int(math.sin(ph) * (1 - t) * vol * 32767))
    return out


def _build():
    return {
        'meow': _meow(0.55, 520, 820, 430, 2300, 900, seed=3),
        'mew': _meow(0.28, 760, 1000, 820, 2600, 1800, vol=0.26, seed=4),
        'mrrp': _meow(0.38, 420, 700, 640, 1300, 1700, trill=28, seed=5),
        'whine': _meow(0.8, 600, 750, 380, 2000, 800, vol=0.28, seed=6),
        'purr': _purr(),
        'crunch': _crunch(),
        'pop': _pop(),
    }


class SoundPlayer:
    def __init__(self, enabled=True):
        self.enabled = enabled
        self.files = {}
        self.looping = False
        if winsound is None:
            return
        try:
            folder = os.path.join(tempfile.gettempdir(), 'desktop_pet_cat_sounds')
            os.makedirs(folder, exist_ok=True)
            data = None
            for name in ('meow', 'mew', 'mrrp', 'whine', 'purr', 'crunch', 'pop'):
                path = os.path.join(folder, f'{name}_v{VERSION}.wav')
                if not os.path.exists(path):
                    data = data or _build()
                    with wave.open(path, 'wb') as w:
                        w.setnchannels(1)
                        w.setsampwidth(2)
                        w.setframerate(SR)
                        w.writeframes(data[name].tobytes())
                self.files[name] = path
        except Exception:
            self.files = {}

    def play(self, name):
        if not (self.enabled and winsound and name in self.files):
            return
        self.looping = False
        try:
            winsound.PlaySound(self.files[name], winsound.SND_FILENAME | winsound.SND_ASYNC | winsound.SND_NODEFAULT)
        except Exception:
            pass

    def loop(self, name):
        if not (self.enabled and winsound and name in self.files) or self.looping:
            return
        self.looping = True
        try:
            winsound.PlaySound(self.files[name], winsound.SND_FILENAME | winsound.SND_ASYNC
                               | winsound.SND_LOOP | winsound.SND_NODEFAULT)
        except Exception:
            pass

    def stop(self):
        self.looping = False
        if winsound:
            try:
                winsound.PlaySound(None, 0)
            except Exception:
                pass

    def set_enabled(self, on):
        self.enabled = on
        if not on:
            self.stop()
