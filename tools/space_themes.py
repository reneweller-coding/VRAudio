"""The space journeys of the three ambient synths (04.12.2026): themes, and which presets a theme takes.

Rene, 04.12.2026: "Ich dachte, wir wollten viel mehr neue Journeys erzeugen? Koennen wir vielleicht noch ca 128
Weltraum-Journeys pro Synth hinzufuegen?" -- and every synth its own (02.12.2026: "Abwechslung ist Trumpf").

Per synth sixteen places in space -- a pool of its space packs (Noctuary) or groups (Empyrean, Zodiacal) -- each told
in four moods: DAWN (bright, a little moving), DRIFT (the pool's middle), DEEP (dark and still), STORM (moving, rough).
Sixty-four themes, each a "<Theme> - Journey" and a "<Theme> - Night": 128 journeys per synth. A theme's candidates are
the quarter of its pool that suits its mood best (candidates()); each synth's make_journeys.py spreads twelve of them
over their faces and chains them by its own measure of "sounds alike", and the Night takes the stillest twelve.
Every journey made here carries the line "# group: Space", by which the instruments' journey boxes put it under Space.
"""

MOODS = ("dawn", "drift", "deep", "storm")

#: Noctuary: its packs of space (the pack family "space" and the four packs of 02.12.2026)
NOCTUARY = [
    (["Solar Chorus"], ["Solar Dawn", "Photosphere Drift", "Corona at Midnight", "Solar Flare"]),
    (["Lunar Ringing"], ["Earthrise over the Mare", "Sea of Tranquillity", "Far Side", "Moonquake Season"]),
    (["Schumann Field"], ["Ionosphere Morning", "Earth's Cavity", "Quiet Ionosphere", "Lightning Belt"]),
    (["Comet Song"], ["Perihelion", "Coma and Tail", "Aphelion Cold", "Outburst"]),
    (["Cosmic Procession"], ["Galactic Morning", "Procession of Stars", "Dark Lanes", "Starburst"]),
    (["Far Relay"], ["First Contact", "Relay Station", "Silent Network", "Signal Storm"]),
    (["Fog City"], ["Orbital City Dawn", "Fog over the Habitat", "Night Shift in Orbit", "Station Alarm"]),
    (["Long Transit"], ["Departure Burn", "Cruise Phase", "Hibernation", "Micrometeoroid Rain"]),
    (["Modular Nocturne"], ["Nocturne in Orbit", "Modular Drift", "Machine Sleep", "Circuit Storm"]),
    (["Planetary"], ["Rings in Sunlight", "Planetary Drift", "Under Titan's Haze", "Jovian Storm"]),
    (["Signal Algorithm"], ["Pulsar Morning", "Algorithmic Sky", "Cold Signals", "Data Burst"]),
    (["Void Station"], ["Station Wake", "Dark Station Hours", "Between the Stars", "Hull Stress"]),
    (["Solar Chorus", "Comet Song"], ["Sungrazer", "Kreutz Family", "Into the Glare", "Disintegration"]),
    (["Lunar Ringing", "Planetary"], ["Galilean Moons", "Moons of Saturn", "Shadow of a Gas Giant", "Tidal Heating"]),
    (["Far Relay", "Signal Algorithm", "Void Station"],
     ["Deep Space Network", "Voyager's Last Call", "Beyond the Heliopause", "Fast Radio Burst"]),
    (["Long Transit", "Cosmic Procession", "Planetary", "Schumann Field"],
     ["Grand Tour", "Gravity Assist", "Outer Dark", "Asteroid Belt"]),
]

