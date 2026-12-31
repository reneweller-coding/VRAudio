"""scale_steps.py: how much two presets' scales have in common when a journey steps from one to the other (31.12.2026).

The ratios are read from the synths' own table (Core/src/Tuning.cpp, the same in all three). A step keeps the key of the
one before it where its own lies a semitone or a tritone away (Journey.h, journeyKey); what is counted is how many of
the leaving scale's tones the arriving one has too, within 15 cents -- the tones the conductor can hand over
(ClusterBrain::takeThread).
"""
import functools
import math
import pathlib
import re

CENTS = 15.0
TUNING = pathlib.Path(__file__).resolve().parents[2] / "AmbientSynth" / "Core" / "src" / "Tuning.cpp"


@functools.lru_cache(maxsize=None)
def table():
    """[(name, period, [cents of its degrees])] in the order of the Scale parameter."""
    text = TUNING.read_text(encoding="utf-8")
    arrays = {}
    for name, body in re.findall(r"const double (\w+)\[\] = \{(.*?)\};", text, re.S):
        arrays[name] = [1200.0 * math.log2(eval(x)) for x in re.sub(r"\s", "", body).split(",") if x]  # noqa: S307
    body = text[text.index("const BuiltinDef Builtins[]"):text.index("constexpr int NumBuiltins")]
    out = [("12-TET", 2.0, [100.0 * k for k in range(12)])]
    for name, period, arr in re.findall(r'def\( "([^"]+)", ([\d.]+), (\w+) \)', body):
        out.append((name, float(period), arrays[arr]))
    return out


def index_of(scale):
    """A scale's place in the table, from its name or number; None when it is not one of the table's."""
    names = [n for n, _, _ in table()]
    if str(scale) in names:
        return names.index(str(scale))
    try:
        k = int(float(scale))
    except (TypeError, ValueError):
        return None
    return k if 0 <= k < len(names) else None


def journey_key(before, own):
    d = (own - before) % 12
    return before if d in (1, 11) else (before + 7) % 12 if d == 6 else own


@functools.lru_cache(maxsize=None)
def _shared(a, b, shift):
    ta, tb = table()[a], table()[b]
    if ta[1] != 2.0 or tb[1] != 2.0:   # Bohlen-Pierce has no octave: nothing but the root is common
        return 1.0 if a == b and shift == 0 else 0.1
    # 12-TET holds every key: what plays there is a mode of seven, so it stands for the major and the minor one
    def modes(k):
        cents = table()[k][2]
        if k != 0:
            return [cents]
        return [[0, 200, 400, 500, 700, 900, 1100], [0, 200, 300, 500, 700, 800, 1000]]
    best = 0.0
    for ma in modes(a):
        for mb in modes(b):
            hits = 0
            for x in ma:
                if any(abs((x - y - shift * 100.0 + 600.0) % 1200.0 - 600.0) <= CENTS for y in mb):
                    hits += 1
            best = max(best, hits / len(ma))
    return best


def shared(scale_a, key_a, scale_b, key_b):
    """The share of the leaving scale's tones the arriving one has, 0 .. 1 (0.5 where a scale is not in the table)."""
    a, b = index_of(scale_a), index_of(scale_b)
    if a is None or b is None:
        return 0.5
    ka, kb = int(key_a) % 12, int(key_b) % 12
    return _shared(a, b, (journey_key(ka, kb) - ka) % 12)
