"""How much a stretch of music changes over minutes: the timbre's drift, its change points, its loudness and harmony.

    python motion.py FILE...                          a line per file
    python motion.py --json OUT FILE...               the same as JSON
    python motion.py --refs refs/motion.json FILE...  every measure with its place among the references
    python motion.py --build-refs OUT [--set five] FILE...   quartiles over the files into the set (default all)
    --start S / --seconds N choose the stretch, --excerpt N takes N seconds from 35 % in, --jobs N measures N files
    at once (at most 3). With --refs, a stretch under eight minutes is held against the "five" set (five-minute
    excerpts of the same references): loud30, novelty and the drifts grow with the length they look at.

texture.py looks at 150 seconds and asks how a sound is made; this asks how it moves over the whole track. The file is
decoded through an ffmpeg pipe (48 kHz stereo) and read a minute at a time, so a long track never sits in memory.
The process runs at below-normal priority (and ffmpeg with it): it is meant to run beside other work.

The picture: every ten seconds the power spectrum of the mid (Welch, 32768 points), folded into 40 mel bands from 40 Hz
to 12 kHz, in dB of the frame's whole power -- so loudness alone does not count, only how the power is spread -- and
floored 40 dB under the frame's loudest band (a band in the noise floor, the tape hiss or the dither carries nothing; with
a 60 dB floor the hiss bands of quiet recordings flickered and read as motion). Frames more than
30 dB under the track's median loudness (fade-ins, fade-outs, the silence between movements) are left out.

  drift_10s / drift_30s / drift_2m / drift_5m / drift_10m
      The mean distance between two pictures that far apart: the RMS of their difference over the 40 bands, dB. Ten
      seconds is the picture's own jitter (a held sound reads about 1 .. 2); the longer lags say how far the sound
      wanders. A sound that cycles in under a minute reads high at one lag and low at the next (a 30 s cycle: d10s
      high, d30s low).
      A lag needs at least six pairs (drift_10m a track of 11 minutes); otherwise it is missing.
      The dB RMS rather than one minus the cosine of the powers: the cosine weighs the loudest bands (the bass of a
      drone) and reads every dark drone as standing whatever its mids and highs do; the dB difference counts a change
      in a quiet band as much as in a loud one, as the ear roughly does. Neither separated our renders of 26.11.2026
      from the references (both inside the quartiles), so the choice rests on that reason, not on a result.
  drift_ratio
      drift_5m over drift_10s: how much more the sound has moved after five minutes than within ten seconds (1: it
      only trembles in place).
  novelty
      Change points per ten minutes: at every frame the mean picture of the next 30 s against that of the 60 s before
      (the same dB RMS); a peak over 4 dB, the highest within a minute either side, is one clear change of the sound
      (at most about five in ten minutes; a five-minute stretch can only read 0, 2, 4 ..).
  events
      texture.py's onsets a minute, counted a minute at a time over the whole file (the mean).
  loud30
      The spread of the loudness over minutes: the 95th minus the 10th percentile of the 30 s K-weighted loudness,
      every 10 s, LU (texture.py's range takes three-second windows and so mostly hears the phrases).
  moves
      texture.py's harmony changes a minute (two-second chroma frames), counted a minute at a time (the mean).
  chroma_30s / chroma_2m / chroma_5m
      The harmony's drift: one minus the correlation of the twelve pitch classes (65 Hz .. 2 kHz, from the same
      ten-second spectrum) between frames 30 s, two and five minutes apart; 0 the same chord, ~1 unrelated. Steadier
      than moves on noisy material (a two-second chroma of noise changes all the time; ten seconds average it out).
"""
import json
import math
import os
import subprocess
import sys
from concurrent.futures import ProcessPoolExecutor

import numpy as np
from scipy import signal

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import texture  # noqa: E402

SR = texture.SR
FRAME = 10            # seconds a picture
BLOCK = 60            # seconds read at once
NFFT = 32768
LAGS = (('drift_10s', 1), ('drift_30s', 3), ('drift_2m', 12), ('drift_5m', 30), ('drift_10m', 60))
KEYS = ['drift_10s', 'drift_30s', 'drift_2m', 'drift_5m', 'drift_10m', 'drift_ratio', 'novelty', 'events', 'loud30',
        'moves', 'chroma_30s', 'chroma_2m', 'chroma_5m']
