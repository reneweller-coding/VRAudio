"""journey_form.py: how a journey of the three ambient synths is composed (31.12.2026).

Until then every make_journeys.py spread twelve presets over a group and chained them by nearest neighbour. The research
of 31.12.2026 (docs/ARRANGEMENT.md in Noctuary's repository) found nobody who orders an album or a sleep concert that
way: a chain of nearest neighbours has no opening, no height and no way home, and its steps are uneven -- many too close
to be heard as a change, the last one a leap. What records, long mixes and the studies of them agree on is built here:

  a form       one height, seldom before two thirds of the way; what opens is inviting and near the group's middle; what
               closes is calm and long and takes up the colour of the opening. Four forms for the day (FORMS) and two
               for the night, each a curve of energy and one of brightness -- the two go their own ways.
  even steps   a step's distance in sound is a third to a half of what two presets of the pool drawn at random lie
               apart; two or three times, at the doors of the form, it is three quarters to the whole of it.
  lengths      no two neighbours alike (about one to one and a half), the longest 1.8 times the mean and at the height,
               the first a little under it, the last over it; what moves most by itself has the longest places.
  the seam     every glide long enough for its distance, never a pause: the pieces go over into one another (Rene,
               31.12.2026). What a step costs beyond the sound -- another tuning, a pair measured as broken, a jump of
               level -- is the synth's own to say (`cost`, `loud`).

A night falls asleep, has its fullest hours early (one to three and a half), is emptiest from four and a half to seven
-- thin, never silent -- and turns to the morning in its last three quarters of an hour. Its energy goes in waves of
about 95 minutes, its brightness in waves of about 130, so the two never meet the same way twice.

The search is simulated annealing over which presets stand where, with dice from the journey's title: the same bank gives
the same journeys.
"""
import math
import random
import zlib

#: Per form: energy and brightness as (position, percentile) points, the length against the mean, the doors (positions of
#: the wide steps) -- positions 0 .. 1 from the first preset to the last.
FORMS = {
    "Out and home": {
        "energy": [(0, .45), (.15, .35), (.4, .55), (.68, .93), (.85, .4), (1, .15)],
        "bright": [(0, .5), (.35, .25), (.6, .45), (.8, .8), (1, .45)],
        "length": [(0, 1.12), (.45, .95), (.64, 1.7), (.8, .95), (1, 1.05)], "doors": [.5, .78]},
    "Night drive": {
        "energy": [(0, .5), (.25, .72), (.55, .78), (.64, .9), (.8, .6), (1, .2)],
        "bright": [(0, .65), (.4, .4), (.75, .2), (1, .5)],
        "length": [(0, 1.12), (.3, .95), (.64, 1.7), (.8, 1.0), (1, 1.1)], "doors": [.18, .82]},
    "Slow descent": {
        "energy": [(0, .6), (.17, .85), (.45, .5), (.75, .2), (.9, .06), (1, .15)],
        "bright": [(0, .7), (.2, .75), (.6, .35), (.9, .1), (1, .3)],
        "length": [(0, 1.1), (.3, .85), (.65, 1.1), (.82, 1.7), (1, 1.2)], "doors": [.32, .68]},
    "Two sides": {
        "energy": [(0, .4), (.28, .75), (.45, .22), (.55, .35), (.75, .95), (.9, .4), (1, .15)],
        "bright": [(0, .65), (.3, .6), (.45, .35), (.6, .15), (.82, .65), (1, .55)],
        "length": [(0, 1.12), (.27, 1.2), (.5, .85), (.75, 1.7), (.9, .9), (1, 1.05)], "doors": [.5, .68]},
}
#: The night of one group: twelve steps, two to three hours.
NIGHT = {"energy": [(0, .6), (.2, .45), (.35, .5), (.65, .15), (.9, .08), (1, .2)],
         "bright": [(0, .6), (.3, .3), (.5, .4), (.8, .08), (1, .3)],
         "length": [(0, .72), (.5, .95), (.85, 1.35), (1, 1.2)], "doors": [.4]}
