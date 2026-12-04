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

## Status (04.12.2026, Rene: "Ja, bau das mal bitte alles ein. Vermessen wird erst ganz am Ende nach Abstimmung")
All six phases built, each with its own selftest, committed locally in GranularSynth; 74 new parameters, 316 in all. Every
new parameter is appended at the end of the table (keys and host ids of the old ones unchanged) and defaults to what
plays as before; a state saved before them loads them at their defaults. Checked: three presets (Cloud Bowl, 777,
6100), 40 s each at a fixed seed, rendered by zodi_render built from 9ca6714 (before plan I) and from phase 6 --
identical sample for sample. The full selftest is green. No level re-measure yet -- after Rene's word.
1. 6de2ee7 Decay, Sustain, Vel to Attack (Grains page, Voice box). testEnvelope.
2. 3de4f9a Noctuary's VoiceFilter byte for byte under Core/filter (Tools/family/sync_filter.py, ctest
   filter_in_sync), all fifteen models. The GPU sums every grain into the near, far and clear buses, so there is no
   output per voice: the filter sits on those buses (not the floor), before the resonators and the space -- the
   cloud's filter, as a paraphonic synth's: Env Amount follows the newest held voice, Key Track the voices' mean
   note. Kept out of Engine.h (the plugin builds without AVX2; the SSE-without-AVX path had a typo, a.v for a.m_v,
   fixed in Noctuary 7b002ed and synced to Empyrean 2460177 and Zodiacal 28e0ed9). Selection page, Filter box. testFilter.
3. 426faa7 LFO Phase/Depth/Sync/Mode (Global, Retrigger; Per Voice has no meaning for Zodiacal's instrument-wide
   sources), Env Depth/Sync, a clock (Internal at Tempo, or the host's tempo and position). The LFOs and envelopes as
   tables on their pages (a row each; ParamGroup::m_columns), Clock beside them; the inspector shows the new knobs.
   testLfoClock.
4. e5b24ea A4, Keys, Purity, Tide (+ period), Transpose (pure intervals, glided), Portamento (from the source's last
   note); one frequencyOf for every pitch. Conductor page: Tuning box, new Pitch box. testTuning.
5. e49fde6 MPE: bend, pressure, slide per channel (the master channel moves all), the wheel and channel pressure
   without MPE -- on the played notes only (the conductors are another player); Press Level/Bright/Near, Slide
   Filter. Grains page, Expression box. testMpe (with Portamento).
6. bd17779 Morph A - B: two slots (from the sound or a preset), A - B, Glide; the engine blends the parameters and the
   matrices (Morph.h), the corpus from the heavier side; a preset, a journey or the map switches it off (as
   Empyrean's). New Morph page under Modulation. testMorph.
Levels: none of the defaults changes a preset's level, so no re-measure; a phase that would (the filter on in
presets) asks first (memory: Zodiacal's levels are one performance -- ask before re-measuring).