#: Empyrean: its groups of space (Phase 38 and the older stars and gravity)
EMPYREAN = [
    (["Sun Songs", "Coronal Rain", "Solar Sails"], ["Daystar", "Coronal Drift", "Solar Minimum", "Coronal Mass Ejection"]),
    (["Venus Clouds", "Earthrise", "Lunar Seas"], ["Morning Star", "Inner Planets", "Lunar Night", "Sulphur Storms"]),
    (["Martian Winds", "Dust Devils", "Asteroid Belts"], ["Martian Sunrise", "Red Plains", "Phobos Rising",
                                                          "Global Dust Storm"]),
    (["Jovian Storms", "Io Torus", "Ice Moons"], ["Jupiter Dawn", "Galilean Drift", "Europa Under Ice",
                                                  "Great Red Spot"]),
    (["Ring Systems", "Ice Geysers", "Methane Rain"], ["Ring Plane Crossing", "Enceladus Plumes", "Titan Lakes",
                                                      "Shepherd Moons"]),
    (["Ice Giant Winds", "Kuiper Drift", "Oort Cloud"], ["Uranus Equinox", "Neptune Drift", "Kuiper Night",
                                                         "Supersonic Winds"]),
    (["Station Nights", "Orbital Dawns", "Spacewalks", "Singing Tethers"],
     ["Sixteen Sunrises", "Station Rounds", "Lights Out on Station", "Debris Alert"]),
    (["Generation Ships", "Cryosleep", "Ark Gardens", "Starship Wakes"],
     ["Ship's Morning", "Ark Corridors", "The Long Sleep", "Engine Flare"]),
    (["Long Probes", "Heliopause", "Radio Dishes", "Lost Signals"],
     ["Launch Window", "Interplanetary Cruise", "Last Telemetry", "Termination Shock"]),
    (["First Light", "Star Nurseries", "Dust Disks"], ["Stellar Birth", "Protoplanetary Drift", "Dark Nursery",
                                                      "Infant Star Flares"]),
    (["Red Giants", "White Dwarfs", "Ageing Stars", "Last Stars"],
     ["Helium Flash", "Stellar Old Age", "Cooling Embers", "Thermal Pulses"]),
    (["Pulsar Beacons", "Magnetars", "Starquakes", "Spinning Stars"],
     ["Lighthouse Stars", "Neutron Drift", "Dead Star Silence", "Magnetar Flare"]),
    (["Supernova Remnants", "Planetary Nebulae", "Nebula Glow", "Hydrogen Choirs"],
     ["Crab Nebula", "Ring Nebula", "Veil Nebula Night", "Shock Front"]),
    (["Accretion Disks", "Event Horizons", "Gravity Lenses", "Einstein Rings"],
     ["Photon Sphere", "Lensed Light", "Beyond the Horizon", "Tidal Disruption"]),
    (["Galactic Core", "Quasar Jets", "Cosmic Web", "Dark Matter"],
     ["Galactic Bulge", "Filaments", "Cosmic Voids", "Relativistic Jets"]),
    (["Comet Tails", "Meteor Showers", "Lagrange Points", "Binary Suns"],
     ["Perseid Night Watch", "Halley's Return", "Trojan Points", "Double Sunset"]),
]

#: Zodiacal: its groups of space (02.12.2026 and the older ones with space in their name)
ZODIACAL = [
    (["Saturn Radio"], ["Kilometric Dawn", "Saturn's Voice", "Ring Shadow", "Radio Storm"]),
    (["Perseus Deep"], ["Perseus Morning", "Cluster Hum", "Deep Note", "Cluster Collision"]),
    (["Starlight"], ["First Starlight", "Starlight Drift", "Faint Starlight", "Scintillation"]),
    (["Interstellar Plasma"], ["Plasma Dawn", "Interstellar Medium", "Plasma Silence", "Plasma Waves"]),
    (["Ice Moons"], ["Ice Moon Morning", "Frozen Oceans", "Under the Ice Shell", "Cryovolcano"]),
    (["Solar Wind"], ["Sunward", "Solar Breeze", "Heliotail", "Geomagnetic Storm"]),
    (["Starships"], ["Bridge at Dawn", "Starship Hum", "Dark Cargo Bay", "Warp Wake"]),
    (["Cosmic Dawn"], ["Reionisation", "Cosmic Dawn Drift", "Dark Ages", "First Galaxies"]),
    (["Deep Space"], ["Deep Space Morning", "Deep Field", "Deep Space Silence", "Cosmic Rays"]),
    (["Space & Ritual", "Organs & Space"], ["Star Temple", "Celestial Organ", "Cathedral of Night", "Ritual Eclipse"]),
    (["Pure & Space", "Glass & Space"], ["Crystal Orbit", "Glass Planets", "Clear Night Sky", "Shattered Comet"]),
    (["Saturn Radio", "Ice Moons"], ["Cassini's Morning", "Ring Moons", "Enceladus Night", "Moon Storms"]),
    (["Solar Wind", "Interstellar Plasma"], ["Bow Shock", "Heliosphere", "Heliopause Night", "Coronal Gust"]),
    (["Starships", "Deep Space"], ["Departure", "Interstellar Cruise", "Ship Night", "Asteroid Field"]),
    (["Perseus Deep", "Cosmic Dawn", "Starlight"], ["Ancient Light", "Galaxy Clusters", "Edge of the Universe",
                                                    "Quasar Bloom"]),
    (["Space & Ritual", "Pure & Space", "Deep Space", "Starlight"],
     ["Night Sky Ritual", "Celestial Sphere", "Astronomer's Night", "Meteor Rite"]),
]

