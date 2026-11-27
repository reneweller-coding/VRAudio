"""What the bass does: how much of the sound lies under 200 Hz, which semitone owns it, how long it stays and how it moves.

    python bass.py FILE...                              a line per file
    python bass.py --json OUT FILE...                   the same as JSON
    python bass.py --refs refs/bass.json FILE...        every measure with its place among the references
    python bass.py --build-refs OUT --list LISTFILE     quartiles over the files of the list (one path a line)
    --refs-mode takes 300 s from 35 % into each file (as the references were measured); otherwise the whole file.
    --start S / --seconds N choose the stretch by hand, --jobs N measures N files at once (at most 3).

motion.py asks how the whole sound moves; this asks the same of the register under 200 Hz alone, where a drone's one
held tone can own a piece while the harmony above it moves. The file is decoded through motion.py's ffmpeg pipe (48 kHz
stereo) at below-normal priority.

Every ten seconds the power spectrum of the mid (Welch, 32768 points, 1.46 Hz a bin), its bins summed into semitones
(nearest equal-tempered semitone, A = 440 Hz). Frames more than 30 dB under the track's median loudness are left out.
"The low tone" of a frame is its strongest semitone between 30 and 200 Hz.

  share       the power 30 .. 200 Hz in dB of the power 30 Hz .. 8 kHz (median over the frames)
  top         the low tone's power in dB of the power 30 Hz .. 8 kHz (median): how much one tone owns the whole
  same        the share of the frames whose low tone is the track's commonest one (1: one tone all along)
  dwell       the median length of a run of frames with the same low tone, seconds (a run cut by the stretch's end
              counts as it stands, so a tone that never changes reads the stretch's length)
  m0 .. m6    when the low tone changes, the interval it moves by folded into 0 .. 6 semitones (0 unison or octave,
              1 semitone, 2 whole tone, 3 minor third, 4 major third, 5 fourth or fifth, 6 tritone), as shares
  fifth       the power on the low tone's fifth (its pitch class + 7, every octave of it between 60 and 220 Hz, summed)
              in dB of the low tone itself (median; floored at -60)
  octave      the same for its octaves (the same pitch class 60 .. 220 Hz, the low tone itself left out)
  spread      how many semitones under 200 Hz hold 80 % of the power 30 .. 200 Hz (median): 1 for a pure tone

The semitone sums are coarse at the bottom (a semitone at 30 Hz is 1.8 Hz, about one bin), and a tone's own partials
count as its octave and fifth: "fifth" and "octave" say how much power lies there, not whether a second voice plays it.
"""
import json
import os
import sys
from collections import Counter
from concurrent.futures import ProcessPoolExecutor

import numpy as np
from scipy import signal

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import motion  # noqa: E402
import texture  # noqa: E402

SR = motion.SR
NFFT = motion.NFFT
FRAME = 10
KEYS = ['share', 'top', 'same', 'dwell', 'm0', 'm1', 'm2', 'm3', 'm4', 'm5', 'm6', 'fifth', 'octave', 'spread']
EXCERPT = 300.0

_f = np.fft.rfftfreq(NFFT, 1.0 / SR)
_ALL = (_f >= 30.0) & (_f < 8000.0)
_REG = (_f >= 30.0) & (_f < 220.0)
_MIDI = np.round(69.0 + 12.0 * np.log2(np.maximum(_f[_REG], 1.0) / 440.0)).astype(int)
_M0 = int(_MIDI.min())
_IDX = _MIDI - _M0
_NS = int(_IDX.max()) + 1
_HZ = 440.0 * 2.0 ** ((np.arange(_NS) + _M0 - 69) / 12.0)
_LOW = _HZ < 200.0          # semitones that may be the low tone
_COMP = (_HZ >= 60.0) & (_HZ < 220.0)


