# Plan: the three ambient synths' panels alike (Noctuary, Empyrean, Zodiacal)

Rene, 04.12.2026 evening, after the first rounds (headings, names, Journeys/Map pages, Chords on Tuning, space
journeys; commits Noctuary 356dac2/794edf9/e65cc99, Empyrean 13cfc6c/9e65806/26123de, Zodiacal c18efd0/55aa201/5860708):

> Die Cast- und Conductor-Tabs sehen noch sehr unterschiedlich aus. Z.B. haben Empyrean und Zodiacal nicht die
> Noten-Ansicht von Noctuary (... neben den Balken die konkrete Note ...). Bei Noctuary ist im Cast ziemlich viel
> leerer Platz auf der linken Seite. Zudem waere der Harmony-Teil nicht besser direkt vor dem Journeys-Teil? (Space und
> Modulation nach links). Ich finde die Morph-Sachen auch noch recht unintuitiv: Was hat Morph mit den Journeys zu tun?
> Die Map ist bei Noctuary auch noch voellig anders ... Die Journey-Ansicht bei Zodiacal sieht auch voellig anders aus
> (und zwar nicht auf eine gute Art). Auch das Modulations-Tab ist bei Zodiacal komplett anders. Und was zeigt oben
> links das Fenster unter Grains ...? Zudem scheint man bei Zodiacal viel weniger Einstellmoeglichkeiten zu haben. Auch
> das einfache Ziehen der Modulatoren auf die Ziele gibt es nicht.

Standing rules: no knob, button or display disappears; fewer tabs rather than more; no page may scroll at 1280 x 860
(Empyrean's layout test); every parameter on exactly one page (Noctuary's paramsMissingFromPages).

## A. Heading order (all three) -- small
Sound, Worlds, Space, Modulation, Harmony, Journeys (Harmony next to Journeys: it plays the sound, it does not shape it).

## B. Morph out of Journeys -- small/medium
Morph (A/B slots, position, glide) belongs to Modulation in all three. The Journeys page holds only the journey box
(choose, Play, Stop, write, save, Night ...) and the timeline. Noctuary: the journey cells are extra cells of the
"Morph" section -- give them a section of their own; Empyrean: JourneyPage's Glide/Morph/slots boxes move to the
Modulation page; Zodiacal: no morph.

## C. The note view in all three -- medium
Noctuary's conductor note view (the brain views: bars of the notes over time) on Empyrean's and Zodiacal's Conductor
pages too; in all three the note's name beside each bar (C4, F#3 ...).

## D. Cast and Conductor pages alike -- medium
Same arrangement in all three: the cast view (who plays what) beside its knobs; Noctuary's Cast page has empty space
on the left -- the view takes the width. Conductor: Conductor/Register/Floor/Harmony/Brain 2 boxes in the same order,
the note view as the page's picture.

## E. Map page alike -- medium
Noctuary's map lives in the browser; give it a Map page as Empyrean's (the map in a box on the left, Map and Route
boxes, the route list with Play/Stop/Loop, waypoints) -- the browser keeps its map too.

## F. Zodiacal's Journeys page as Empyrean's -- medium
Port Empyrean's JourneyView/JourneyTimeline look (bands, names in the blocks, the draft band, Night ...), not the
first approximation of 04.12.

## G. Zodiacal's modulation as Empyrean's -- large
Empyrean's Modulation page (the matrix with its rows) and the mod dock at the bottom (LFO/Env/Macro tiles, the
inspector, drag a source onto a knob). Zodiacal has LFOs 1-8, Env 1-6, macros, Lenia/Reservoir/Risset and a matrix
page -- the sources exist, the dock and drag-and-drop do not.

## H. Zodiacal's top-left picture -- small
It is the corpus map: every place a grain may start (72,385 units of the recordings) by noisiness (x) and brightness
(y), lit when the GPU picks it. Nearly every unit measures noise 0, so they all sit on the left edge -- the flicker on
the y axis. Either spread x by rank (percentiles) or give the place to the note view (C).

## I. Zodiacal's fewer settings -- large, engine work
Compare its parameters with Empyrean's/Noctuary's per family (filter, envelope, effects, space) and add what a granular
engine can carry; needs its own plan.

Order proposed: A, B, H, C, D, F, E, then G, then I. Rene, 04.12.2026: "Ja bitte gehe so vor" -- and finer journey
headings with good names, the space journeys split by region.

## Status
- A done 04.12.2026 (all three: Sound, Worlds, Space, Modulation, Harmony, Journeys).
- Journey headings done 04.12.2026: every journey carries "# group: <heading>" (make_journeys.py of each synth via
  space_themes.py: regions for the space themes, "Space: Voyages", "Whole Nights", families by whole night or
  keyword, Noctuary's families Slumber/Abyss/Rites/Frost/Albion/Radiance/Space: The Packs, Crossings); the boxes
  group by it: Space first, Whole Nights, families A-Z, More, Yours.
- B done 04.12.2026: Noctuary's journey cells in a section of their own (Journeys page), Morph with Macros/Vector on
  Modulation; Empyrean's Morph page (Glide, Morph, slots) under Modulation, the Journeys page the journeys and the
  timeline alone, the night director under the journeys (Empyrean 4273b7b).
- H 04.12.2026: Zodiacal's corpus map across by rank (noise, ties by how far from one note), "one note < > noise",
  bright/dark named; on the Harmony pages the place shows the notes instead (C).
- C 04.12.2026: the roll with the notes named where each bar begins and the notes sounding now at the right edge --
  Noctuary's three rolls; Empyrean's NotesView on the new Conductor and Autoplay pages (the Conductor page scrolled by
  a row at 1280 x 860: split as Noctuary's, MPE by the envelope on Cloud & Filter, where Noctuary has Expression);
  Zodiacal's picture on Conductor and Chords. Empyrean's layout test measured the pages behind with a stale width --
  now each page in front.
- F 04.12.2026: Zodiacal's timeline as Empyrean's band (glide ramps, names on the blocks, hours, the step under way
  filling); each step's hold and glide as the block's tooltip.
- D 04.12.2026: Noctuary's Cast page one row -- the knobs at the left, the cast view takes the width and the height
  (no empty column under the knobs); Empyrean's Harmony pages Conductor, Autoplay, Cast, Tuning as Noctuary's, each
  conductor page with its roll.
- E 04.12.2026: Noctuary's Map page -- the Map and Route knobs, the browser's map a second time (big), the route with
  its waypoints (travel, hold, radius to type, x to remove), + Cursor, + Preset, Clear, Route ...; the browser keeps
  its map; the Map/Route parameters now on a page (paramsMissingFromPages no longer skips them).
- G 04.12.2026: Zodiacal's mod dock (the sources as chips along the bottom, Empyrean's), the inspector over the pages'
  bottom (a source's trace, its own knobs, its rows), a chip dragged onto a knob modulates it, the rows as arcs round
  the knobs, a knob's right-click menu with its rows and "Modulate with".
- I 04.12.2026: Zodiacal's settings, all six phases of PLAN_ZODIACAL_SETTINGS.md (its Status); 74 new
  parameters, 316 in all. Its level re-measure waits for Rene's word (he: "Vermessen wird erst ganz am Ende nach Abstimmung").
