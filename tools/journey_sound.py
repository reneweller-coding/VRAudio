"""Whether the journeys still stand on their bass, and are as dark as they were: rendered, and measured absolutely.

    python journey_sound.py CONFIG.json --check     against the stored state and the references; exit 1 when outside
    python journey_sound.py CONFIG.json --update    measures and stores the state (after it has been heard and approved)
    --jobs N  renders at once (2; 1 for an instrument on the card)     --only TEXT  the journeys whose name holds TEXT

Why (02.01.2027): the journeys were composed anew on 31.12.2026 and published; the user heard at once that they were
"DEUTLICH heller, das komplette Bassfundament ist praktisch wieder verschwunden". The round before had compared with the
references how far bass and brightness MOVE within a piece, never where they STAND, and the renderer that was measured is
not the program the listener runs. So this renders a fixed set of journeys with the program that plays them as the
instrument does, and looks at four numbers of each that no rank and no normalisation can hide:

  bass    the level under 160 Hz, K-weighted, dB (LUFS-like): what of the foundation reaches the ear
  share   that against the whole, per cent
  thin    the share of the ten-second frames in which it is under a fifth of the whole, per cent
  highs   the part over 1.4 kHz against the whole, dB

The set's MEAN may not fall behind the stored state by more than the tolerances below, whatever single journeys do (from
piece to piece the bass moves by several dB); and it has to stand where the references do. Deploy/publish_release.ps1 of each
instrument runs the check with the program that is about to go out and stops when it fails.

CONFIG: {"exe": ..., "args": ["--render", "{name}", "--out", "{out}", "--seed", "1", "--seconds", "{seconds}"],
"cwd": ..., "env": {...}, "seconds": 600, "journeys": [...], "state": "FILE.json"}; paths relative to the config's folder.
"""
import argparse
import json
import math
import os
import subprocess
import sys
import tempfile
from concurrent.futures import ThreadPoolExecutor

import numpy as np

RATE, FRAME = 32000, 10.0                       # decoded to this; seconds a frame
BASS_HZ, HIGHS_HZ = 160.0, 1400.0
KEYS = ("bass", "share", "thin", "highs")
WORSE = {"bass": -1.5, "share": -5.0, "thin": 5.0, "highs": 1.5}   # the set's mean may move this far to the bad side
#: 3,212 pieces of dark (1,589) and space ambient (1,623), measured alike (AmbientSynth/work/arrangement/corpus): the share
#: under 160 Hz has its lower quartile at 24 and 15 per cent, its middle at 39 and 30; the highs their middle at -13.8 and
#: -12.0 dB; the bass's level its lower quartile at -21.7 and -27.0 dB, its middle at -18.3 and -22.9.
SHARE_LEAST, HIGHS_MOST, BASS_LEAST = 30.0, -13.8, -25.0
QUIET = (0x4000 | 0x08000000) if os.name == "nt" else 0   # below normal, no window


def k_weight(hz):
    """BS.1770-4's two filters as a power factor: the shelf to 4 dB over 1.7 kHz, and the high pass at 38 Hz with its Q of
    one half (6 dB down there; a Q of 1, as this had it on its first day, counts the sub four times over)."""
    s, w, q, h, hq = 1j * np.maximum(hz, 1.0), 1681.974451, 0.7071752, 38.135471, 0.5003270
    g, v = 10.0 ** (3.99984385 / 20.0), 10.0 ** (3.99984385 / 20.0 * 0.49966678)
    shelf = (g * s * s + v * w / q * s + w * w) / (s * s + w / q * s + w * w)
    return np.abs(shelf * s * s / (s * s + h / hq * s + h * h)) ** 2


def measure(path):
    """The four numbers of a file."""
    n = int(RATE * FRAME)
    hz = np.fft.rfftfreq(n, 1.0 / RATE)
    window = np.hanning(n)[:, None]
    k = k_weight(hz) * 2.0 / (n * float((window ** 2).sum()))
    low, high, heard = (hz >= 22.0) & (hz < BASS_HZ), hz >= HIGHS_HZ, hz >= 22.0
    p = subprocess.Popen(["ffmpeg", "-v", "quiet", "-i", path, "-ac", "2", "-ar", str(RATE), "-f", "f32le", "-"],
                         stdout=subprocess.PIPE, creationflags=QUIET)
    rows = []
    while True:
        raw = p.stdout.read(n * 8)
        if len(raw) < n * 8:
            break
        power = (np.abs(np.fft.rfft(np.frombuffer(raw, "f4").reshape(-1, 2) * window, axis=0)) ** 2).sum(1) * k
        rows.append((power[low].sum(), power[high].sum(), power[heard].sum()))
    p.stdout.close()
    p.wait()
    if len(rows) < 6:
        raise RuntimeError("too short to measure: " + path)
    a = np.array(rows[2:]) + 1e-14   # the first twenty seconds come in
    bass, highs, all_ = a.mean(0)
    return {"bass": 10.0 * math.log10(bass) - 0.69, "share": 100.0 * bass / all_,
            "thin": 100.0 * float(np.mean(a[:, 0] < 0.2 * a[:, 2])), "highs": 10.0 * math.log10(highs / all_)}