def frames(path, start=0.0, seconds=0.0):
    """Per ten-second frame the semitone powers 30 .. 220 Hz and the power 30 Hz .. 8 kHz."""
    semis, tots = [], []
    rest = np.zeros(0)
    for x in motion.blocks(path, start, seconds):
        m = np.concatenate([rest, 0.5 * (x[0] + x[1])])
        n = len(m) // (FRAME * SR)
        for k in range(n):
            _, p = signal.welch(m[k * FRAME * SR:(k + 1) * FRAME * SR], SR, nperseg=NFFT)
            semis.append(np.bincount(_IDX, weights=p[_REG], minlength=_NS))
            tots.append(p[_ALL].sum() + 1e-30)
        rest = m[n * FRAME * SR:]
    return np.array(semis), np.array(tots)


def measure(path, start=0.0, seconds=0.0):
    """The measures of one stretch (see the module text), or None when it has fewer than six usable frames."""
    S, T = frames(path, start, seconds)
    if len(T) == 0:
        return None
    db = 10.0 * np.log10(T)
    keep = db > np.median(db) - 30.0
    S, T = S[keep], T[keep]
    if len(T) < 6:
        return None
    low = np.where(_LOW, S, 0.0)
    which = low.argmax(axis=1)
    top = low[np.arange(len(which)), which] + 1e-30
    r = {'frames': int(len(T)), 'minutes': round(len(T) * FRAME / 60.0, 2)}
    r['share'] = float(np.median(10.0 * np.log10(low.sum(axis=1) / T + 1e-30)))
    r['top'] = float(np.median(10.0 * np.log10(top / T)))
    notes = which + _M0
    mode, cnt = Counter(notes.tolist()).most_common(1)[0]
    r['same'] = cnt / len(notes)
    runs, run = [], 1
    moves = []
    for a, b in zip(notes[:-1], notes[1:]):
        if a == b:
            run += 1
        else:
            runs.append(run)
            run = 1
            d = abs(int(b) - int(a)) % 12
            moves.append(min(d, 12 - d))
    runs.append(run)
    r['dwell'] = float(np.median(runs)) * FRAME
    r['changes'] = len(moves)
    h = np.bincount(moves, minlength=7)[:7] / max(1, len(moves))
    for k in range(7):
        r['m%d' % k] = float(h[k]) if moves else None
    fifth, octave, spread = [], [], []
    pcs = (np.arange(_NS) + _M0) % 12
    for i, w in enumerate(which):
        pc = (w + _M0) % 12
        f5 = S[i][_COMP & (pcs == (pc + 7) % 12)].sum()
        o = _COMP & (pcs == pc)
        o[w] = False
        f8 = S[i][o].sum()
        fifth.append(max(-60.0, 10.0 * np.log10(f5 / top[i] + 1e-30)))
        octave.append(max(-60.0, 10.0 * np.log10(f8 / top[i] + 1e-30)))
        s = np.sort(low[i])[::-1]
        c = np.cumsum(s) / (s.sum() + 1e-30)
        spread.append(int(np.searchsorted(c, 0.8) + 1))
    r['fifth'] = float(np.median(fifth))
    r['octave'] = float(np.median(octave))
    r['spread'] = float(np.median(spread))
    r['note'] = int(mode)
    return r


def place(v, q):
    """Where @p v stands against the quartiles @p q: '<' under Q1, '>' over Q3, '=' between, '' without refs."""
    if q is None or v is None:
        return ''
    return '<' if v < q[0] else ('>' if v > q[2] else '=')


def line(name, r, refs=None):
    """One printed line for result @p r of file @p name, with the places against @p refs when given."""
    if r is None:
        return '%-40s  (too short or unreadable)' % name[:40]
    q = (lambda k: refs.get(k)) if refs else (lambda k: None)
    fmt = {'share': '%.1f', 'top': '%.1f', 'same': '%.2f', 'dwell': '%.0f', 'fifth': '%.1f', 'octave': '%.1f',
           'spread': '%.0f'}
    parts = []
    for k in KEYS:
        v = r.get(k)
        s = '-' if v is None else (fmt.get(k, '%.2f') % v)
        parts.append('%s %s%s' % (k, s, place(v, q(k))))
    return '%-40s  %s' % (name[:40], '  '.join(parts))