FLOOR_DB = 40.0
NOVELTY_DB = 4.0


def low_priority():
    """Below-normal priority for this process; Windows hands it on to ffmpeg."""
    if os.name == 'nt':
        import ctypes
        ctypes.windll.kernel32.SetPriorityClass(ctypes.windll.kernel32.GetCurrentProcess(), 0x4000)
    else:
        try:
            os.nice(5)
        except OSError:
            pass


def mel_bank(f, n=40, lo=40.0, hi=12000.0):
    """Triangular mel filters over the frequencies @p f, shape (n, len(f))."""
    mel = lambda x: 2595.0 * np.log10(1.0 + x / 700.0)
    hz = lambda m: 700.0 * (10.0 ** (m / 2595.0) - 1.0)
    edges = hz(np.linspace(mel(lo), mel(hi), n + 2))
    W = np.zeros((n, len(f)))
    for k in range(n):
        a, c, b = edges[k], edges[k + 1], edges[k + 2]
        W[k] = np.clip(np.minimum((f - a) / (c - a), (b - f) / (b - c)), 0.0, None)
    return W


def blocks(path, start=0.0, seconds=0.0):
    """The file as float stereo blocks of BLOCK seconds (the last may be shorter), read from an ffmpeg pipe."""
    cmd = ['ffmpeg', '-v', 'error']
    if start > 0.0:
        cmd += ['-ss', '%.3f' % start]
    cmd += ['-i', path]
    if seconds > 0.0:
        cmd += ['-t', '%.3f' % seconds]
    cmd += ['-ac', '2', '-ar', str(SR), '-f', 'f32le', '-']
    flags = 0x4000 if os.name == 'nt' else 0
    p = subprocess.Popen(cmd, stdout=subprocess.PIPE, stderr=subprocess.PIPE, creationflags=flags)
    want = BLOCK * SR * 8
    got = 0
    try:
        while True:
            raw = p.stdout.read(want)
            if not raw:
                break
            got += len(raw)
            x = np.frombuffer(raw, dtype=np.float32).astype(np.float64)
            yield x[: len(x) // 2 * 2].reshape(-1, 2).T
            if len(raw) < want:
                break
    finally:
        p.stdout.close()
        err = p.stderr.read().decode('utf-8', 'replace').strip()
        p.stderr.close()
        p.wait()
    if not got:
        raise RuntimeError('ffmpeg gave nothing (exit %s): %s' % (p.returncode, err[:300]))


def dist(a, b):
    """The RMS of two pictures' difference, dB (rows against rows)."""
    return np.sqrt(((a - b) ** 2).mean(axis=-1))


def chroma_dist(a, b):
    """One minus the correlation of chroma rows."""
    a = a - a.mean(axis=1, keepdims=True)
    b = b - b.mean(axis=1, keepdims=True)
    num = (a * b).sum(axis=1)
    den = np.sqrt((a * a).sum(axis=1) * (b * b).sum(axis=1)) + 1e-30
    return 1.0 - num / den


def novelty(P):
    """Change points per ten minutes of the pictures @p P (see the file comment)."""
    n = len(P)
    if n < 12:
        return None
    nov = np.zeros(n)
    for i in range(6, n - 2):
        nov[i] = dist(P[i:i + 3].mean(axis=0), P[i - 6:i].mean(axis=0))
    count = 0
    for i in range(n):
        if nov[i] > NOVELTY_DB and nov[i] >= nov[max(0, i - 6):i + 7].max():
            count += 1
    return count * 600.0 / (n * FRAME)


def pictures(path, start=0.0, seconds=0.0):
    """What the measures read: the ten-second pictures (n, 40), their mel powers relative to the whole (n, 40,
    linear), chromas (n, 12), the frames' power in dB, the K-weighted power a second, onsets and harmony changes a
    minute per minute block."""
    f = np.fft.rfftfreq(NFFT, 1.0 / SR)
    W = mel_bank(f)
    csel = (f >= 65.0) & (f < 2000.0)
    pc = np.round(12.0 * np.log2(f[csel] / 440.0)).astype(int) % 12
    b1, a1 = [1.53512485958697, -2.69169618940638, 1.19839281085285], [1.0, -1.69065929318241, 0.73248077421585]
    b2, a2 = [1.0, -2.0, 1.0], [1.0, -1.99004745483398, 0.99007225036621]
    z1 = z2 = None
    pics, lin, chromas, power, ksec = [], [], [], [], []
    ev, mv = [], []
    carry = np.zeros((2, 0))
    for x in blocks(path, start, seconds):
        # K-weighted power a second, the filters' state carried across blocks
        if z1 is None:
            z1 = np.zeros((2, 2))
            z2 = np.zeros((2, 2))
        y, z1 = signal.lfilter(b1, a1, x, axis=1, zi=z1)
        y, z2 = signal.lfilter(b2, a2, y, axis=1, zi=z2)
        pw = (y ** 2).sum(axis=0)
        ns = len(pw) // SR
        ksec.extend(pw[: ns * SR].reshape(ns, SR).mean(axis=1))
        m = 0.5 * (x[0] + x[1])
        if len(m) >= 30 * SR and float((m ** 2).mean()) > 1e-12:
            ev.append(texture.events(m))
            mv.append(texture.chroma(m)[1])
        # ten-second pictures (a short tail joins the next block)
        xm = np.concatenate((carry[0], m)) if carry.shape[1] else m
        nf = len(xm) // (FRAME * SR)
        for k in range(nf):
            seg = xm[k * FRAME * SR:(k + 1) * FRAME * SR]
            _, p = signal.welch(seg, SR, nperseg=NFFT)
            tot = p.sum()
            power.append(10.0 * np.log10(tot + 1e-30))
            band = W @ p
            d = 10.0 * np.log10(band / max(tot, 1e-30) + 1e-30)
            pics.append(np.maximum(d, d.max() - FLOOR_DB))
            lin.append(band / max(tot, 1e-30))
            c = np.bincount(pc, weights=p[csel], minlength=12)
            chromas.append(c / max(c.sum(), 1e-30))
        rest = xm[nf * FRAME * SR:]
        carry = rest[None, :] if len(rest) else np.zeros((2, 0))
    return np.array(pics), np.array(lin), np.array(chromas), np.array(power), np.array(ksec), ev, mv


def measure(path, start=0.0, seconds=0.0):
    """Every measure of the file comment for one file (None when silent or shorter than two minutes)."""
    P, _, C, L, ks, ev, mv = pictures(path, start, seconds)
    if len(P) < 12:
        return None
    keep = L > np.median(L) - 30.0
    out = {'minutes': round(len(P) * FRAME / 60.0, 2)}
    idx = np.nonzero(keep)[0]
    for name, lag in LAGS:
        # pairs whose both frames are kept
        a = idx[np.isin(idx + lag, idx)]
        out[name] = float(dist(P[a], P[a + lag]).mean()) if len(a) >= 6 else None
    out['drift_ratio'] = (out['drift_5m'] / out['drift_10s']) if out['drift_5m'] and out['drift_10s'] else None
    out['novelty'] = novelty(P[keep])
    out['events'] = float(np.mean(ev)) if ev else None
    out['moves'] = float(np.mean(mv)) if mv else None
    for name, lag in (('chroma_30s', 3), ('chroma_2m', 12), ('chroma_5m', 30)):
        a = idx[np.isin(idx + lag, idx)]
        out[name] = float(chroma_dist(C[a], C[a + lag]).mean()) if len(a) >= 6 else None
    if len(ks) >= 40:
        c = np.concatenate(([0.0], np.cumsum(ks)))
        lv = np.array([(c[i + 30] - c[i]) / 30.0 for i in range(0, len(ks) - 30 + 1, 10)])
        lv = -0.691 + 10.0 * np.log10(lv + 1e-12)
        lv = lv[lv > lv.max() - 40.0]
        out['loud30'] = float(np.percentile(lv, 95) - np.percentile(lv, 10))
    else:
        out['loud30'] = None
    return out


def place(v, q):
    """'<' below the first quartile, '>' above the third, ' ' inside."""
    if v is None or q is None:
        return '?'
    return '<' if v < q[0] else ('>' if v > q[2] else ' ')


def line(name, r, refs=None):
    """A file's measures as one line (with the place among the references when @p refs is given)."""
    if r is None:
        return '%-34s (silent or too short)' % name[:34]
    parts = []
    for k in KEYS:
        v = r.get(k)
        s = '  -  ' if v is None else ('%5.2f' % v if k.startswith(('drift', 'chroma')) else '%5.1f' % v)
        mark = place(v, refs.get(k)) if refs else ''
        parts.append('%s %s%s' % (k.replace('drift_', 'd').replace('chroma_', 'c'), s, mark))
    return '%-34s %5.1fm  ' % (name[:34], r['minutes']) + ' '.join(parts)


def quartiles(results):
    """Per measure the first quartile, the median and the third over the results that have it."""
    out = {'count': len(results)}
    for k in KEYS + ['minutes']:
        v = [r[k] for r in results if r.get(k) is not None]
        out[k] = [round(float(x), 3) for x in np.percentile(v, [25, 50, 75])] if v else None
        out[k + '_n'] = len(v)
    return out


def work(item):
    """One file measured (for the process pool); a negative start means an excerpt of @p seconds from 35 % in."""
    low_priority()
    path, start, seconds = item
    try:
        if start < 0.0:
            start = max(0.0, 0.35 * (texture.duration(path) - seconds))
        return path, measure(path, start, seconds)
    except Exception as e:  # a broken file must not stop a long run
        print('%s: %s' % (path, e), file=sys.stderr, flush=True)
        return path, None


def pick(refs, r):
    """The reference set to hold a result against: 'five' (five-minute excerpts) for a stretch under eight minutes
    when the file has it, else 'all'."""
    if refs is None or r is None:
        return None
    if r['minutes'] < 8.0 and 'five' in refs:
        return refs['five']
    return refs['all']


def main():
    args = sys.argv[1:]
    out = refs_path = build = None
    name = 'all'
    start, seconds, jobs = 0.0, 0.0, 1
    files = []
    i = 0
    while i < len(args):
        a = args[i]
        if a in ('--json', '--refs', '--build-refs', '--set', '--start', '--seconds', '--excerpt', '--jobs'):
            v = args[i + 1]
            i += 2
            if a == '--json':
                out = v
            elif a == '--refs':
                refs_path = v
            elif a == '--build-refs':
                build = v
            elif a == '--set':
                name = v
            elif a == '--start':
                start = float(v)
            elif a == '--seconds':
                seconds = float(v)
            elif a == '--excerpt':
                start, seconds = -1.0, float(v)
            else:
                jobs = max(1, min(3, int(v)))
        else:
            files.append(a)
            i += 1
    low_priority()
    refs = json.load(open(refs_path, encoding='utf-8')) if refs_path else None
    res = {}
    items = [(f, start, seconds) for f in files]

    def show(path, r):
        res[path] = r
        print(line(os.path.splitext(os.path.basename(path))[0], r, pick(refs, r)), flush=True)

    if jobs > 1:
        with ProcessPoolExecutor(jobs) as ex:
            for path, r in ex.map(work, items):
                show(path, r)
    else:
        for item in items:
            show(*work(item))
    if out:
        json.dump(res, open(out, 'w', encoding='utf-8'), indent=1)
    if build:
        good = [r for r in res.values() if r is not None]
        used = sorted(os.path.join(os.path.basename(os.path.dirname(p)), os.path.basename(p))
                      for p, r in res.items() if r is not None)
        doc = json.load(open(build, encoding='utf-8')) if os.path.exists(build) else {}
        doc.setdefault('what', 'motion.py on reference tracks of ten minutes and more: per measure the first quartile, '
                               'the median and the third quartile (and how many tracks had it). "all": whole tracks; '
                               '"five": five minutes from 35 % into the same tracks (for renders under eight '
                               'minutes). Statistics only.')
        doc[name] = quartiles(good)
        doc['tracks'] = used
        json.dump(doc, open(build, 'w', encoding='utf-8'), indent=1)


if __name__ == '__main__':
    main()