def render(c, name):
    """One journey through the program, measured; the file is not kept."""
    fd, out = tempfile.mkstemp(suffix=".wav")
    os.close(fd)
    try:
        fill = {"name": name, "out": out, "seconds": str(c["seconds"])}
        p = subprocess.run([c["exe"]] + [a.format(**fill) for a in c["args"]], capture_output=True, cwd=c["cwd"],
                           env=dict(os.environ, **c.get("env", {})), creationflags=QUIET)
        if p.returncode != 0:
            raise RuntimeError("%s: %s" % (name, (p.stdout + p.stderr)[-300:].decode("utf-8", "replace")))
        return measure(out)
    finally:
        os.remove(out)


def verdicts(now, state):
    """(what is measured, whether it holds) for the set's means."""
    both = [n for n in now if n in state]
    for key in KEYS if both else ():
        new, old = (sum(t[n][key] for n in both) / len(both) for t in (now, state))
        good = (new - old) * (1.0 if WORSE[key] > 0 else -1.0) <= abs(WORSE[key])
        yield "%-5s %7.1f, stored %7.1f, %+.1f (allowed %+.1f)" % (key, new, old, new - old, WORSE[key]), good
    bass, share, highs = (sum(t[key] for t in now.values()) / len(now) for key in ("bass", "share", "highs"))
    yield "bass %.1f dB, between the space references' lower quartile and middle %.1f" % (bass, BASS_LEAST), bass >= BASS_LEAST
    yield "share %.1f %% of the loudness under 160 Hz, the space references' middle %.0f" % (share, SHARE_LEAST), \
        share >= SHARE_LEAST
    yield "highs %.1f dB over 1.4 kHz, the dark references' middle %.1f" % (highs, HIGHS_MOST), highs <= HIGHS_MOST


def main():
    ap = argparse.ArgumentParser(description=__doc__.split("\n")[0])
    ap.add_argument("config")
    ap.add_argument("--check", action="store_true")
    ap.add_argument("--update", action="store_true")
    ap.add_argument("--jobs", type=int, default=2)
    ap.add_argument("--only", default="")
    ap.add_argument("--exe", help="another program than the config's: the one that is about to go out")
    a = ap.parse_args()
    home = os.path.dirname(os.path.abspath(a.config))
    with open(a.config, encoding="utf-8") as f:
        c = json.load(f)
    for key in ("exe", "cwd", "state"):
        c[key] = os.path.normpath(os.path.join(home, c[key]))
    c["exe"] = os.path.abspath(a.exe) if a.exe else c["exe"]
    for key in c.get("paths", []):   # which of the environment's values are paths
        c["env"][key] = os.path.normpath(os.path.join(home, c["env"][key]))
    names = [n for n in c["journeys"] if a.only.lower() in n.lower()]
    now = {}
    with ThreadPoolExecutor(a.jobs) as ex:
        for n, row in zip(names, ex.map(lambda n: render(c, n), names)):
            now[n] = {k: round(v, 2) for k, v in row.items()}
            print("%-44s" % n, "  ".join("%s %6.1f" % (k, now[n][k]) for k in KEYS), flush=True)
    if a.update:
        if a.only:
            sys.exit("--update measures the whole set")
        with open(c["state"], "w", encoding="utf-8", newline="\n") as f:
            json.dump(now, f, indent=1)
            f.write("\n")
        print("stored:", c["state"])
        return
    state = {}
    if os.path.exists(c["state"]):
        with open(c["state"], encoding="utf-8") as f:
            state = json.load(f)
    bad = 0
    for text, good in verdicts(now, state):
        print("  %s  %s" % ("ok  " if good else "FAIL", text))
        bad += not good
    if a.check and bad:
        sys.exit(1)


if __name__ == "__main__":
    main()