#: Which forms suit a theme's mood (space_themes.MOODS); None: any.
MOOD_FORMS = {None: ("Out and home", "Night drive", "Slow descent", "Two sides"), "dawn": ("Out and home", "Two sides"),
              "drift": ("Night drive", "Two sides", "Out and home"), "deep": ("Slow descent", "Out and home"),
              "storm": ("Two sides", "Night drive")}
STEP = (0.35, 0.55)    # an ordinary step, in medians of a random pair
DOOR = (0.75, 1.0)     # a door's
HOME = (0.25, 0.5)     # the last preset from the first
NEIGHBOUR = 1.22       # a long place against the mean, a short one the other way: about 1.5 between neighbours


def curve(points, u):
    """A curve through (position, value) points, eased between them by half a cosine."""
    for (a, x), (b, y) in zip(points, points[1:]):
        if u <= b:
            f = (u - a) / max(b - a, 1e-9)
            return x + (y - x) * (0.5 - 0.5 * math.cos(math.pi * min(max(f, 0.0), 1.0)))
    return points[-1][1]


def whole_night(hours):
    """The curves of a night of so many hours: functions energy(t) and bright(t) of its hours, percentiles."""
    def ease(a, b, u):
        return a + (b - a) * (0.5 - 0.5 * math.cos(math.pi * min(max(u, 0.0), 1.0)))
    dusk, dawn = min(0.75, 0.2 * hours), min(0.9, 0.2 * hours)

    def rich(t):   # how high the waves go: full from the first hour to three and a half, then sinking to a quarter
        return ease(1.0, 0.25, (t - 0.42 * hours) / max(0.14 * hours, 1e-9))

    def energy(t):
        if t > hours - dawn:
            return ease(energy(hours - dawn), 0.6, (t - hours + dawn) / dawn)
        w = (0.5 - 0.5 * math.cos(2 * math.pi * max(0.0, t - dusk) * 60.0 / 95.0)) ** 1.5
        return ease(0.55, 0.12 if t < 0.5 * hours else 0.06, t / dusk) + 0.4 * rich(t) * w

    def bright(t):
        if t > hours - dawn:
            return ease(bright(hours - dawn), 0.8, (t - hours + dawn) / dawn)
        w = 0.5 - 0.5 * math.cos(2 * math.pi * max(0.0, t - dusk) * 60.0 / 130.0)
        return ease(0.5, 0.28, t / dusk) - 0.2 * min(1.0, t / (0.7 * hours)) + 0.18 * rich(t) * w
    return energy, bright


def percentiles(values):
    """name -> its rank among the names, 0 .. 1."""
    order = sorted(values, key=lambda n: (values[n], n))
    return {n: (k + 0.5) / len(order) for k, n in enumerate(order)}


def _outside(x, zone):
    return zone[0] - x if x < zone[0] else x - zone[1] if x > zone[1] else 0.0


def _beyond(x, least, most):
    """How far a value lies under `least` or over `most` (None: no such edge, or no value)."""
    if x is None:
        return 0.0
    return max(0.0, least - x if least is not None else 0.0, x - most if most is not None else 0.0)


MOST_BEYOND = 25.0   # what a limit costs at the most: five widths out is out


