"""How a stretch of music is made, measured: noise against tone, mud against clarity, a wash against events.

    python texture.py FILE...                 a line per file
    python texture.py --json OUT FILE...      the same as JSON

Every measure reads the same 48 kHz stereo signal (ffmpeg decodes anything; --start and --seconds choose the stretch):

  noise_lo / noise_mid / noise_hi / noise_a
      How unpredictable the spectrum is from one moment to the next (the tonality measure of MPEG's psychoacoustic
      model 2: every bin of a 2048-point transform is predicted from the two frames before, in magnitude and phase;
      the error over the sum of what was and what was predicted, weighted by power). A held tone is 0, noise about
      0.6 .. 0.7. A band of partials a few hertz wide still counts as a tone (a slow beating); from about 20 Hz of width
      it is rough, and beyond the transform's resolution it is noise. Bands 100-400, 400-1600, 1600-6400 Hz, and
      noise_a over 100 Hz .. 10 kHz weighted as the ear weighs (A).
  contrast
      Peaks over valleys of the spectrum inside every third of an octave from 200 Hz to 6.4 kHz (a 16384-point
      transform: the loudest fifth of the bins against the quietest fifth, dB, the bands weighted by their power): lines
      with nothing between them read high, a filled spectrum -- noise, or many notes smeared over each other -- low.
  chroma
      The entropy of the twelve pitch classes' power (65 Hz .. 2 kHz, two-second frames), 0 one pitch class .. 1 all
      alike: how clearly a harmony stands.
  moves
      How often the harmony changes: two-second chroma frames whose correlation with the one before falls under 0.8, a
      minute.
  events
      Onsets a minute: peaks of the spectral flux (log bands, 23 ms frames) more than five median deviations over its
      running median.
  range
      Loudness as it moves: the 95th minus the 10th percentile of the three-second loudness (K-weighted), LU.
  coh / side
      The channels' coherence 500 Hz .. 2 kHz (1 placed, 0 diffuse) and the side under the mid there, dB.
  low_mid / pres / air
      The share of the power in 141-449 Hz, 1425-5700 Hz and above, dB of the whole (BalanceMatch's bands).
"""
import json
import math
import os
import subprocess
import sys

import numpy as np
from scipy import signal

SR = 48000


