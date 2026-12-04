# Plan: Zodiacal's settings as rich as its siblings' (plan I of PLAN_GUI_FAMILY.md)

Rene, 04.12.2026: "Zudem scheint man bei Zodiacal auch im Allgemeinen viel weniger Einstellmoeglichkeiten zu haben."

Measured 04.12.2026 from the three parameter tables (Core/src/Params.cpp):

| synth    | parameters | sections |
|----------|-----------:|---------:|
| Noctuary | 705        | 61       |
| Empyrean | 455        | 75       |
| Zodiacal | 238        | 37       |

## Where Zodiacal is thin (family by family)

| family | Noctuary | Empyrean | Zodiacal | gap |
|---|---|---|---|---|
| Filter after the voice | Filter (On, Model, Cutoff, Resonance, Env Amount, Drift, Key Track, Drive, Fold, Morph, Key Dark), Z-Plane (13), Air (4) | Filter (Model, Cutoff, Resonance, Env, Key Track, Drift), Spectral Comb (4), Air (4) | none (Selection's Brightness/Noise/Focus choose grains, they do not filter) | **a voice filter** |
| Envelope | Attack, Decay, Sustain, Release, Vel to Attack | Attack, Decay, Sustain, Release | Attack, Release, Velocity | **Decay, Sustain** (a grain cloud that swells and settles) |
| Expression / MPE | Press Near/Bright/Level, Slide Filter/Z, Bend Range, MPE | MPE, Bend Range, Press, Press Depth, Slide, Slide Depth | none | **MPE** (bend, press, slide per note) |
| LFOs | 8 x (Shape, Rate, Phase, Depth, Mode, Table, Sync) | 4 x (Shape, Rate) + Sync page | 8 x (Shape, Rate) | **Phase, Depth, Sync (to the clock), Mode (per voice / global)** |
| Envelopes (mod) | 6 x (Mode, Time, Depth, Sync) | 2 x (Shape, Rate) | 6 x (Shape, Speed) | **Depth, Sync** |
| Tuning | 20 (Keys, A4, Purity, Purity Drift, Tide, Portamento, Self-Tune: Gravity/Stretch/Guard/Match, Transpose ...) | 10 (Keys, Ref Pitch, Purity, Tide, Self-Tune) | Scale, Root, Tune | **A4, Purity, Tide, Transpose, Portamento** (Self-Tune where a grain can follow) |
| Morph (A/B) | Morph (3) + slots | Morph + slots | none | **Morph A - B** (the engine has beginMorph for glides; two slots and a position) |
| Clock | Source, Tempo, Run | Sync (8) | none | **a clock** for the LFOs' sync and Rhythm's pulse |
| Space | 29 + Far Reverb 20 + Early Room 4 + Body 6 | 23 + Modal/Hall/Wave Room/Halo | Space 9, Near 5, Far 8, Room 5, Resonance 2 | close enough; **Early Room, Body** are candidates |
| Effects | Ensemble, Delay x2, Blur, Feedback, Patina, Loop, Cloud | Echo, Spectral Echo, Melt, Bloom, Loop | Blur, Ensemble, Delay x2, Loop, Feedback, Patina | close; **Bloom/Melt** are Empyrean's own (spectral) |
| Worlds | Cosmos 16, Memory 18, Near 56 | Weather, Night, Cosmos, Sky ... (many) | Sky (4 sounds), Near Events 10, Figures 11 | its own; leave |

## Phases (each: engine, parameters, presets keep their sound, tests, one GPU check, commit)

1. **Envelope Decay/Sustain + Vel to Attack** -- per voice on the CPU side of the voice (the grains' gain envelope);
   defaults that leave every preset as it sounds (Sustain 1, Decay any).
2. **A voice filter** -- per voice after the grains are summed (the family's Filter.h: LP/HP/BP/Notch/Peak/Formant,
   Cutoff, Resonance, Env Amount, Key Track, Drift); off by default. GPU cost: none (CPU, per voice).
3. **LFO Phase/Depth/Sync/Mode, Env Depth/Sync, a Clock** -- in Modulation.h (shared with Empyrean's code paths);
   defaults equal to today's behaviour.
4. **Tuning: A4, Purity, Tide, Transpose, Portamento** -- the tuning is the family's (Tuning.cpp); grains take the
   pitch at birth, so Portamento glides the voice's pitch target.
5. **MPE** -- per-note bend/press/slide into the grains' pitch and the voice filter.
6. **Morph A - B** -- two slots and a position over beginMorph's machinery; the Morph page as Empyrean's.

Every phase adds its knobs to the pages (ParamPageView), the dock's sources and the matrix's targets come with them.
Levels: none of the defaults changes a preset's level, so no re-measure; a phase that would (the filter on in
presets) asks first (memory: Zodiacal's levels are one performance -- ask before re-measuring).
