"""Procedural audio, no copyrighted assets: a calm plucked-guitar score (Karplus-Strong strings) over living nature
ambience (waves, wind, birdsong, rustling trees, rain), plus battle clashes, cannons and thunder.
Everything is synthesised at start-up in a background thread. Fails silently without a sound device.

Drop your own click.wav / notify.wav / battle.wav / turn.wav / thunder.wav in assets/audio/ to override sound effects."""
from __future__ import annotations

import math
import os
import random
import threading
from array import array

import pygame

from game.core.util import asset_path

RATE = 22050


def _to_sound(samples) -> pygame.mixer.Sound:
    return pygame.mixer.Sound(buffer=array("h", [max(-32767, min(32767, int(s * 32767))) for s in samples]).tobytes())


def _env_tone(freqs, dur, vol=0.4, decay=6.0, noise=0.0):
    rng = random.Random(1)
    n = int(RATE * dur)
    out = []
    for i in range(n):
        t = i / RATE
        env = math.exp(-decay * t) * min(1.0, i / 120)
        v = sum(math.sin(2 * math.pi * f * t) for f in freqs) / max(1, len(freqs))
        out.append((v * (1 - noise) + (rng.random() * 2 - 1) * noise) * vol * env)
    return out


def _pluck(freq: float, dur: float, vol: float, rng) -> list:
    """Karplus-Strong plucked string: a short noise burst through a damped delay line sounds like a nylon guitar."""
    n = int(RATE * dur)
    period = max(2, int(RATE / freq))
    buf = [rng.uniform(-1, 1) * (0.6 + 0.4 * (i / period)) for i in range(period)]
    out = [0.0] * n
    damp = 0.4975
    for i in range(n):
        j = i % period
        nxt = buf[(j + 1) % period]
        v = (buf[j] + nxt) * damp
        buf[j] = v
        out[i] = v * vol * min(1.0, i / 60) * (1.0 if i < n - 800 else (n - i) / 800)
    return out


def _mix(dst: list, src: list, start: int) -> None:
    for i, v in enumerate(src):
        k = start + i
        if k >= len(dst):
            break
        dst[k] += v


def _noise_layer(n, rng, lp=0.05, vol=0.1, lfo=0.1, lfo2=None):
    """Low-passed noise with a slow volume swell: waves (low LFO) or wind (slower, wider)."""
    out, y = [], 0.0
    for i in range(n):
        y += (rng.uniform(-1, 1) - y) * lp
        t = i / RATE
        swell = 0.55 + 0.45 * math.sin(2 * math.pi * lfo * t)
        if lfo2:
            swell *= 0.7 + 0.3 * math.sin(2 * math.pi * lfo2 * t + 1.3)
        out.append(y * vol * swell)
    return out


def _birds(n, rng, density=0.5, vol=0.06):
    out = [0.0] * n
    t = int(RATE * 0.7)
    while t < n - RATE:
        if rng.random() < density:
            f0 = rng.choice((2200, 2600, 3000, 3400))
            for k in range(rng.randint(2, 5)):
                dur = int(RATE * rng.uniform(0.05, 0.09))
                for i in range(dur):
                    ph = i / dur
                    f = f0 * (1 + 0.35 * math.sin(ph * 3.14 * 2 * (1 + k % 2)))
                    idx = t + k * int(RATE * 0.11) + i
                    if idx < n:
                        out[idx] += math.sin(2 * math.pi * f * i / RATE) * math.sin(math.pi * ph) * vol
            t += int(RATE * rng.uniform(1.5, 4.0))
        else:
            t += int(RATE * 0.8)
    return out


def _rustle(n, rng, vol=0.05):
    out, y = [], 0.0
    for i in range(n):
        y += (rng.uniform(-1, 1) - y) * 0.45
        t = i / RATE
        out.append(y * vol * max(0.0, math.sin(2 * math.pi * 0.13 * t)) ** 2 * (0.5 + 0.5 * math.sin(2 * math.pi * 0.31 * t)))
    return out


def build_score(seed: int, calm: bool = True, seconds: int = 32) -> list:
    """Slow fingerpicked guitar in a minor key (Am - F - C - G) with a mellow arpeggio and the odd melody note."""
    rng = random.Random(seed)
    n = RATE * seconds
    mix = [0.0] * n
    chords = [(220.0, [220.0, 261.6, 329.6, 440.0]), (174.6, [174.6, 220.0, 261.6, 349.2]),
              (261.6, [261.6, 329.6, 392.0, 523.3]), (196.0, [196.0, 246.9, 293.7, 392.0])]
    beat = RATE * 0.62
    bar = beat * 4
    scale = [440.0, 493.9, 523.3, 587.3, 659.3, 783.99]
    for ci in range(int(seconds * RATE / bar) + 1):
        root, notes = chords[ci % 4]
        base = int(ci * bar)
        _mix(mix, _pluck(root / 2, 2.6, 0.30, rng), base)                           # bass
        order = [0, 1, 2, 3, 2, 1, 2, 3] if calm else [0, 2, 1, 3, 0, 2, 1, 3]
        for k, idx in enumerate(order):
            start = base + int(k * beat / 2)
            _mix(mix, _pluck(notes[idx], 1.4, 0.16 + 0.04 * (k % 2), rng), start)
        if ci % 2 == 1:
            m = rng.choice(scale)
            _mix(mix, _pluck(m, 2.2, 0.17, rng), base + int(beat * rng.choice((1, 2, 2.5))))
    return mix