def decode(path, start=0.0, seconds=0.0):
    """The file as float stereo at 48 kHz, shape (2, n); from @p start for @p seconds (0: to the end)."""
    cmd = ['ffmpeg', '-v', 'error']
    if start > 0.0:
        cmd += ['-ss', '%.3f' % start]
    cmd += ['-i', path]
    if seconds > 0.0:
        cmd += ['-t', '%.3f' % seconds]
    cmd += ['-ac', '2', '-ar', str(SR), '-f', 'f32le', '-']
    raw = subprocess.run(cmd, capture_output=True).stdout
    x = np.frombuffer(raw, dtype=np.float32).astype(np.float64)
    return x[: len(x) // 2 * 2].reshape(-1, 2).T


def duration(path):
    """The file's length in seconds (0 when ffprobe cannot tell)."""
    p = subprocess.run(['ffprobe', '-v', 'error', '-show_entries', 'format=duration', '-of', 'csv=p=0', path],
                       capture_output=True, text=True)
    try:
        return float(p.stdout.strip())
    except ValueError:
        return 0.0


def a_weight(f):
    """The A-weighting as a power factor at the frequencies @p f."""
    f2 = np.maximum(f, 1.0) ** 2
    ra = (12194.0 ** 2 * f2 ** 2) / ((f2 + 20.6 ** 2) * np.sqrt((f2 + 107.7 ** 2) * (f2 + 737.9 ** 2)) * (f2 + 12194.0 ** 2))
    return (ra / 0.7943) ** 2


def noisiness(m):
    """The unpredictability per band and A-weighted (see the file comment)."""
    f, _, X = signal.stft(m, SR, window='hann', nperseg=2048, noverlap=2048 - 512, boundary=None, padded=False)
    r, ph = np.abs(X), np.angle(X)
    rp = 2.0 * r[:, 1:-1] - r[:, :-2]
    pp = 2.0 * ph[:, 1:-1] - ph[:, :-2]
    cr, cp = r[:, 2:], ph[:, 2:]
    err = np.sqrt((cr * np.cos(cp) - rp * np.cos(pp)) ** 2 + (cr * np.sin(cp) - rp * np.sin(pp)) ** 2)
    c = err / (cr + np.abs(rp) + 1e-12)
    w = cr ** 2
    out = {}
    for name, lo, hi in (('noise_lo', 100, 400), ('noise_mid', 400, 1600), ('noise_hi', 1600, 6400)):
        sel = (f >= lo) & (f < hi)
        out[name] = float((c[sel] * w[sel]).sum() / max(w[sel].sum(), 1e-30))
    sel = (f >= 100) & (f < 10000)
    wa = w[sel] * a_weight(f[sel])[:, None]
    out['noise_a'] = float((c[sel] * wa).sum() / max(wa.sum(), 1e-30))
    return out


def contrast(m):
    """Peaks over valleys inside every third of an octave, dB (see the file comment)."""
    f, _, X = signal.stft(m, SR, window='hann', nperseg=16384, noverlap=8192, boundary=None, padded=False)
    p = np.abs(X) ** 2
    total, acc = 0.0, 0.0
    k = 0
    while True:
        lo = 200.0 * 2.0 ** (k / 3.0)
        hi = lo * 2.0 ** (1.0 / 3.0)
        if hi > 6400.0:
            break
        k += 1
        band = p[(f >= lo) & (f < hi)]
        if band.shape[0] < 10:
            continue
        s = np.sort(band, axis=0)
        n = max(1, band.shape[0] // 5)
        top, bottom = s[-n:].mean(axis=0), s[:n].mean(axis=0)
        w = band.sum(axis=0)
        d = 10.0 * np.log10((top + 1e-30) / (bottom + 1e-30))
        acc += float((d * w).sum())
        total += float(w.sum())
    return acc / max(total, 1e-30)


def chroma(m):
    """(entropy 0 .. 1, harmony changes a minute)."""
    n = 2 * SR
    f, _, X = signal.stft(m, SR, window='hann', nperseg=n, noverlap=n // 2, boundary=None, padded=False)
    p = np.abs(X) ** 2
    sel = (f >= 65.0) & (f < 2000.0)
    pc = np.round(12.0 * np.log2(f[sel] / 440.0)).astype(int) % 12
    C = np.zeros((12, p.shape[1]))
    for k in range(12):
        C[k] = p[sel][pc == k].sum(axis=0)
    w = C.sum(axis=0)
    keep = w > 1e-4 * max(w.max(), 1e-30)
    if not keep.any():
        return 1.0, 0.0
    Cn = C[:, keep] / w[keep]
    ent = -(Cn * np.log(Cn + 1e-30)).sum(axis=0) / math.log(12.0)
    entropy = float((ent * w[keep]).sum() / w[keep].sum())
    moves = 0
    for i in range(1, Cn.shape[1]):
        a, b = Cn[:, i - 1], Cn[:, i]
        r = float(np.corrcoef(a, b)[0, 1]) if a.std() > 0 and b.std() > 0 else 1.0
        moves += r < 0.8
    minutes = Cn.shape[1] * 1.0 / 60.0
    return entropy, moves / max(minutes, 1e-9)


def events(m):
    """Onsets a minute from the spectral flux."""
    f, _, X = signal.stft(m, SR, window='hann', nperseg=2048, noverlap=1024, boundary=None, padded=False)
    p = np.abs(X) ** 2
    edges = 100.0 * 2.0 ** (np.arange(0, 21) / 3.0)   # thirds from 100 Hz to 10 kHz
    B = np.array([p[(f >= edges[i]) & (f < edges[i + 1])].sum(axis=0) for i in range(len(edges) - 1)])
    L = np.log10(B + 1e-9 * max(B.max(), 1e-30))
    flux = np.maximum(L[:, 1:] - L[:, :-1], 0.0).sum(axis=0)
    win = int(4.0 * SR / 1024)   # a running median over four seconds
    med = signal.medfilt(flux, win | 1)
    mad = np.median(np.abs(flux - med)) + 1e-9
    over = flux > med + 5.0 * 1.4826 * mad
    peaks = 0
    last = -10
    gap = int(0.15 * SR / 1024)
    for i in np.nonzero(over)[0]:
        if i - last > gap:
            peaks += 1
        last = i
    return peaks / (len(flux) * 1024.0 / SR / 60.0)


def loud_range(x):
    """The 95th minus the 10th percentile of the three-second K-weighted loudness, LU."""
    b1, a1 = [1.53512485958697, -2.69169618940638, 1.19839281085285], [1.0, -1.69065929318241, 0.73248077421585]
    b2, a2 = [1.0, -2.0, 1.0], [1.0, -1.99004745483398, 0.99007225036621]
    y = signal.lfilter(b2, a2, signal.lfilter(b1, a1, x, axis=1), axis=1)
    pw = (y ** 2).sum(axis=0)
    n = 3 * SR
    hop = SR
    if len(pw) < n:
        return 0.0
    c = np.concatenate(([0.0], np.cumsum(pw)))
    lv = np.array([(c[i + n] - c[i]) / n for i in range(0, len(pw) - n, hop)])
    lv = -0.691 + 10.0 * np.log10(lv + 1e-12)
    lv = lv[lv > lv.max() - 40.0]
    return float(np.percentile(lv, 95) - np.percentile(lv, 10)) if len(lv) else 0.0


def image(x):
    """(coherence, side under mid in dB) between 500 Hz and 2 kHz."""
    f, c = signal.coherence(x[0], x[1], SR, nperseg=4096)
    sel = (f >= 500) & (f < 2000)
    coh = float(np.sqrt(np.maximum(c[sel], 0.0)).mean())
    sos = signal.butter(4, [500, 2000], 'bandpass', fs=SR, output='sos')
    mid = signal.sosfilt(sos, 0.5 * (x[0] + x[1]))
    side = signal.sosfilt(sos, 0.5 * (x[0] - x[1]))
    return coh, float(10.0 * np.log10(((side ** 2).mean() + 1e-20) / ((mid ** 2).mean() + 1e-20)))


def shares(x):
    """BalanceMatch's bands' shares of the whole, dB: sub, bass, low mids, mids, presence, air."""
    f, p0 = signal.welch(x[0], SR, nperseg=1 << 14)
    _, p1 = signal.welch(x[1], SR, nperseg=1 << 14)
    p = p0 + p1
    edges = [20, 56, 141, 449, 1425, 5700, 22000]
    tot = p[(f >= edges[0]) & (f < edges[-1])].sum()
    return [float(10.0 * np.log10(max(p[(f >= edges[k]) & (f < edges[k + 1])].sum() / max(tot, 1e-30), 1e-12)))
            for k in range(6)]


def measure(x):
    """Every measure of the file comment for the stereo signal @p x (2, n)."""
    m = 0.5 * (x[0] + x[1])
    if len(m) < 8 * SR or float((m ** 2).mean()) < 1e-12:
        return None
    out = noisiness(m)
    out['contrast'] = contrast(m)
    out['chroma'], out['moves'] = chroma(m)
    out['events'] = events(m)
    out['range'] = loud_range(x)
    out['coh'], out['side'] = image(x)
    s = shares(x)
    out['sub'], out['bass'], out['low_mid'], out['mid'], out['pres'], out['air'] = s
    out['rms'] = float(10.0 * np.log10((x ** 2).mean() + 1e-20))
    return out


KEYS = ['noise_lo', 'noise_mid', 'noise_hi', 'noise_a', 'contrast', 'chroma', 'moves', 'events', 'range', 'coh', 'side',
        'low_mid', 'pres', 'air']


def line(name, r):
    """A file's measures as one line."""
    if r is None:
        return '%-34s (silent or too short)' % name[:34]
    return '%-34s ' % name[:34] + ' '.join(
        '%s %6.2f' % (k.replace('noise_', 'n_'), r[k]) if k not in ('moves', 'events') else '%s %5.1f' % (k, r[k])
        for k in KEYS)


def main():
    args = sys.argv[1:]
    out = None
    start, seconds = 0.0, 0.0
    files = []
    i = 0
    while i < len(args):
        if args[i] == '--json':
            out = args[i + 1]
            i += 2
        elif args[i] == '--start':
            start = float(args[i + 1])
            i += 2
        elif args[i] == '--seconds':
            seconds = float(args[i + 1])
            i += 2
        else:
            files.append(args[i])
            i += 1
    res = {}
    for f in files:
        r = measure(decode(f, start, seconds))
        res[f] = r
        print(line(os.path.splitext(os.path.basename(f))[0], r), flush=True)
    if out:
        json.dump(res, open(out, 'w', encoding='utf-8'), indent=1)


if __name__ == '__main__':
    main()
