"""Wrong notes in the generators, checked on the notes AND on the sound.

    python harmony_check.py render GEN [--seeds 1,2,3] [--minutes 4] [--out DIR] [--build] [--set KEY=VALUE ...]
    python harmony_check.py check DIR [DIR ...] [--json FILE] [--gen GEN] [--triggers a,b]
    python harmony_check.py all GEN [render options] [--keep-audio]   render, check, one summary; the audio is removed
                                                                       afterwards unless --keep-audio

GEN: phos (Phosphene), parh (Parhelion), tot (Totality), eph (Ephemeris), cine (Nacreous). A render DIR holds notes.mid,
mix.wav and stems/ (the generator's own --midi and --stems). Renders run at below-normal priority, three at a time.

Born 03.12.2026: the user, after the ambient synths' harmony rounds, "Auch da scheinen mir immer noch schiefe Toene
vorzukommen". What we learned on Noctuary (hidden-transpositions): the notes a composer chose are only half of it --
oscillator ratios, samples at their own pitch, tails into the next chord and detuned layers sound tones no note asked
for. So every check has a notes half and a sound half.

ON THE NOTES (notes.mid, pitched tracks only: not channel 10, not kick/perc/drums/ghost)
  chromatic  note-seconds outside the seven-tone set (major modes, harmonic and melodic minor) that best holds all
             notes of a 20-s window, per track. A wrong note in the composer shows here.
  rubs       pairs of notes sounding together at least 0.25 s a minor second, major seventh or minor ninth apart
             (compound too), seconds a minute, per track pair; 'low' = the lower note under 200 Hz (the bass rule).
  bass       seconds a minute in which a note rubs (m2/M7/m9) or stands a tritone over the lowest note sounding.
  chords     where the MIDI carries chord names (Nacreous' 'chords' track): note-seconds neither chord tone nor scale.

ON THE SOUND (stems/*.wav against the notes; spectra of 0.34 s every 0.1 s, 30 Hz .. 4 kHz)
  A standing tone = a spectral peak within 30 dB of the frame's strongest, 8 dB over its third-octave surroundings,
  found again within 25 cents in the frames before and after, and audible: no more than 6 dB under the mix at that
  frequency. Each is sorted:
    own      a partial (1..32) of a note of the stem's own track sounding then;
    other    a partial of a note of another track sounding then (bleed, or a stem without MIDI of its own);
    tail     a partial of a note that ended up to 4 s before (release, delay and reverb tails into the next chord);
    foreign  none of these -- a tone no note asked for: 'detuned' when more than 30 cents off the equal-tempered grid,
             'out' when outside the window's scale, 'in' when in the scale but no note's partial (a ratio, a sample at
             its own pitch, a resonator).
  Reported per stem as seconds a minute with an audible foreign / tail-clash tone, and the worst moments.
  tuning     per pitched track with a stem: the cents between each note (>= 0.3 s) and the stem's nearest peak to its
             fundamental or 2nd/3rd partial -- median and share beyond 25 cents.
  kick       the kick stem's pitch 150..320 ms after each kick note (its tail, past the pitch sweep): Hz, the note it is nearest, cents, and the interval
             to the window's bass note (a kick a semitone off the bass is the classic wrong low note).
"""
import glob
import json
import math
import os
import re
import subprocess
import sys
import time
from concurrent.futures import ThreadPoolExecutor

import numpy as np
from scipy.io import wavfile

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
import midiread  # noqa: E402

ROOT = 'G:/Tools/VRAudio/'
GENS = {
    'phos': ('PsytranceGenerator', 'phos_render.exe'),
    'parh': ('TranceGenerator', 'parh_render.exe'),
    'tot': ('TechnoGenerator', 'tot_render.exe'),
    'eph': ('BerlinSchoolGenerator', 'eph_render.exe'),
    'cine': ('CinematicGenerator', 'cine_render.exe'),
}
# Tracks whose MIDI notes select a sound rather than a pitch (the stem is then judged against the other tracks only).
TRIGGERS = {'phos': {'sfx', 'texture', 'vocal', 'field'}, 'parh': {'fx'}, 'tot': set(), 'eph': set(), 'cine': set()}
DRUMS = re.compile(r'^(kick|perc\d*|drums?|hats?|ghost|clap|snare|shaker|ride|crash|rim|tom|cymbal|djfx|fx\d*)$')
NAMES = ['C', 'C#', 'D', 'D#', 'E', 'F', 'F#', 'G', 'G#', 'A', 'A#', 'B']
SR, NFFT, HOP = 48000, 16384, 4800
LO_HZ, HI_HZ = 30.0, 2000.0