def build_ambience(seed: int, seconds: int = 32) -> list:
    rng = random.Random(seed + 9)
    n = RATE * seconds
    waves = _noise_layer(n, rng, 0.03, 0.12, 0.09, 0.05)
    wind = _noise_layer(n, rng, 0.012, 0.07, 0.04, 0.11)
    birds = _birds(n, rng, 0.55, 0.05)
    leaves = _rustle(n, rng, 0.04)
    return [waves[i] + wind[i] + birds[i] + leaves[i] for i in range(n)]


def _loop_fade(s: list, fade: int = RATE) -> list:
    """Crossfade the tail into the head so the loop has no click."""
    for i in range(fade):
        k = i / fade
        s[i] = s[i] * k + s[len(s) - fade + i] * (1 - k)
    return s[:len(s) - fade]


def _clash(rng) -> list:
    out = []
    for hit in range(7):
        base = int(hit * RATE * rng.uniform(0.07, 0.14))
        f = rng.choice((1800, 2400, 3100))
        for i in range(int(RATE * 0.12)):
            t = i / RATE
            v = (math.sin(2 * math.pi * f * t) + math.sin(2 * math.pi * f * 1.51 * t) * 0.6 + rng.uniform(-1, 1) * 0.5) * math.exp(-28 * t) * 0.22
            if base + i >= len(out):
                out.extend([0.0] * (base + i - len(out) + 1))
            out[base + i] += v
    return out


def _cannon(rng) -> list:
    n = int(RATE * 1.1)
    out, y = [], 0.0
    for i in range(n):
        t = i / RATE
        y += (rng.uniform(-1, 1) - y) * 0.15
        out.append((math.sin(2 * math.pi * (70 - 30 * t) * t) * 0.55 + y * 0.8) * math.exp(-4.2 * t) * 0.7)
    return out


def _thunder(rng) -> list:
    n = int(RATE * 3.2)
    out, y = [], 0.0
    for i in range(n):
        t = i / RATE
        y += (rng.uniform(-1, 1) - y) * 0.02
        out.append(y * (math.exp(-1.1 * t) * (0.6 + 0.4 * math.sin(t * 9))) * 0.9)
    return out


class Audio:
    def __init__(self, settings: dict):
        self.settings = settings
        self.ok = False
        self.sounds: dict = {}
        self.music: dict = {}
        self.ambience = None
        self.current = None
        self._playing = None
        try:
            pygame.mixer.init(RATE, -16, 1, 512)
            pygame.mixer.set_num_channels(12)
            self.ok = True
        except Exception:  # noqa: BLE001
            return
        self._gen_sfx()
        threading.Thread(target=self._gen_music, daemon=True).start()

    def _gen_sfx(self) -> None:
        try:
            rng = random.Random(3)
            self.sounds["click"] = _to_sound(_env_tone([880, 1320], 0.06, 0.22, 40))
            self.sounds["notify"] = _to_sound(_pluck(660, 0.5, 0.35, rng))
            self.sounds["battle"] = _to_sound(_clash(rng))
            self.sounds["cannon"] = _to_sound(_cannon(rng))
            self.sounds["turn"] = _to_sound(_pluck(392, 0.4, 0.3, rng))
            self.sounds["thunder"] = _to_sound(_thunder(rng))
            for key in list(self.sounds):
                path = asset_path("assets", "audio", key + ".wav")
                if os.path.exists(path):
                    self.sounds[key] = pygame.mixer.Sound(path)
        except Exception:  # noqa: BLE001
            self.ok = False

    def _gen_music(self) -> None:
        try:
            self.music["menu"] = _to_sound(_loop_fade(build_score(11, True, 34)))
            self.music["game"] = _to_sound(_loop_fade(build_score(23, False, 34)))
            self.ambience = _to_sound(_loop_fade(build_ambience(5, 34)))
            if self.current:
                self.set_music(self.current)
        except Exception:  # noqa: BLE001
            pass

    def volume(self, kind: str) -> float:
        return self.settings["master"] * self.settings[kind]

    def play(self, name: str) -> None:
        if not self.ok or name not in self.sounds:
            return
        snd = self.sounds[name]
        snd.set_volume(self.volume("sfx"))
        snd.play()

    def set_music(self, name: str) -> None:
        self.current = name
        if not self.ok or name not in self.music:
            return
        ch = pygame.mixer.Channel(0)
        ch.set_volume(self.volume("music"))
        if not ch.get_busy() or self._playing != name:
            ch.play(self.music[name], loops=-1, fade_ms=2500)
            self._playing = name
        if self.ambience is not None:
            nat = pygame.mixer.Channel(1)
            nat.set_volume(self.volume("music") * 0.9)
            if not nat.get_busy():
                nat.play(self.ambience, loops=-1, fade_ms=3000)

    def set_weather(self, intensity: float, storm: bool) -> None:
        """Rain and storms swell the nature bed; calm days let the guitar sing."""
        if self.ok and self.ambience is not None:
            pygame.mixer.Channel(1).set_volume(min(1.0, self.volume("music") * (0.8 + intensity * 0.8)))

    def refresh_volume(self) -> None:
        if self.ok:
            pygame.mixer.Channel(0).set_volume(self.volume("music"))
            pygame.mixer.Channel(1).set_volume(self.volume("music") * 0.9)
