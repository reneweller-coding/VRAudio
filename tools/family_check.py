"""The family's rules, checked: everything the user has had to ask about more than once, measured on Noctuary, Empyrean
and Zodiacal at once -- on the conductors' notes over a sample of each bank, and on the sound of rendered journeys.

    python family_check.py audit  [--out DIR] [--sample 512] [--seconds 300] [--synths noct,empy,zodi] [--build]
    python family_check.py render [--out DIR] [--journeys 8] [--seconds 600] [--synths noct,empy,zodi] [--build]
    python family_check.py measure FILE...
    python family_check.py all    [--out DIR] ...           audit, render and measure, one report
    python family_check.py refs                               rebuild refs/family_check.json from the references

--build takes each repository's build/msvc tree (what was just compiled) instead of bin/msvc (what is installed).
Everything runs at below-normal priority, muted; Empyrean and Zodiacal render one at a time behind
G:/Tools/Games/GPU_BELEGT.txt. Born 30.11.2026, night: the user, "Ich will morgen nicht wieder fuer jedes einzelne
Preset die gleichen Fragen stellen" -- after a journey picked at random broke the rules a day's work had meant to fix.

THE RULES (a preset or a render breaking one is listed by name)

On the notes (each synth's brain audit: the conductors and, in Empyrean, the foundation; from 30 s on):
  harmony   the pitch classes struck over 200 Hz in a minute, the median minute, at most 8 (the frame's mode is 7;
            the references' sounding tones: at most 7 in nine pieces of ten). The user: "klingt nicht harmonisch".
  tuning    at most 5 % of the note-pair-seconds more than 40 cents off an equal-tempered interval ("verstimmt").
  rubs      at most 5 % of the note-pair-seconds a minor second or ninth apart.
  notes     at least 2 conductor onsets a minute ("viel zu wenig Noten").
  audible   at most 20 % of the seconds with the lowest note under 30 Hz (Noctuary's pads cut under 70 Hz and its
            sources sound octaves up: listed, not counted).

On the sound (renders of journeys; Zodiacal, which renders no journeys, the presets its journeys play):
  bass      the heard share 56-141 Hz (ISO 226 at 70 dB, sones per third octave, windows of 30 s): median 2.5 % or
            more, and under the references' 10th percentile in at most a fifth of the windows ("kein Bass").
  presence  the heard share 1425-5700 Hz: median 12 % or more, under the references' 10th percentile in at most a
            fifth of the windows ("kaum Praesenz").
  mids      the heard share 449-1425 Hz: median at most 50 % (the references' 90th percentile; "mittenlastig").
  sounding  harmony as it sounds, not as it was chosen (the user: "nicht nur die reinen generierten Noten testen,
            sondern auch die wirklich generierten Toene"): the standing tones of the spectrum (see standing_tones())
            -- pitch classes a minute at most 8, out-of-tune pairs and tones off the grid at most the references'
            90th percentile.
  motion    Family/tools/motion.py: the timbre's drift over 2 and 5 minutes at least the references' first quartile
            ("zu starr") -- reported, not failed: a short render reads low.

The references: refs/family_check.json -- the tone windows of 40 of Robert Rich's arhythmic recordings, and the
standing tones of the motion references' tracks (Eno, Roach, Stars of the Lid, Lustmord, space ambient; Rich apart,
since he tunes justly on purpose). `refs` rebuilds it (the NAS must be reachable).
"""
import glob
import json
import math
import os
import random
import re
import statistics
import subprocess
import sys
import time

import numpy as np

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
import mix_audit as ma  # noqa: E402
import motion  # noqa: E402

VR = 'G:/Tools/VRAudio/'
NOCT, EMPY, ZODI = VR + 'AmbientSynth/', VR + 'AdditivAmbientSynth/', VR + 'GranularSynth/'
FLAG, PAUSE = r'G:\Tools\Games\GPU_BELEGT.txt', r'G:\Tools\Games\GPU_PAUSE.txt'
LOW = 0x00004000 | 0x08000000   # BELOW_NORMAL_PRIORITY_CLASS | CREATE_NO_WINDOW
REFS = os.path.join(HERE, 'refs', 'family_check.json')
NAS = '//192.168.178.75/SambaFestplatte/Musik/Alben/'
ENV = dict(os.environ, AMBIENT_MUTE='1', ADDITIV_MUTE='1', GRANULAR_MUTE='1', ZODIACAL_MUTE='1',
           AMBIENT_PACKS=NOCT + 'Library/Packs')