THEMES = {"noct": NOCTUARY, "empy": EMPYREAN, "zodi": ZODIACAL}
GROUP_LINE = "# group: Space"

#: The regions the journey box shows the places under (04.12.2026, Rene: "die vielen Space-Journeys gerne noch weiter
#: unterteilen"): per synth, a region for each of its sixteen places, in their order.
REGIONS = {
    "noct": ["Sun & Comets", "Moons & Planets", "Earth's Sky", "Sun & Comets", "Star Streams", "Signals from the Deep",
             "Stations & Ships", "Stations & Ships", "Stations & Ships", "Moons & Planets", "Signals from the Deep",
             "Stations & Ships", "Sun & Comets", "Moons & Planets", "Signals from the Deep", "Moons & Planets"],
    "empy": ["Sun & Inner Planets", "Sun & Inner Planets", "Sun & Inner Planets", "Giants & Moons", "Giants & Moons",
             "Giants & Moons", "Ships & Stations", "Ships & Stations", "Ships & Stations", "Lives of Stars",
             "Lives of Stars", "Lives of Stars", "Lives of Stars", "Gravity & Galaxies", "Gravity & Galaxies",
             "Comets & Wanderers"],
    "zodi": ["Radio Planets", "Ancient Light", "Ancient Light", "Solar Winds", "Radio Planets", "Solar Winds",
             "Ships & Voids", "Ancient Light", "Ships & Voids", "Temples of the Sky", "Temples of the Sky",
             "Radio Planets", "Solar Winds", "Ships & Voids", "Ancient Light", "Temples of the Sky"],
}


def group_line(category):
    """The line that puts a journey under a heading of the journey box."""
    return "# group: " + category


def tag(text, category):
    """A journey's text with its group line before its "journey" line."""
    return text.replace("\njourney ", "\n" + group_line(category) + "\njourney ", 1)


def themes(synth):
    """[(theme name, mood, pool names)] for a synth: 64 of them."""
    out = []
    for pool, names in THEMES[synth]:
        for mood, name in zip(MOODS, names):
            out.append((name, mood, pool))
    return out


def region_of(synth, name):
    """The heading a theme of `synth` goes under: "Space: <region>"."""
    for k, (pool, names) in enumerate(THEMES[synth]):
        if name in names:
            return "Space: " + REGIONS[synth][k]
    return "Space"