def median_pair(names, dist, rng, pairs=2000):
    """What two of the names drawn at random lie apart, in the middle."""
    d = sorted(dist(*rng.sample(names, 2)) for _ in range(pairs))
    return d[len(d) // 2] or 1.0


class Composed:
    """A journey: its presets in order, its form's name, and per step the stay and the glide into it (seconds)."""

    def __init__(self, names, form, stays, glides, distances):
        self.names, self.form, self.stays, self.glides, self.distances = names, form, stays, glides, distances

    def ranges(self, spread=1.22, grid=5):
        """Per step ("m:ss-m:ss" of the stay, "m:ss-m:ss" of the glide), as a journey's file has them."""
        def text(s):
            s = int(round(s / grid) * grid)
            return "%d:%02d" % (s // 60, s % 60)
        return [("%s-%s" % (text(a / spread), text(a * spread)), "%s-%s" % (text(g / spread), text(g * spread)))
                for a, g in zip(self.stays, self.glides)]


def compose(title, pool, dist, energy, bright, moving, *, kind="journey", count=12, mean=360.0, mood=None, form=None,
            cost=None, loud=None, rough=None, places=None, limits=(), turns=9000):
    """A journey through `pool`.

    title     its name: the dice's seed and, unless `form` names one, the form's choice
    dist      dist(a, b): how different two presets sound, any scale
    energy, bright, moving  name -> value, any scale (ranked within the pool)
    kind      "journey", "night" (one group's) or "whole night" (count steps over mean * count seconds)
    mean      the mean stay in seconds
    cost      cost(a, b): what a step costs beyond the sound; 1 is as bad as a step a random pair's third too wide
    loud      name -> LUFS: a step of more than a decibel costs
    rough     name -> value: the opening and a night's presets are kept from the rougher ones
    places    per position the names that may stand there (a voyage through its groups in order), instead of the pool
    limits    rows (name -> value, least, most, width): what a preset holds ABSOLUTELY, its foundation and its highs as
              they are heard. Outside least .. most (None: open) it costs the square of the distance in widths; a name
              without a value costs what those with one cost in the mean: it is no better for not being known.
              (02.01.2027: everything above is a rank among the pool, so a pool of bright presets made a bright journey
              and nothing noticed -- the journeys of 31.12.2026 stood 4 dB higher over 1.4 kHz than those before them,
              and no term knew of the bass at all.)
    """
    rng = random.Random(zlib.crc32(("journey:" + title).encode("utf-8")))
    if places is not None:
        count, pool = len(places), sorted({n for p in places for n in p})
    pool = sorted(pool)
    count = min(count, len(pool))
    unit = median_pair(pool, dist, rng) if len(pool) > 2 else 1.0
    pe, pb, pm = percentiles(energy), percentiles(bright), percentiles(moving)
    if len(pe) > len(pool):   # ranks among the pool, whatever else the tables hold
        pe, pb, pm = (percentiles({n: t[n] for n in pool}) for t in (energy, bright, moving))
    pr = percentiles({n: rough[n] for n in pool}) if rough else None
    at = [k / max(1, count - 1) for k in range(count)]
    if kind == "whole night":
        hours = mean * count / 3600.0
        fe, fb = whole_night(hours)
        shape, name = NIGHT, "Whole night"
        want_e = [min(0.97, max(0.03, fe((k + 0.5) / count * hours))) for k in range(count)]
        want_b = [min(0.97, max(0.03, fb((k + 0.5) / count * hours))) for k in range(count)]
        doors = []
    else:
        name = "Night" if kind == "night" else form or rng.choice(MOOD_FORMS[mood])
        shape = NIGHT if kind == "night" else FORMS[name]
        want_e, want_b = [curve(shape["energy"], u) for u in at], [curve(shape["bright"], u) for u in at]
        doors = shape["doors"]
    # ---- the lengths: the form's, long and short by turns with the last one long
    length = [curve(shape["length"], u) * (NEIGHBOUR if (count - 1 - k) % 2 == 0 else 1 / NEIGHBOUR)
              for k, u in enumerate(at)]
    scale = sum(length) / count
    length = [x / scale for x in length]
    order = sorted(range(count), key=lambda k: length[k])
    want_m = [0.0] * count
    for r, k in enumerate(order):
        want_m[k] = (r + 0.5) / count
    wide = {max(1, min(count - 1, round(u * (count - 1)))) for u in doors} if count >= 8 else set()
    memo = {}
    beyond = dict.fromkeys(pool, 0.0)
    for v, least, most, width in limits:
        cost_of = {n: min(MOST_BEYOND, (_beyond(v[n], least, most) / width) ** 2) for n in pool if v.get(n) is not None}
        unknown = sum(cost_of.values()) / len(cost_of) if cost_of else 0.0
        for n in pool:
            beyond[n] += cost_of.get(n, unknown)

    def d(a, b):
        key = (a, b) if a < b else (b, a)
        if key not in memo:
            memo[key] = dist(*key) / unit
        return memo[key]

    def place(k, n):
        c = 0.5 * ((pe[n] - want_e[k]) / 0.13) ** 2 + 0.35 * ((pb[n] - want_b[k]) / 0.18) ** 2 + \
            0.25 * ((pm[n] - want_m[k]) / 0.35) ** 2
        if pr is not None and (k == 0 or kind != "journey"):
            c += 1.5 * (max(0.0, pr[n] - 0.6) / 0.2) ** 2
        return c + beyond[n]

    def step(k, a, b):   # into position k
        c = (_outside(d(a, b), DOOR if k in wide else STEP) / 0.12) ** 2
        if cost is not None:
            c += 9.0 * cost(a, b)
        if loud is not None:
            c += 0.5 * (max(0.0, abs(loud[a] - loud[b]) - 1.0) / 1.5) ** 2
        return min(c, 60.0)

    def around(s, ks):   # what the positions ks have to do with
        t = 0.0
        for k in ks:
            t += place(k, s[k])
        for k in {x for q in ks for x in (q, q + 1) if 0 < x < count}:
            t += step(k, s[k - 1], s[k])
        for k in {x for q in ks for x in (q, q + 2) if 1 < x < count}:   # not back where it just was
            t += (max(0.0, 0.3 - d(s[k - 2], s[k])) / 0.12) ** 2
        if kind == "journey" and places is None and (0 in ks or count - 1 in ks):
            t += 1.5 * (_outside(d(s[0], s[-1]), HOME) / 0.15) ** 2
        if cost is not None and (0 in ks or count - 1 in ks):   # the listener can have it go round
            t += min(9.0 * cost(s[-1], s[0]), 60.0)
        return t

    def choices(k):
        return places[k] if places is not None else pool

    # ---- begin with the nearest to each place's wish, then anneal
    s = []
    for k in range(count):
        free = [n for n in choices(k) if n not in s] or choices(k)
        s.append(min(free, key=lambda n: place(k, n) + (0.3 * step(k, s[-1], n) if s else 0.0)))
    near = [sorted(choices(k), key=lambda n: place(k, n))[:max(24, len(choices(k)) // 6)] for k in range(count)]
    total = around(s, range(count))
    best, least = list(s), total
    for turn in range(turns):
        heat = 3.0 * (0.02 ** (turn / turns))
        k = rng.randrange(count)
        if places is None and rng.random() < 0.4:
            j = rng.randrange(count)
            if j == k:
                continue
            t = list(s)
            t[k], t[j] = t[j], t[k]
            ks = (k, j)
        else:
            n = rng.choice(near[k] if rng.random() < 0.7 else choices(k))
            if n in s:
                continue
            t = list(s)
            t[k] = n
            ks = (k,)
        delta = around(t, range(count)) - total if count <= 6 else _delta(around, s, t, ks, count)
        if delta <= 0.0 or rng.random() < math.exp(-delta / heat):
            s, total = t, total + delta
            if total < least - 1e-9:
                best, least = list(s), total
    # ---- the glides: longer the wider the step, no more than a third of the shorter stay beside it
    stays = [mean * x for x in length]
    slow = 1.0 if kind == "journey" else 1.9
    glides = []
    for k in range(count):
        wide_by = d(best[k - 1], best[k]) if k > 0 else STEP[0]
        g = slow * (40.0 + 80.0 * min(1.2, wide_by))
        beside = min(stays[k], stays[k - 1]) if k > 0 else stays[0]
        glides.append(min(g, beside / 3.0))
    return Composed(best, name, stays, glides, [d(a, b) for a, b in zip(best, best[1:])])


def _delta(around, s, t, ks, count):
    """The change of the whole cost when s becomes t at the positions ks (every term that touches them, once)."""
    near = sorted({x for k in ks for x in range(k - 2, k + 3) if 0 <= x < count})
    if 0 in near or count - 1 in near:   # the way home ties the two ends together
        near = sorted(set(near) | {0, count - 1})
    return around(t, near) - around(s, near)
