"""Minimal Standard MIDI File reader: notes per track with seconds, track names, tempo map, meta texts."""
import struct

def _vlq(b, i):
    v = 0
    while True:
        c = b[i]; i += 1
        v = (v << 7) | (c & 0x7F)
        if not c & 0x80:
            return v, i

def read(path):
    b = open(path, 'rb').read()
    assert b[:4] == b'MThd'
    fmt, ntr, div = struct.unpack('>HHH', b[8:14])
    i = 8 + struct.unpack('>I', b[4:8])[0]
    raw = []
    for _ in range(ntr):
        assert b[i:i+4] == b'MTrk', b[i:i+4]
        n = struct.unpack('>I', b[i+4:i+8])[0]
        raw.append(b[i+8:i+8+n]); i += 8 + n
    tracks, tempos = [], []
    for ti, t in enumerate(raw):
        j, tick, run = 0, 0, 0
        ev = []; name = ''; texts = []; keys = []
        while j < len(t):
            d, j = _vlq(t, j); tick += d
            s = t[j]
            if s == 0xFF:
                typ = t[j+1]; ln, j = _vlq(t, j+2); data = t[j:j+ln]; j += ln
                if typ == 0x03: name = data.decode('latin1')
                elif typ in (0x01, 0x06, 0x07): texts.append((tick, data.decode('latin1')))
                elif typ == 0x51: tempos.append((tick, int.from_bytes(data, 'big')))
                elif typ == 0x59: keys.append((tick, struct.unpack('bB', data)))
                continue
            if s in (0xF0, 0xF7):
                ln, j = _vlq(t, j+1); j += ln; continue
            if s & 0x80: run = s; j += 1
            st = run; hi = st & 0xF0
            if hi in (0xC0, 0xD0): a = t[j]; j += 1; ev.append((tick, hi, st & 15, a, 0)); continue
            a, c = t[j], t[j+1]; j += 2
            ev.append((tick, hi, st & 15, a, c))
        tracks.append(dict(name=name, ev=ev, texts=texts, keys=keys))
    tempos.sort()
    if not tempos or tempos[0][0] > 0: tempos.insert(0, (0, 500000))
    def sec(tick):
        s = 0.0; last_t, last_us = 0, tempos[0][1]
        for tt, us in tempos[1:]:
            if tt >= tick: break
            s += (tt - last_t) * last_us / 1e6 / div; last_t, last_us = tt, us
        return s + (tick - last_t) * last_us / 1e6 / div
    out = []
    for tr in tracks:
        on = {}; notes = []; bends = []
        for tick, hi, ch, a, c in tr['ev']:
            if hi == 0x90 and c > 0:
                on.setdefault((ch, a), []).append((tick, c))
            elif hi == 0x80 or (hi == 0x90 and c == 0):
                lst = on.get((ch, a))
                if lst:
                    t0, vel = lst.pop(0)
                    notes.append((sec(t0), sec(tick), a, vel, ch))
            elif hi == 0xE0:
                bends.append((sec(tick), ch, (c << 7 | a) - 8192))
        notes.sort()
        out.append(dict(name=tr['name'], notes=notes, bends=bends,
                        texts=[(sec(t), x) for t, x in tr['texts']], keys=[(sec(t), k) for t, k in tr['keys']]))
    return dict(div=div, fmt=fmt, tracks=out, tempos=[(sec(t), 60e6 / us) for t, us in tempos])