#: Keywords that put a group's journeys under a family where no whole night names it (Empyrean, Zodiacal); the first
#: that matches wins. Families named as the whole nights name theirs.
KEYWORDS = [
    (r"Sleep|Lullab|Cradle|Slumber|Breath", "Deep Sleep"),
    (r"Dream|Hypnag|Lucid|Phantom|Ghost|Memor|Premonition|Elsewhere", "Dreams & Phantoms"),
    (r"Choir|Choru|Voice|Chant|Throat|Kargyraa|Vowel|Monk", "Chorus & Mirrors"),
    (r"Rain|Storm|Thunder|Weather|Snow|Wind|Cloud|Ice|Frozen|Glacier|Avalanche|Season|Year", "Weather & Growth"),
    (r"Sea|Ocean|Shore|Beach|Lake|Water|Tide|Wave|Stream|Current|River", "Tides"),
    (r"Hall|Room|Chapel|Cathedral|Temple|Stone|Cavern|Cave|Labyrinth|Tunnel", "Rooms & Topology"),
    (r"Swarm|Flock|Firefly|Cricket|Katydid|Frog|Forest|Grove|Garden|Meadow|Woods|Pine|Bamboo|Mycel|Slime|Ecolog",
     "Living Systems"),
    (r"Drone|Floor|Pedal|Abyss|Monolith|Pressure|Undertow|Sub |Tectonic|Pillar|Organ|Depth", "Deep Floors"),
    (r"Light|Prism|Kaleido|Painted|Glass|Shimmer|Halo|Aurora|Glow|Moire", "Light & Depth"),
    (r"Night|Nocturne|Evening|Twilight|Moon", "Night & Illusions"),
    (r"Star|Sun|Planet|Orbit|Comet|Galac|Cosmic|Nebula|Pulsar|Quasar|Gravity|Space|Void|Solar|Lunar|Mars|Jovian|"
     r"Saturn|Ring|Kuiper|Oort|Helio|Station|Ship|Probe|Radio|Plasma|Ion|Magnet|Dark", "Stars & Gravity"),
    (r"Gong|Bronze|Bell|Metal|Keys|Flute|Register|Harp|Tam-Tam|Overblown|Pluck|String", "Instruments"),
    (r"Island|Archipelago", "Tides"),
    (r"Glissand|Pendulum|Microtonal|Synchron|Ripple|Spectr|Attractor|Reservoir|Self-|Smear|Lattice|Spiral|Ink|"
     r"Feedback|Stretch|Shift|Comb|Barber|Alien|Splinter|Chimera|Period|Talbot|Edge|Quantum|Tonnetz|Endless|Clock|"
     r"Mirror|Turing|Harmon|Beat|Pad|Air|Machine|Mosaic|Archive|Industr|Tape|Grain|Topolog|Pure", "Patterns & Machines"),
]

#: The families of space the whole nights name (Empyrean, Zodiacal): their journeys stand under Space as well.
SPACE_FAMILIES = {"Deep Space", "Stars & Gravity", "Worlds & Moons", "Ships & Voyages", "Deep Time", "Plasma & Voice",
                  "Far Worlds", "Radio Sky"}


def family_of(group, families):
    """A group's family: the whole night that names it (families: group -> family), else the first keyword's, else
    "More"."""
    import re
    fam = families.get(group)
    if fam is None:
        fam = next((f for pattern, f in KEYWORDS if re.search(pattern, group)), "More")
    return "Space: " + fam if fam in SPACE_FAMILIES else fam


def _z(values):
    n = len(values)
    m = sum(values) / n
    sd = (sum((v - m) ** 2 for v in values) / n) ** 0.5 or 1.0
    return [(v - m) / sd for v in values]


def candidates(names, bright, motion, rough, mood, least=24):
    """The quarter of `names` (at least `least`) that suits the mood best. bright, motion, rough: name -> value, any
    scale (z-scored here, over the pool)."""
    zb, zm, zr = _z([bright[n] for n in names]), _z([motion[n] for n in names]), _z([rough[n] for n in names])
    score = {}
    for n, b, m, r in zip(names, zb, zm, zr):
        if mood == "dawn":
            score[n] = b + 0.5 * m
        elif mood == "deep":
            score[n] = -b - m
        elif mood == "storm":
            score[n] = m + 0.7 * r
        else:   # drift: the middle of the pool
            score[n] = -(abs(b) + abs(m) + 0.5 * abs(r))
    keep = max(least, len(names) // 4)
    return sorted(names, key=lambda n: -score[n])[:keep]


def check_names(synth, existing):
    """The theme names that would collide with a journey there is (its title), to be renamed in the table."""
    clash = []
    for name, _, _ in themes(synth):
        for t in (f"{name} - Journey", f"{name} - Night"):
            if t in existing:
                clash.append(t)
    return clash