def hz(m):
    return 440.0 * 2 ** ((m - 69) / 12.0)


def name(m):
    m = int(round(m))
    return NAMES[m % 12] + str(m // 12 - 1)


def cents(a, b):
    return 1200.0 * math.log2(a / b)


# ------------------------------------------------------------------ scales

def _sets():
    out = []
    for kind, steps in (('maj', (0, 2, 4, 5, 7, 9, 11)), ('hmin', (0, 2, 3, 5, 7, 8, 11)),
                        ('mmin', (0, 2, 3, 5, 7, 9, 11))):
        for r in range(12):
            out.append((kind, r, frozenset((r + s) % 12 for s in steps)))
    return out


SETS = _sets()


def set_name(s):
    kind, r, _ = s
    return NAMES[r] + {'maj': ' major/modes', 'hmin': ' harmonic minor', 'mmin': ' melodic minor'}[kind]


def scale_windows(notes, end, win=20.0, hop=10.0):
    """[(t0, t1, set)] -- per window the seven-tone set that holds the most note-seconds (all pitched tracks)."""
    out = []
    t = 0.0
    while t < end:
        w = np.zeros(12)
        for a, b, m, v, ch, tr in notes:
            o = min(b, t + win) - max(a, t)
            if o > 0:
                w[m % 12] += o
        if w.sum() > 0:
            best = max(SETS, key=lambda s: (sum(w[p] for p in s[2]), s[0] == 'maj'))
            out.append((t, t + win, best))
        t += hop
    return out


def scale_at(wins, t):
    best = None
    for a, b, s in wins:
        if a <= t < b:
            if best is None or abs((a + b) / 2 - t) < abs((best[0] + best[1]) / 2 - t):
                best = (a, b, s)
    return best[2] if best else None


# ------------------------------------------------------------------ notes half

def load_notes(path, triggers=()):
    m = midiread.read(path)
    notes, tracks, chords, keys = [], [], [], []
    for ti, t in enumerate(m['tracks']):
        nm = t['name'].strip().lower()
        if nm == 'chords':
            chords = [(s, x) for s, x in t['texts']]
        keys += t['keys']
        pitched = [n for n in t['notes'] if n[4] != 9]
        if not pitched or DRUMS.match(re.sub(r'\s+', '', nm)) or nm in triggers:
            continue
        tracks.append(nm)
        notes += [(a, b, k, v, ch, nm) for a, b, k, v, ch in pitched if b > a]
    notes.sort()
    kicks = []
    for t in m['tracks']:
        if t['name'].strip().lower() in ('kick', 'drums'):
            kicks += [n[0] for n in t['notes'] if n[2] in (35, 36)]
    bpm = m['tempos'][0][1] if m['tempos'] else 120.0
    return dict(notes=notes, tracks=tracks, chords=chords, keys=keys, kicks=sorted(kicks), bpm=bpm,
                end=max((n[1] for n in notes), default=0.0))


CHORD = re.compile(r'^([A-G])([#b]?)(.*)$')
QUAL = {'': (0, 4, 7), 'm': (0, 3, 7), 'dim': (0, 3, 6), 'aug': (0, 4, 8), 'sus2': (0, 2, 7), 'sus4': (0, 5, 7),
        '7': (0, 4, 7, 10), 'maj7': (0, 4, 7, 11), 'm7': (0, 3, 7, 10), 'm9': (0, 3, 7, 10, 2), 'add9': (0, 4, 7, 2),
        'madd9': (0, 3, 7, 2), '6': (0, 4, 7, 9), 'm6': (0, 3, 7, 9), '9': (0, 4, 7, 10, 2), 'maj9': (0, 4, 7, 11, 2),
        '5': (0, 7), 'sus': (0, 5, 7), 'm7b5': (0, 3, 6, 10), 'dim7': (0, 3, 6, 9)}


def chord_pcs(text):
    m = CHORD.match(text.strip())
    if not m:
        return None
    r = (NAMES.index(m.group(1)) + {'#': 1, 'b': -1, '': 0}[m.group(2)]) % 12
    q = m.group(3).split('/')[0]
    iv = QUAL.get(q)
    if iv is None:
        iv = QUAL['m'] if q.startswith('m') and not q.startswith('maj') else QUAL['']
    pcs = {(r + i) % 12 for i in iv}
    if '/' in m.group(3):
        b = CHORD.match(m.group(3).split('/')[1])
        if b:
            pcs.add((NAMES.index(b.group(1)) + {'#': 1, 'b': -1, '': 0}[b.group(2)]) % 12)
    return pcs


def note_rules(N):
    notes, end = N['notes'], N['end']
    mins = max(end / 60.0, 1e-6)
    wins = scale_windows(notes, end)
    per = {t: dict(sec=0.0, chrom=0.0, chord_out=0.0, ex=[]) for t in N['tracks']}
    for a, b, m, v, ch, tr in notes:
        d = b - a
        per[tr]['sec'] += d
        s = scale_at(wins, (a + b) / 2)
        if s and m % 12 not in s[2]:
            per[tr]['chrom'] += d
            if d >= 0.2:
                per[tr]['ex'].append((d, a, name(m), set_name(s)))
    if N['chords']:
        ch = N['chords'] + [(end, '')]
        for a, b, m, v, c, tr in notes:
            mid = (a + b) / 2
            txt = next((ch[i][1] for i in range(len(ch) - 1) if ch[i][0] <= mid < ch[i + 1][0]), None)
            pcs = chord_pcs(txt) if txt else None
            s = scale_at(wins, mid)
            if pcs and s and m % 12 not in pcs and m % 12 not in s[2]:
                per[tr]['chord_out'] += b - a
    # rubs: sweep over overlapping pairs
    rubs, low = {}, {}
    rex = []
    act = []
    for n in notes:
        act = [o for o in act if o[1] > n[0] + 0.25]
        for o in act:
            ov = min(o[1], n[1]) - n[0]
            if ov < 0.25:
                continue
            iv = abs(o[2] - n[2])
            if iv % 12 in (1, 11) and iv != 0:
                key = tuple(sorted((o[5], n[5])))
                rubs[key] = rubs.get(key, 0.0) + ov
                if hz(min(o[2], n[2])) < 200:
                    low[key] = low.get(key, 0.0) + ov
                rex.append((ov, n[0], o[5] + ' ' + name(o[2]), n[5] + ' ' + name(n[2])))
        act.append(n)
    # against the lowest note sounding (0.1-s grid)
    bass_bad, bass_ex = 0.0, []
    grid = np.arange(0.0, end, 0.1)
    idx = 0
    act = []
    for t in grid:
        while idx < len(notes) and notes[idx][0] <= t:
            act.append(notes[idx])
            idx += 1
        act = [o for o in act if o[1] > t]
        if len(act) < 2:
            continue
        lo = min(act, key=lambda o: o[2])
        # over the bass: a minor second or ninth (any octave), a tritone (any octave), a major seventh in its octave
        bad = [o for o in act if o is not lo and ((o[2] - lo[2]) % 12 in (1, 6) or o[2] - lo[2] == 11)
               and t - max(o[0], lo[0]) >= 0.25]
        if bad:
            bass_bad += 0.1
            if not bass_ex or t - bass_ex[-1][0] > 2.0:
                o = bad[0]
                bass_ex.append((t, lo[5] + ' ' + name(lo[2]), o[5] + ' ' + name(o[2]),
                                {1: 'm2/m9', 6: 'tritone', 11: 'M7'}[(o[2] - lo[2]) % 12]))
    rex.sort(reverse=True)
    out = dict(minutes=round(mins, 2), tracks={}, rubs={}, low_rubs={}, bass_bad_per_min=round(bass_bad / mins, 2),
               bass_examples=bass_ex[:12], rub_examples=[(round(a, 2), round(b, 2), c, d) for a, b, c, d in rex[:12]],
               scales=sorted({set_name(s) for _, _, s in wins}, key=lambda x: -sum(set_name(s) == x for _, _, s in wins)))
    for t, p in per.items():
        if p['sec'] <= 0:
            continue
        p['ex'].sort(reverse=True)
        out['tracks'][t] = dict(note_sec=round(p['sec'], 1), chromatic=round(p['chrom'] / p['sec'], 4),
                                chord_out=round(p['chord_out'] / p['sec'], 4),
                                examples=[(round(a, 2), round(b, 2), c, d) for a, b, c, d in p['ex'][:6]])
    for k, v in sorted(rubs.items(), key=lambda kv: -kv[1]):
        out['rubs'][' x '.join(k)] = round(v / mins, 2)
    for k, v in sorted(low.items(), key=lambda kv: -kv[1]):
        out['low_rubs'][' x '.join(k)] = round(v / mins, 2)
    out['_wins'] = wins
    return out


# ------------------------------------------------------------------ sound half

def mono(path):
    sr, x = wavfile.read(path)
    x = x.astype(np.float32)
    if x.ndim > 1:
        x = x.mean(axis=1)
    if sr != SR:
        raise SystemExit('%s: %d Hz, want %d' % (path, sr, SR))
    return x


WIN = np.hanning(NFFT).astype(np.float32)
FREQ = np.fft.rfftfreq(NFFT, 1.0 / SR)
B_LO, B_HI = int(LO_HZ / (SR / NFFT)), int(HI_HZ / (SR / NFFT))


def spectra(x):
    """dB spectra, frames every HOP, bins B_LO..B_HI."""
    nf = max((len(x) - NFFT) // HOP + 1, 0)
    out = np.empty((nf, B_HI - B_LO), np.float32)
    for c in range(0, nf, 128):
        k = min(128, nf - c)
        fr = np.stack([x[(c + i) * HOP:(c + i) * HOP + NFFT] for i in range(k)]) * WIN
        sp = np.abs(np.fft.rfft(fr, axis=1))[:, B_LO:B_HI]
        out[c:c + k] = 20 * np.log10(sp + 1e-9)
    return out


def peaks(db_row, floor, side_hz=0.0):
    """[(bin_float, dB)] local maxima within 30 dB of the frame's top, 8 dB over the third-octave median. side_hz:
    a peak within that many Hz of one 3 dB stronger is taken for a sideband of the rhythm's amplitude modulation
    (a bass gated in sixteenths at 145 BPM has lines 9.7 Hz either side of each partial) and dropped."""
    top = db_row.max()
    if top < floor:
        return []
    lim = max(top - 30.0, floor)
    r = db_row
    cand = np.where((r[2:-2] >= r[1:-3]) & (r[2:-2] >= r[3:-1]) & (r[2:-2] >= r[:-4]) & (r[2:-2] >= r[4:])
                    & (r[2:-2] > lim))[0] + 2
    out = []
    for i in cand:
        f = FREQ[B_LO + i]
        w = max(int(i * 0.12), 3)
        med = np.median(r[max(i - w, 0):i + w + 1])
        if r[i] < med + 8.0:
            continue
        a, b, c = r[i - 1], r[i], r[i + 1]
        den = a - 2 * b + c
        out.append((B_LO + i + (0.5 * (a - c) / den if den != 0 else 0.0), float(b)))
    out.sort(key=lambda p: -p[1])
    if side_hz > 0:
        keep = []
        for b, v in out:
            if not any(abs(b - b2) * SR / NFFT < side_hz and v2 >= v + 3.0 for b2, v2 in keep):
                keep.append((b, v))
        out = keep
    return out[:24]


def bin_hz(b):
    return b * SR / NFFT


class NoteIndex:
    def __init__(self, notes):
        self.notes = notes
        self.starts = np.array([n[0] for n in notes]) if notes else np.zeros(0)

    def around(self, t0, t1, track=None, other=False):
        """Notes sounding in [t0, t1] (track: only it; other: all but it)."""
        i = np.searchsorted(self.starts, t1)
        out = []
        for n in self.notes[max(0, i - 4000):i]:
            if n[1] >= t0 and n[0] <= t1:
                if track is None or (n[5] == track) != other:
                    out.append(n)
        return out

    def ended(self, t0, t1):
        i = np.searchsorted(self.starts, t1)
        return [n for n in self.notes[max(0, i - 4000):i] if t0 <= n[1] < t1]


def partial_of(f, notes, tol=35.0, sub=False):
    """The note f is a partial of (1..32; sub: of the octave under it too -- a sub oscillator), or None."""
    for n in notes:
        f0 = hz(n[2]) / (2 if sub else 1)
        k = round(f / f0)
        if 1 <= k <= 32 and abs(cents(f, k * f0)) < tol:
            return n
    return None


def sideband_of(f, notes, f16, tol=1.5):
    """A line 1..4 sixteenth-rates beside a partial (1..16) of a note: the gate's or the rhythm's sideband."""
    for n in notes:
        f0 = hz(n[2])
        for k in range(1, 17):
            for j in (1, 2, 3, 4):
                if abs(abs(f - k * f0) - j * f16) < tol:
                    return n
    return None


def stem_track(stem, tracks):
    s = re.sub(r'[^a-z0-9]', '', re.sub(r'^(\d+_|mix_)', '', os.path.splitext(os.path.basename(stem))[0].lower()))
    for t in tracks:
        if re.sub(r'[^a-z0-9]', '', t) == s:
            return t
    for t in tracks:
        tt = re.sub(r'[^a-z0-9]', '', t)
        if tt and (s.startswith(tt) or tt.startswith(s)):
            return t
    return None


def sound_rules(d, N, wins):
    stems = sorted(glob.glob(os.path.join(d, 'stems', '*.wav')))
    stems = [s for s in stems if not re.search(r'(^|_)mix(_mix)?\.wav$', os.path.basename(s))]
    # the reference for 'audible' is the sum of the stems, not mix.wav: most generators level and master the mix,
    # so a stem's peak would always read far under it
    if not stems:
        return {}
    acc = None
    for sp in stems:
        x = mono(sp)
        acc = x if acc is None else (acc[:len(x)] + x[:len(acc)])
    mix = spectra(acc)
    idx = NoteIndex(N['notes'])
    res = {}
    for sp in stems:
        base = re.sub(r'^\d+_|^mix_', '', os.path.splitext(os.path.basename(sp))[0]).lower()
        tr = stem_track(sp, N['tracks'])
        if DRUMS.match(base) and base not in ('kick', 'drums'):
            continue
        x = mono(sp)
        if float(np.max(np.abs(x))) < 1e-4:
            continue
        S = spectra(x)
        n = min(len(S), len(mix))
        floor = float(np.percentile(S[:n].max(axis=1), 99)) - 50.0
        side = 2.3 * N['bpm'] / 60.0 * 4.0
        pk = [peaks(S[i], floor, side) for i in range(n)]
        if base in ('kick', 'drums'):
            res[base] = kick_rule(x, N, wins)
            continue
        cats = dict(own=0, other=0, side=0, tail=0, foreign_in=0, foreign_out=0, detuned=0)
        f16 = N['bpm'] / 60.0 * 4.0
        bad_frames = dict(tail=0, foreign=0)
        ex = []
        tuned = []
        for i in range(1, n - 1):
            t = (i * HOP + NFFT / 2) / SR
            prev = [bin_hz(b) for b, _ in pk[i - 1]]
            nxt = [bin_hz(b) for b, _ in pk[i + 1]]
            own = idx.around(t - 0.35, t + 0.1, tr) if tr else []
            oth = idx.around(t - 0.35, t + 0.1, tr, other=True) if tr else idx.around(t - 0.35, t + 0.1)
            gone = idx.ended(t - 4.0, t - 0.35)
            s = scale_at(wins, t)
            found = []
            # over the 8th partial of a low note its partials lie closer than a semitone (and a rhythm's sidebands
            # fill the gaps): nothing up there can be told from the note itself -- left to the tuning check
            ceil = 8 * max(hz(k[2]) for k in own) if own and max(hz(k[2]) for k in own) < 130 else 1e9
            for b, v in pk[i]:
                f = bin_hz(b)
                if f > ceil:
                    continue
                if not (any(abs(cents(f, g)) < 25 for g in prev) and any(abs(cents(f, g)) < 25 for g in nxt)):
                    continue
                mb = int(round(b)) - B_LO
                if v < mix[i, max(mb - 1, 0):mb + 2].max() - 6.0:
                    continue
                if own and partial_of(f, own, sub=True):
                    cats['own'] += 1
                    continue
                if oth and partial_of(f, oth):
                    cats['other'] += 1
                    continue
                if sideband_of(f, own + oth, f16):
                    cats['side'] += 1
                    continue
                found.append((f, v))
            # a harmonic sieve over what is left: the lowest tone stands for its partials
            found.sort()
            tones = []
            for f, v in found:
                if not any(2 <= round(f / g) <= 12 and abs(cents(f, round(f / g) * g)) < 30 for g, _ in tones):
                    tones.append((f, v))
            worst = None
            for f, v in tones:
                tl = partial_of(f, gone)
                m = 69 + 12 * math.log2(f / 440.0)
                off = (m - round(m)) * 100
                if tl:
                    # a tail only matters when it rubs what sounds now
                    now = own + oth
                    clash = any((round(m) - k[2]) % 12 in (1, 11) for k in now)
                    cats['tail'] += 1
                    if clash:
                        worst = worst or ('tail', f, off, 'tail of %s %s' % (tl[5], name(tl[2])))
                    continue
                if abs(off) > 30:
                    cats['detuned'] += 1
                    worst = ('detuned', f, off, '')
                elif s and round(m) % 12 not in s[2]:
                    cats['foreign_out'] += 1
                    worst = ('foreign', f, off, 'out of ' + set_name(s))
                else:
                    cats['foreign_in'] += 1
                    worst = worst if worst and worst[0] in ('detuned', 'foreign') else ('in', f, off, 'in scale')
            if worst:
                k = 'tail' if worst[0] == 'tail' else 'foreign'
                if worst[0] != 'in':
                    bad_frames[k] += 1
                if worst[0] != 'in' and (not ex or t - ex[-1][0] > 3.0):
                    sounding = sorted({name(k2[2]) for k2 in own + oth})[:8]
                    ex.append((round(t, 1), worst[0], round(worst[1], 1), name(69 + 12 * math.log2(worst[1] / 440)),
                               int(round(worst[2])), worst[3], ' '.join(sounding)))
        if tr:
            tuned = tuning(S, [nn for nn in N['notes'] if nn[5] == tr])
        mins = n * HOP / SR / 60.0
        res[base] = dict(track=tr, minutes=round(mins, 2), counts=cats,
                         foreign_sec_per_min=round(bad_frames['foreign'] * HOP / SR / mins, 2),
                         tail_clash_sec_per_min=round(bad_frames['tail'] * HOP / SR / mins, 2),
                         tuning=tuned, examples=ex[:14])
    return res


def tuning(S, notes):
    devs = []
    for a, b, m, v, ch, tr in notes:
        if b - a < 0.3:
            continue
        i = int(((a + b) / 2 * SR - NFFT / 2) / HOP)
        if i < 0 or i >= len(S):
            continue
        row = S[i]
        best = None
        for k in (1, 2, 3):
            f = k * hz(m)
            if f < LO_HZ or f > HI_HZ:
                continue
            lo = int(f * 2 ** (-80 / 1200) * NFFT / SR) - B_LO
            hi = int(f * 2 ** (80 / 1200) * NFFT / SR) + 1 - B_LO
            if lo < 1 or hi >= len(row) - 1 or hi <= lo:
                continue
            j = lo + int(np.argmax(row[lo:hi]))
            if row[j] < row.max() - 30:
                continue
            a2, b2, c2 = row[j - 1], row[j], row[j + 1]
            den = a2 - 2 * b2 + c2
            fb = bin_hz(B_LO + j + (0.5 * (a2 - c2) / den if den != 0 else 0.0))
            if fb <= 0:   # a flat top read as a parabola's foot (03.12.2026: crashed Parhelion's baseline)
                continue
            c = cents(fb, f)
            if best is None or abs(c) < abs(best):
                best = c
        if best is not None:
            devs.append(best)
    if len(devs) < 5:
        return None
    d = np.array(devs)
    return dict(n=len(d), median_cents=round(float(np.median(d)), 1), beyond_25=round(float(np.mean(np.abs(d) > 25)), 3))


def kick_rule(x, N, wins):
    if not N['kicks']:
        return None
    n = 8192
    w = np.hanning(n)
    f = np.fft.rfftfreq(n, 1 / SR)
    lo, hi = int(30 / (SR / n)), int(200 / (SR / n))
    seen = []
    idx = NoteIndex(N['notes'])
    for t in N['kicks'][::4][:200]:
        # 150 .. 320 ms after the hit: before 04.12.2026 it read from 40 ms, inside the pitch sweep, and read 1 .. 4
        # semitones sharp (Ephemeris' round)
        a = int((t + 0.15) * SR)
        seg = x[a:a + n]
        if len(seg) < n or np.max(np.abs(seg)) < 1e-4:
            continue
        sp = np.abs(np.fft.rfft(seg * w))[lo:hi]
        j = int(np.argmax(sp))
        if 0 < j < len(sp) - 1:
            a2, b2, c2 = np.log(sp[j - 1] + 1e-12), np.log(sp[j] + 1e-12), np.log(sp[j + 1] + 1e-12)
            den = a2 - 2 * b2 + c2
            fk = f[lo + j] + (0.5 * (a2 - c2) / den if den != 0 else 0.0) * SR / n
        else:
            fk = f[lo + j]
        nb = idx.around(t, t + 0.3)
        bass = min(nb, key=lambda o: o[2]) if nb else None
        seen.append((t, fk, bass))
    if not seen:
        return None
    fk = float(np.median([s[1] for s in seen]))
    m = 69 + 12 * math.log2(fk / 440)
    iv = {}
    for t, f1, b in seen:
        if b:
            k = int(round(69 + 12 * math.log2(f1 / 440)) - b[2]) % 12
            iv[k] = iv.get(k, 0) + 1
    tot = sum(iv.values()) or 1
    rub = sum(c for k, c in iv.items() if k in (1, 11, 6)) / tot
    return dict(hz=round(fk, 1), note=name(m), cents=int(round((m - round(m)) * 100)),
                spread_cents=round(float(np.std([cents(s[1], fk) for s in seen])), 1),
                vs_bass={['unison', 'm2', 'M2', 'm3', 'M3', 'P4', 'tritone', 'P5', 'm6', 'M6', 'm7', 'M7'][k]:
                         round(c / tot, 3) for k, c in sorted(iv.items())}, bass_rub=round(rub, 3))


# ------------------------------------------------------------------ driver

def check(d, triggers=()):
    N = load_notes(os.path.join(d, 'notes.mid'), triggers)
    nr = note_rules(N)
    wins = nr.pop('_wins')
    sr = sound_rules(d, N, wins) if os.path.isdir(os.path.join(d, 'stems')) else {}
    return dict(dir=d, notes=nr, sound=sr)


def report(r):
    L = ['== %s  (%.1f min, scales: %s)' % (r['dir'], r['notes']['minutes'], ', '.join(r['notes']['scales'][:3]))]
    nr = r['notes']
    L.append('  notes: bass rub/tritone %.2f s/min' % nr['bass_bad_per_min'])
    for t, p in sorted(nr['tracks'].items(), key=lambda kv: -kv[1]['chromatic']):
        L.append('    %-14s %6.1f s  chromatic %5.1f %%%s  %s' % (
            t, p['note_sec'], 100 * p['chromatic'],
            ('  chord-out %4.1f %%' % (100 * p['chord_out'])) if p['chord_out'] else '',
            '; '.join('%.1fs@%.1f %s' % (a, b, c) for a, b, c, d in p['examples'][:3])))
    if nr['rubs']:
        L.append('    rubs s/min: ' + ', '.join('%s %.2f' % kv for kv in list(nr['rubs'].items())[:8]))
    if nr['low_rubs']:
        L.append('    low rubs s/min: ' + ', '.join('%s %.2f' % kv for kv in list(nr['low_rubs'].items())[:6]))
    for e in nr['bass_examples'][:5]:
        L.append('    bass @%.1f %s vs %s (%s)' % e)
    L.append('  sound:')
    for s, p in r['sound'].items():
        if p is None:
            continue
        if 'hz' in p:
            L.append('    %-14s kick %.1f Hz = %s %+d c (spread %.1f c), vs bass %s, rub %.0f %%' % (
                s, p['hz'], p['note'], p['cents'], p['spread_cents'], p['vs_bass'], 100 * p['bass_rub']))
            continue
        tu = p['tuning']
        L.append('    %-14s foreign %5.2f s/min  tail-clash %5.2f s/min  %s%s' % (
            s, p['foreign_sec_per_min'], p['tail_clash_sec_per_min'],
            ' '.join('%s=%d' % kv for kv in p['counts'].items() if kv[1]),
            ('  tuning %+.1f c (%.0f %% > 25 c)' % (tu['median_cents'], 100 * tu['beyond_25'])) if tu else ''))
        for e in p['examples'][:4]:
            L.append('        @%s %s %.1f Hz %s %+d c %s | sounding: %s' % e)
    return '\n'.join(L)


def render(gen, seeds, minutes, out, build, sets):
    repo, exe = GENS[gen]
    path = os.path.join(ROOT, repo, 'build/msvc/bin' if build else 'bin/msvc', exe)
    if build:
        cand = glob.glob(os.path.join(ROOT, repo, 'build', 'msvc', '**', exe), recursive=True)
        path = max(cand, key=os.path.getmtime) if cand else path
    dirs = []

    def one(seed):
        d = os.path.join(out, '%s_%s' % (gen, seed))
        os.makedirs(os.path.join(d, 'stems'), exist_ok=True)
        cmd = [path, '--seed', str(seed), '--minutes', str(minutes), '--out', os.path.join(d, 'mix.wav'),
               '--midi', os.path.join(d, 'notes.mid'), '--stems', os.path.join(d, 'stems')]
        for s in sets:
            cmd += ['--set', s]
        t = time.time()
        p = subprocess.run(cmd, capture_output=True, text=True, creationflags=0x4000, cwd=os.path.dirname(path))
        open(os.path.join(d, 'render.log'), 'w').write(p.stdout + p.stderr)
        print('rendered %s seed %s rc %d in %.0f s' % (gen, seed, p.returncode, time.time() - t), flush=True)
        return d if p.returncode == 0 else None

    with ThreadPoolExecutor(3) as ex:
        dirs = [d for d in ex.map(one, seeds) if d]
    return dirs


def summary(rs):
    L = ['', '== SUMMARY over %d renders' % len(rs)]
    tr, st = {}, {}
    for r in rs:
        for t, p in r['notes']['tracks'].items():
            tr.setdefault(t, []).append(p['chromatic'])
        for s, p in r['sound'].items():
            if p and 'foreign_sec_per_min' in p:
                st.setdefault(s, []).append((p['foreign_sec_per_min'], p['tail_clash_sec_per_min'],
                                             p['tuning']['median_cents'] if p['tuning'] else None))
            elif p and 'hz' in p:
                st.setdefault(s, []).append(('kick', p['note'], p['cents'], p['bass_rub']))
    L.append('  bass rub/tritone s/min: ' + ' '.join('%.2f' % r['notes']['bass_bad_per_min'] for r in rs))
    for t, v in sorted(tr.items(), key=lambda kv: -max(kv[1])):
        L.append('  notes %-14s chromatic %% ' % t + ' '.join('%4.1f' % (100 * x) for x in v))
    for s, v in sorted(st.items()):
        L.append('  sound %-14s ' % s + '  '.join(str(x) for x in v))
    return '\n'.join(L)


def main():
    a = sys.argv[1:]
    if not a:
        print(__doc__)
        return
    cmd = a.pop(0)
    opt = dict(seeds='1,2,3,4,5,6', minutes='4', out=None, build=False, json=None, sets=[], gen=None, triggers=None,
               keep_audio=False)
    rest = []
    while a:
        x = a.pop(0)
        if x == '--build':
            opt['build'] = True
        elif x == '--keep-audio':
            opt['keep_audio'] = True
        elif x == '--set':
            opt['sets'].append(a.pop(0))
        elif x.startswith('--'):
            opt[x[2:]] = a.pop(0)
        else:
            rest.append(x)
    if cmd in ('render', 'all'):
        gen = opt['gen'] = rest[0]
        out = opt['out'] or os.path.join(ROOT, GENS[gen][0], 'work', 'harmony_check')
        dirs = render(gen, opt['seeds'].split(','), opt['minutes'], out, opt['build'], opt['sets'])
        if cmd == 'render':
            return
        rest = dirs
    rs = []
    gen = opt['gen'] or next((g for g in GENS if os.path.basename(os.path.normpath(rest[0])).startswith(g + '_')), None)
    trig = set(opt['triggers'].split(',')) if opt['triggers'] is not None else TRIGGERS.get(gen, set())
    trig.discard('')
    print('triggers (notes that pick a sound, not a pitch):', ', '.join(sorted(trig)) or '-')
    for d in rest:
        r = check(d, trig)
        rs.append(r)
        print(report(r), flush=True)
    print(summary(rs))
    if cmd == 'all' and not opt['keep_audio']:
        # 03.12.2026: the renders' stems are 0.7 to 4 GB each (a night's round left 240 GB on G:); the report, the JSON
        # and notes.mid stay, the audio goes unless --keep-audio
        gone = 0
        for d in rest:
            for f in glob.glob(os.path.join(d, '*.wav')) + glob.glob(os.path.join(d, 'stems', '*.wav')):
                gone += os.path.getsize(f)
                os.remove(f)
        print('audio removed: %.1f GB (--keep-audio keeps it)' % (gone / 1e9))
    js = opt['json'] or (os.path.join(os.path.dirname(rest[0].rstrip('/\\')), 'harmony_check.json') if rest else None)
    if js:
        json.dump(rs, open(js, 'w'), indent=1, default=str)
        print('json:', js)


if __name__ == '__main__':
    main()