def quartiles(results):
    """Per measure the first quartile, the median and the third over the results that have it."""
    out = {'count': len(results)}
    for k in KEYS + ['minutes']:
        v = [r[k] for r in results if r.get(k) is not None]
        out[k] = [round(float(x), 3) for x in np.percentile(v, [25, 50, 75])] if v else None
        out[k + '_n'] = len(v)
    return out


def work(item):
    """One file measured (for the process pool); a negative start means 300 s from 35 % in."""
    motion.low_priority()
    path, start, seconds = item
    try:
        if start < 0.0:
            d = texture.duration(path)
            start, seconds = max(0.0, 0.35 * d), EXCERPT
            if start + seconds > d:
                start = max(0.0, d - seconds)
        return path, measure(path, start, seconds)
    except Exception as e:  # a broken file must not stop a long run
        print('%s: %s' % (path, e), file=sys.stderr, flush=True)
        return path, None


def track_name(path):
    """'Artist / Album / Track' from a path, as motion.json lists its references."""
    parts = os.path.normpath(path).replace('\\', '/').split('/')
    return ' / '.join(parts[-3:-1] + [os.path.splitext(parts[-1])[0]])


def groups(res):
    """Per group of refs/motion.json (if it is there) the median of every measure over its tracks."""
    mj = os.path.join(os.path.dirname(os.path.abspath(__file__)), 'refs', 'motion.json')
    if not os.path.exists(mj):
        return {}
    doc = json.load(open(mj, encoding='utf-8'))
    label = {}
    for t in doc.get('tracks', []):
        g, _, name = t.partition(': ')
        label[name] = g
    out = {}
    for path, r in res.items():
        g = label.get(track_name(path))
        if r is None or g is None:
            continue
        out.setdefault(g, []).append(r)
    who = {g: v.get('who', g) for g, v in doc.get('groups', {}).items()}
    return {g: {'who': who.get(g, g), 'count': len(v),
                'median': {k: round(float(np.median([r[k] for r in v if r.get(k) is not None])), 3)
                           for k in KEYS if any(r.get(k) is not None for r in v)}}
            for g, v in sorted(out.items())}


def main():
    args = sys.argv[1:]
    out = refs_path = build = None
    start, seconds, jobs = 0.0, 0.0, 1
    files = []
    i = 0
    while i < len(args):
        a = args[i]
        if a == '--refs-mode':
            start, seconds = -1.0, EXCERPT
            i += 1
            continue
        if a in ('--json', '--refs', '--build-refs', '--start', '--seconds', '--jobs', '--list'):
            v = args[i + 1]
            i += 2
            if a == '--json':
                out = v
            elif a == '--refs':
                refs_path = v
            elif a == '--build-refs':
                build = v
            elif a == '--start':
                start = float(v)
            elif a == '--seconds':
                seconds = float(v)
            elif a == '--list':
                files += [l.strip() for l in open(v, encoding='utf-8') if l.strip()]
            else:
                jobs = max(1, min(3, int(v)))
        else:
            files.append(a)
            i += 1
    if build and start == 0.0 and seconds == 0.0:
        start, seconds = -1.0, EXCERPT
    motion.low_priority()
    refs = json.load(open(refs_path, encoding='utf-8'))['all'] if refs_path else None
    res = {}
    items = [(f, start, seconds) for f in files]

    def show(path, r):
        res[path] = r
        print(line(os.path.splitext(os.path.basename(path))[0], r, refs), flush=True)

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
        doc = {'what': 'bass.py on reference tracks: 300 s from 35 % into each; per measure the first quartile, the '
                       'median and the third quartile (and how many tracks had it), and per group the medians. '
                       'Statistics only.',
               'all': quartiles(good), 'groups': groups(res)}
        json.dump(doc, open(build, 'w', encoding='utf-8'), indent=1)


if __name__ == '__main__':
    main()