# --------------------------------------------------------------------------------------------------------------------
# the notes: brain audits

def exe(synth, name, build):
    """The tool's path: bin/msvc, or the build tree's Release output with --build."""
    if not build:
        return {'noct': NOCT, 'empy': EMPY, 'zodi': ZODI}[synth] + 'bin/msvc/' + name
    return {'noct': NOCT + 'build/msvc/Tools/render/Release/', 'empy': EMPY + 'build/msvc/Release/',
            'zodi': ZODI + 'build/msvc/Release/'}[synth] + name


def sample(synth, n):
    """Every k-th preset of the bank: names for Noctuary (its library), numbers for the others."""
    if synth == 'noct':
        sys.path.insert(0, NOCT + 'Tools/library')
        import music_audit
        names = sorted(music_audit.load_library(NOCT + 'Library/Packs'))
        return names[:: max(1, len(names) // n)][:n]
    total = 16384 if synth == 'empy' else 10240
    return [str(i) for i in range(0, total, max(1, total // n))][:n]


def run_audit(synth, names, seconds, out, build):
    """One audit process over the sample; its output file."""
    lst = os.path.join(out, synth + '_presets.txt')
    open(lst, 'w', encoding='utf-8').write('\n'.join(names) + '\n')
    path = os.path.join(out, synth + '_audit.txt')
    tool = exe(synth, {'noct': 'ambient_brain_audit.exe', 'empy': 'additiv_brain_audit.exe',
                       'zodi': 'granular_brain_audit.exe'}[synth], build)
    span = ['--hours', '%.6f' % (seconds / 3600.0)] if synth == 'noct' else ['--seconds', str(seconds)]
    cwd = {'noct': NOCT, 'empy': EMPY, 'zodi': ZODI}[synth]
    with open(path, 'w') as fo:
        subprocess.run([tool, '--presets', lst] + span, stdout=fo, stderr=subprocess.DEVNULL, env=ENV, cwd=cwd,
                       creationflags=LOW, check=True)
    return path


def note_rules(path, T):
    """Per preset of an audit (any of the three formats): onsets, harmony, lowest note, tuning, rubs."""
    data, cur = {}, None
    for line in open(path, errors='replace'):
        if line.startswith('# preset'):
            cur = line[len('# preset'):].strip()
            data[cur] = []
        elif line.startswith('E,') and cur:
            f = line.rstrip().split(',')
            if len(f) < 7:
                continue
            hz = float(f[7]) if len(f) == 8 else float(f[6])   # Noctuary carries the pitch class before the Hz
            data[cur].append((float(f[1]), int(f[2]), int(f[3]), int(f[4]), hz))
    rows = {}
    for name, ev in data.items():
        if not ev:
            continue
        on, spans, ons = {}, [], 0
        for t, src, o, note, hz in ev:
            k = (src, note)
            if o:
                on[k] = (t, hz)
                ons += src in (1, 2) and t >= 30
            elif k in on:
                t0, h = on.pop(k)
                spans.append((src, t0, t, h))
        spans += [(k[0], t0, T, h) for k, (t0, h) in on.items()]
        mins = {}
        for src, t0, t1, hz in spans:
            if src in (1, 2) and hz >= 200 and t0 >= 30:
                mins.setdefault(int((t0 - 30) // 60), set()).add(int(round(69 + 12 * math.log2(hz / 440))) % 12)
        cls = [len(mins.get(i, ())) for i in range(int((T - 30) // 60))]
        sub30 = n = pairs = wolf = rub = 0
        for s in range(30, int(T)):
            hz = sorted(sp[3] for sp in spans if sp[1] <= s < sp[2] and sp[3] > 0)
            n += 1
            sub30 += bool(hz) and hz[0] < 30
            for i in range(len(hz)):
                for j in range(i + 1, len(hz)):
                    d = 1200 * math.log2(hz[j] / hz[i])
                    pairs += 1
                    wolf += abs(d - 100 * round(d / 100)) > 40
                    rub += (25 < d < 150) or (1225 < d < 1350)
        rows[name] = dict(ons=ons * 60 / (T - 30), cls=statistics.median(cls) if cls else 0, sub30=sub30 / max(n, 1),
                          wolf=wolf / max(pairs, 1), rub=rub / max(pairs, 1))
    return rows


NOTE_RULES = [('harmony', lambda r: r['cls'] <= 8, 'cls'), ('tuning', lambda r: r['wolf'] <= 0.05, 'wolf'),
              ('rubs', lambda r: r['rub'] <= 0.05, 'rub'), ('notes', lambda r: r['ons'] >= 2, 'ons'),
              ('audible', lambda r: r['sub30'] <= 0.2, 'sub30')]


def report_notes(synth, rows):
    lines = ['%s: %d presets, %.0f s each' % (synth, len(rows), 0)]
    lines[0] = '%s: %d presets' % ({'noct': 'Noctuary', 'empy': 'Empyrean', 'zodi': 'Zodiacal'}[synth], len(rows))
    ok = True
    for rule, good, key in NOTE_RULES:
        bad = sorted((n for n, r in rows.items() if not good(r)), key=lambda n: rows[n][key])
        counted = not (rule == 'audible' and synth == 'noct')
        ok &= not bad or not counted
        lines.append('  %-8s %s %4d breaking%s%s' % (rule, 'ok  ' if not bad else ('FAIL' if counted else 'note'),
                                                    len(bad), ': ' if bad else '',
                                                    ', '.join(bad[:6]) + (' ...' if len(bad) > 6 else '')))
    return ok, lines


# --------------------------------------------------------------------------------------------------------------------
# the sound

F_ISO = [20, 25, 31.5, 40, 50, 63, 80, 100, 125, 160, 200, 250, 315, 400, 500, 630, 800, 1000, 1250, 1600, 2000, 2500,
         3150, 4000, 5000, 6300, 8000, 10000, 12500]
AF = [0.532, 0.506, 0.480, 0.455, 0.432, 0.409, 0.387, 0.367, 0.349, 0.330, 0.315, 0.301, 0.288, 0.276, 0.267, 0.259,
      0.253, 0.250, 0.246, 0.244, 0.243, 0.243, 0.243, 0.242, 0.242, 0.245, 0.254, 0.271, 0.301]
LU = [-31.6, -27.2, -23.0, -19.1, -15.9, -13.0, -10.3, -8.1, -6.2, -4.5, -3.1, -2.0, -1.1, -0.4, 0.0, 0.3, 0.5, 0.0,
      -2.7, -4.1, -1.0, 1.7, 2.5, 1.2, -2.1, -7.1, -11.2, -10.7, -3.1]
TF = [78.5, 68.7, 59.5, 51.1, 44.0, 37.5, 31.5, 26.5, 22.1, 17.9, 14.4, 11.4, 8.6, 6.2, 4.4, 3.0, 2.2, 2.4, 3.5, 1.7,
      -1.3, -4.2, -6.0, -5.4, -1.5, 6.0, 12.6, 13.9, 12.3]
BANDS = [('sub', 0, 56), ('bass', 56, 141), ('body', 141, 449), ('mid', 449, 1425), ('pres', 1425, 5700),
         ('air', 5700, 1e9)]
C = np.array(ma.THIRDS, dtype=float)


def _kw():
    from scipy import signal
    b1, a1 = [1.53512485958697, -2.69169618940638, 1.19839281085285], [1.0, -1.69065929318241, 0.73248077421585]
    b2, a2 = [1.0, -2.0, 1.0], [1.0, -1.99004745483398, 0.99007225036621]
    _, h1 = signal.freqz(b1, a1, worN=C, fs=48000)
    _, h2 = signal.freqz(b2, a2, worN=C, fs=48000)
    return 20 * np.log10(np.abs(h1 * h2))


KW = _kw()


def _iso(tab, f):
    return float(np.interp(math.log(min(max(f, 20.0), 12500.0)), np.log(F_ISO), tab))


def heard(th, level=70.0):
    """Each band's share of the loudness (sones) of third-octave powers @p th played at @p level dB SPL, K-weighted."""
    th = np.array(th)
    off = level - 10 * math.log10((10 ** ((th + KW) / 10)).sum())
    n = []
    for v, f in zip(th, C):
        spl = v + off
        af, lu, tf = _iso(AF, f), _iso(LU, f), _iso(TF, f)
        bf = (0.4 * 10 ** ((spl + lu) / 10 - 9)) ** af - (0.4 * 10 ** ((tf + lu) / 10 - 9)) ** af + 0.005135
        p = 40 * math.log10(bf) + 94 if bf > 0 else 0.0
        n.append(2 ** ((p - 40) / 10) if p >= 40 else (max(p, 0) / 40) ** 2.642)
    n = np.array(n)
    return {k: 100 * n[(C >= lo) & (C < hi)].sum() / n.sum() for k, lo, hi in BANDS}


def tone_windows(path, start=30.0, dur=0.0, win=30.0):
    x = ma.decode(path, 48000, start=start, dur=dur) if dur else ma.decode(path, 48000, start=start)
    n = int(win * 48000)
    out = []
    for i in range(0, x.shape[-1] - n + 1, n):
        seg = x[..., i:i + n]
        if float(np.mean(seg ** 2)) < 1e-10:
            continue
        f, pw = ma.power(seg, 48000, 1 << 14)
        out.append(heard(ma.thirds(f, pw)))
    return out


SR_T, N_T, HOP_T, BLOCK_T = 22050, 16384, 11025, 8
WIN_T = np.hanning(N_T)
LO_T, HI_T = int(60 / (SR_T / N_T)), int(4000 / (SR_T / N_T))


def _mono(path, start, dur):
    cmd = ['ffmpeg', '-v', 'error', '-ss', '%.2f' % start, '-i', path, '-t', '%.2f' % dur, '-ac', '1', '-ar',
           str(SR_T), '-f', 'f32le', '-']
    raw = subprocess.run(cmd, capture_output=True, creationflags=0x4000).stdout
    return np.frombuffer(raw, dtype=np.float32).astype(np.float64)


def _block_tones(db):
    top = db[LO_T:HI_T].max()
    if top < -100:
        return []
    cand = []
    for i in range(LO_T + 3, HI_T - 3):
        v = db[i]
        if v < top - 35 or v < db[i - 3:i + 4].max() or v < np.median(db[max(i - 32, 0):i + 32]) + 10:
            continue
        a, b, c = db[i - 1], db[i], db[i + 1]
        den = a - 2 * b + c
        cand.append((v, (i + (0.5 * (a - c) / den if den != 0 else 0.0)) * SR_T / N_T))
    cand.sort(reverse=True)
    out = []
    for v, hz in sorted(cand[:24], key=lambda t: t[1]):
        if not any(2 <= round(hz / g) <= 16 and abs(1200 * math.log2(hz / (round(hz / g) * g))) < 30 for _, g in out):
            out.append((v, hz))
    out.sort(reverse=True)
    return out


def standing_tones(path, start=30.0, dur=600.0):
    """Harmony as it sounds: spectra of 0.74 s every 0.5 s averaged over blocks of 4 s; the peaks 60 Hz .. 4 kHz (a
    local maximum, within 35 dB of the strongest, 10 dB over its surroundings), a harmonic sieve from the lowest up
    (within 30 cents of 2 .. 16 times a tone found is its partial); of those the tones that STAND -- within 20 dB of the
    block's strongest and again within 20 cents in the block before or after -- at most eight. Returns tones a block,
    pitch classes over 200 Hz a minute, the share of tone pairs more than 40 cents off an equal-tempered interval
    (wolf), a minor second or ninth apart (rub), and of tones more than 40 cents off the block's own grid (far)."""
    x = _mono(path, start, dur)
    if len(x) < SR_T * 20:
        return None
    bl = []
    nf = (len(x) - N_T) // HOP_T + 1
    for b in range(0, nf - BLOCK_T + 1, BLOCK_T):
        acc = sum(np.abs(np.fft.rfft(x[(b + k) * HOP_T:(b + k) * HOP_T + N_T] * WIN_T)) ** 2 for k in range(BLOCK_T))
        bl.append(_block_tones(10 * np.log10(acc / BLOCK_T + 1e-20)))
    nt, pairs, wolf, rub, far, ntone, mins = [], 0, 0, 0, 0, 0, {}
    for bi, t in enumerate(bl):
        if not t:
            nt.append(0)
            continue
        near = (bl[bi - 1] if bi > 0 else []) + (bl[bi + 1] if bi + 1 < len(bl) else [])
        st = [hz for v, hz in t if v >= t[0][0] - 20 and any(abs(1200 * math.log2(hz / h)) < 20 for _, h in near)][:8]
        nt.append(len(st))
        if not st:
            continue
        offs = [1200 * math.log2(h / 440.0) for h in st]
        grid = statistics.median([o - 100 * round(o / 100) for o in offs])
        for o, h in zip(offs, st):
            ntone += 1
            far += abs((o - grid) - 100 * round((o - grid) / 100)) > 40
            if h >= 200:
                mins.setdefault(bi * 4 // 60, set()).add(int(round(o / 100)) % 12)
        for i in range(len(st)):
            for j in range(i + 1, len(st)):
                d = abs(1200 * math.log2(st[j] / st[i]))
                if d <= 4800:
                    pairs += 1
                    wolf += abs(d - 100 * round(d / 100)) > 40
                    rub += (25 < d < 150) or (1225 < d < 1350)
    keys = sorted(mins)
    cls = [len(mins[k]) for k in keys[:-1]] or [len(mins[k]) for k in keys]
    return dict(tones=statistics.median(nt), cls=statistics.median(cls) if cls else 0, wolf=wolf / max(pairs, 1),
                rub=rub / max(pairs, 1), far=far / max(ntone, 1))


def measure(path, refs):
    """Every sound rule for one render: a dict of values and a list of the rules it breaks."""
    w = tone_windows(path)
    st = standing_tones(path)
    mo = motion.measure(path, 30.0)
    fl = refs['tone_floor']
    hq = refs['harmony']
    m = {k: float(np.median([x[k] for x in w])) for k in ('bass', 'pres', 'mid')}
    m['bass_low'] = float(np.mean([x['bass'] < fl['bass'] for x in w]))
    m['pres_low'] = float(np.mean([x['pres'] < fl['pres'] for x in w]))
    m.update({'s_' + k: v for k, v in (st or {}).items()})
    mref = motion.pick(json.load(open(os.path.join(HERE, 'refs', 'motion.json'))), mo) if mo else None
    for k in ('drift_2m', 'drift_5m', 'novelty'):
        m[k] = mo.get(k) if mo else None
    bad = []
    if m['bass'] < 2.5 or m['bass_low'] > 0.2:
        bad.append('bass')
    if m['pres'] < 12.0 or m['pres_low'] > 0.2:
        bad.append('presence')
    if m['mid'] > 50.0:
        bad.append('mids')
    if st and (st['cls'] > 8 or st['wolf'] > hq['wolf'][4] or st['far'] > hq['far'][4] or st['rub'] > hq['rub'][4]):
        bad.append('sounding')
    slow = [k for k in ('drift_2m', 'drift_5m') if m[k] is not None and mref and mref.get(k) and m[k] < mref[k][0]]
    m['static'] = slow
    return m, bad


def report_sound(files, refs):
    lines, ok = [], True
    lines.append('%-34s %6s %6s %6s | %5s %5s %5s %5s | %5s %5s | %s' % (
        'render', 'bass%', 'pres%', 'mid%', 'cls', 'wolf', 'rub', 'far', 'd2m', 'd5m', 'breaks'))
    for p in files:
        m, bad = measure(p, refs)
        ok &= not bad
        lines.append('%-34s %6.1f %6.1f %6.1f | %5.1f %5.2f %5.2f %5.2f | %5s %5s | %s%s' % (
            os.path.basename(p)[:34], m['bass'], m['pres'], m['mid'], m.get('s_cls', 0), m.get('s_wolf', 0),
            m.get('s_rub', 0), m.get('s_far', 0), '%.2f' % m['drift_2m'] if m['drift_2m'] else '-',
            '%.2f' % m['drift_5m'] if m['drift_5m'] else '-', ', '.join(bad) or 'ok',
            ('  (static over ' + ' and '.join(x[6:] for x in m['static']) + ')') if m['static'] else ''))
    return ok, lines


# --------------------------------------------------------------------------------------------------------------------
# renders

def wait_card(mine):
    while os.path.exists(FLAG) or os.path.exists(PAUSE):
        time.sleep(20)
    open(FLAG, 'w', encoding='utf-8').write(mine + '\n')


def free_card(mine):
    if os.path.exists(FLAG) and open(FLAG, encoding='utf-8').read().strip() == mine:
        os.remove(FLAG)


def slug(s):
    return re.sub(r'[^A-Za-z0-9]+', '_', s).strip('_').lower()


def render(out, synths, k, seconds, build, seed=3011):
    """K journeys of Noctuary and Empyrean, K journey-step presets of Zodiacal; the WAVs written."""
    rnd = random.Random(seed)
    files = []
    if 'noct' in synths:
        js = rnd.sample(sorted(glob.glob(NOCT + 'Library/Journeys/*.journey')), k)
        procs = []
        for j in js:
            base = os.path.join(out, 'noct_' + slug(os.path.basename(j)[:-8]))
            while len([p for p in procs if p.poll() is None]) >= 3:
                time.sleep(5)
            procs.append(subprocess.Popen(
                [exe('noct', 'ambient_render.exe', build), '--out', base + '.wav', '--seconds', str(seconds), '--cast',
                 'auto', '--near-auto', '--journey', j, '--journey-seed', '1', '--hour', '22'], cwd=NOCT, env=ENV,
                stdout=open(base + '.log', 'w'), stderr=subprocess.STDOUT, creationflags=LOW))
            files.append(base + '.wav')
        for p in procs:
            p.wait()
    gpu = [s for s in ('empy', 'zodi') if s in synths]
    if gpu:
        mine = 'family_check.py: Pruef-Renders Empyrean/Zodiacal'
        wait_card(mine)
        try:
            if 'empy' in gpu:
                txt = open(EMPY + 'Core/src/Journeys.inc', encoding='utf-8').read()
                for j in rnd.sample(re.findall(r'journey ([^\\"]+?)\\n', txt), k):
                    base = os.path.join(out, 'empy_' + slug(j))
                    subprocess.run([exe('empy', 'empy_render.exe', build), '--journey', j, '--journey-seed', '1',
                                    '--cast', 'auto', '--seconds', str(seconds), '--out', base + '.wav'], cwd=EMPY,
                                   env=ENV, stdout=open(base + '.log', 'w'), stderr=subprocess.STDOUT,
                                   creationflags=LOW, timeout=3600)
                    files.append(base + '.wav')
            if 'zodi' in gpu:
                txt = open(ZODI + 'Core/src/Journeys.inc', encoding='utf-8').read()
                steps = sorted({ln.split('|')[0].strip() for body in re.findall(r'journey [^\\"]+?\\n(.*?)"', txt)
                                for ln in body.split('\\n') if '|' in ln})
                for pr in rnd.sample(steps, k):
                    base = os.path.join(out, 'zodi_' + slug(pr))
                    subprocess.run([exe('zodi', 'zodi_render.exe', build), '--preset', pr, '--cast', 'auto',
                                    '--seconds', str(seconds), '--out', base + '.wav'], cwd=ZODI, env=ENV,
                                   stdout=open(base + '.log', 'w'), stderr=subprocess.STDOUT, creationflags=LOW,
                                   timeout=3600)
                    files.append(base + '.wav')
        finally:
            free_card(mine)
    return [f for f in files if os.path.exists(f)]


# --------------------------------------------------------------------------------------------------------------------
# references

def build_refs():
    """refs/family_check.json: tone-window floors from Rich's arhythmic recordings, standing tones from the motion
    references' tracks (Rich apart)."""
    rows = json.load(open(ZODI + 'Tools/audit/refs/rich_calm.json', encoding='utf-8'))['rows']
    allw = []
    for r in rows[:: max(1, len(rows) // 40)]:
        cand = glob.glob(os.path.join(NAS, 'Robert Rich', r['album'], glob.escape(r['track']) + '.*'))
        if cand:
            secs = float(r['seconds'])
            allw += tone_windows(cand[0], start=0.35 * secs, dur=min(300.0, 0.6 * secs))
    floor = {k: float(np.percentile([w[k] for w in allw], 10)) for k in ('bass', 'pres')}
    tracks = json.load(open(os.path.join(HERE, 'refs', 'motion.json')))['tracks']
    res = []
    for t in tracks:
        g, rest = t.split(': ', 1)
        if g == 'rich':
            continue
        artist, album, track = rest.split(' / ')
        cand = [c for c in glob.glob(os.path.join(NAS, artist, album, glob.escape(track) + '.*'))
                if c.lower().endswith(('.flac', '.mp3', '.wav', '.m4a', '.ogg'))]
        if not cand:
            continue
        secs = float(subprocess.run(['ffprobe', '-v', 'error', '-show_entries', 'format=duration', '-of', 'csv=p=0',
                                     cand[0]], capture_output=True, text=True).stdout.strip() or 0)
        m = standing_tones(cand[0], 0.35 * secs, 300.0) if secs > 60 else None
        if m:
            res.append(m)
    q = {k: [float(np.percentile([m[k] for m in res], p)) for p in (10, 25, 50, 75, 90)] for k in res[0]}
    json.dump({'what': 'family_check.py refs: tone_floor = 10th percentile of 30-s windows of Rich arhythmic (heard '
                       'at 70 dB); harmony = standing tones of the motion references without Rich, p10 p25 p50 p75 '
                       'p90', 'tone_floor': floor, 'windows': len(allw), 'harmony': q, 'tracks': len(res)},
              open(REFS, 'w'), indent=1)
    print('floor', floor, 'tracks', len(res))


# --------------------------------------------------------------------------------------------------------------------

def opts(argv):
    o = {'out': os.path.join(VR, 'Family', 'work', 'family_check', time.strftime('%Y%m%d_%H%M')), 'sample': 512,
         'seconds': 300, 'synths': ['noct', 'empy', 'zodi'], 'build': False, 'journeys': 8, 'render_seconds': 600}
    i = 0
    rest = []
    while i < len(argv):
        a = argv[i]
        if a == '--out':
            o['out'] = argv[i + 1]
            i += 2
        elif a == '--sample':
            o['sample'] = int(argv[i + 1])
            i += 2
        elif a == '--seconds':
            o['seconds'] = o['render_seconds'] = int(argv[i + 1])
            i += 2
        elif a == '--journeys':
            o['journeys'] = int(argv[i + 1])
            i += 2
        elif a == '--synths':
            o['synths'] = argv[i + 1].split(',')
            i += 2
        elif a == '--build':
            o['build'] = True
            i += 1
        else:
            rest.append(a)
            i += 1
    return o, rest


def main():
    cmd = sys.argv[1] if len(sys.argv) > 1 else ''
    o, rest = opts(sys.argv[2:])
    if cmd == 'refs':
        build_refs()
        return 0
    refs = json.load(open(REFS))
    lines, ok = [], True
    if cmd in ('audit', 'all'):
        os.makedirs(o['out'], exist_ok=True)
        for s in o['synths']:
            secs = o['seconds'] if cmd == 'audit' else 300
            rows = note_rules(run_audit(s, sample(s, o['sample']), secs, o['out'], o['build']), secs)
            good, ls = report_notes(s, rows)
            ok &= good
            lines += ls
            print('\n'.join(ls), flush=True)
    files = rest
    if cmd in ('render', 'all'):
        os.makedirs(o['out'], exist_ok=True)
        files = render(o['out'], o['synths'], o['journeys'], o['render_seconds'], o['build'])
    if cmd in ('measure', 'render', 'all') and files:
        good, ls = report_sound(files, refs)
        ok &= good
        lines += [''] + ls
        print('\n'.join(ls), flush=True)
    if cmd not in ('audit', 'render', 'measure', 'all'):
        print(__doc__)
        return 2
    if cmd != 'measure':
        open(os.path.join(o['out'], 'report.txt'), 'w', encoding='utf-8').write('\n'.join(lines) + '\n')
    print('\n' + ('every rule kept' if ok else 'RULES BROKEN (see above)'))
    return 0 if ok else 1


if __name__ == '__main__':
    sys.exit(main())
