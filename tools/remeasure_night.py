"""The banks of the three ambient synths measured again, one after the other, pausable (04.12.2026).

The user: "danach kannst du das Neuvermessen starten, wenn du dich mit dem Kaleidoscope absprichst ... Bitte die
Neuvermessung so, dass man sie auf Wunsch pausieren kann."

    python remeasure_night.py            runs (or continues) the phases below, in order
    python remeasure_night.py status     what is done, what runs

PAUSE: create G:/Tools/VRAudio/REMEASURE_PAUSE.txt (any content). Within a few seconds the running phase is stopped (its
process tree ended, the GPU flag it held given back) and nothing starts until the file is deleted; then the phase starts
again and continues where it stopped -- every phase driver is resumable (markers, caches that keep what they hold), so
a pause costs at most the presets that were being rendered.

Phases (each through Kaleidoscope's heavy.py queue, as agreed with that session on 04.12.2026; the GPU phases carry
"exclusive" so nothing else runs beside them on the card):
  noct  Noctuary: AmbientSynth/work/library/remeasure_space0412.py (CPU, 8 renderers, some 4-5 h)
  empy  Empyrean: AdditivAmbientSynth/work/presets/remeasure_0412.py all (CUDA, some 13 h)
  zodi  Zodiacal: build, then GranularSynth/work/bank10k/run0412.py (CUDA, some 9 h; measures into bank0412.json --
        applying the levels, map and journeys is done by hand afterwards)
Status and log: G:/Tools/VRAudio/Family/work/remeasure0412/ (status.txt, run.log, <phase>.done).
"""
import os
import subprocess
import sys
import time

PY = sys.executable
HEAVY = r"C:\Users\Rene\Desktop\kaleido-wt\heavy.py"
PAUSE = r"G:\Tools\VRAudio\REMEASURE_PAUSE.txt"
GPU_FLAG = r"G:\Tools\Games\GPU_BELEGT.txt"
W = r"G:\Tools\VRAudio\Family\work\remeasure0412"
V = r"G:\Tools\VRAudio"
PHASES = [
    dict(name="noct", gpu=False, cwd=V + r"\AmbientSynth", label="Noctuary Bank-Neuvermessung (CPU, 8 Renderer)",
         cmd=[PY, V + r"\AmbientSynth\work\library\remeasure_space0412.py"],
         log=V + r"\AmbientSynth\work\library\run-space0412.log"),
    dict(name="empy", gpu=True, cwd=V + r"\AdditivAmbientSynth",
         label="Empyrean Bank-Neuvermessung (GPU, exclusive)",
         cmd=[PY, V + r"\AdditivAmbientSynth\work\presets\remeasure_0412.py", "all"],
         log=V + r"\AdditivAmbientSynth\work\presets\run-0412.log", flag_mine="Empyrean-Bank-Neumessung"),
    dict(name="zodi_build", gpu=False, cwd=V + r"\GranularSynth", label="Zodiacal Build vor der Neuvermessung",
         cmd=["powershell", "-NoProfile", "-ExecutionPolicy", "Bypass", "-File", V + r"\GranularSynth\build.ps1",
              "msvc"], log=W + r"\zodi_build.log"),
    dict(name="zodi", gpu=True, cwd=V + r"\GranularSynth", label="Zodiacal Bank-Neuvermessung (GPU, exclusive)",
         cmd=[PY, V + r"\GranularSynth\work\bank10k\run0412.py"], log=W + r"\zodi_driver.log"),
]
RETRY_CODES = (3, 4)   # the card taken by someone else / stopped by GPU_PAUSE.txt: wait and try again


def log(msg):
    line = time.strftime("[%d.%m. %H:%M:%S] ") + msg
    print(line, flush=True)
    with open(os.path.join(W, "run.log"), "a", encoding="utf-8") as f:
        f.write(line + "\n")


def status(text):
    with open(os.path.join(W, "status.txt"), "w", encoding="utf-8") as f:
        f.write(time.strftime("%d.%m. %H:%M:%S ") + text + "\n")


def kill_tree(pid):
    subprocess.run(["taskkill", "/PID", str(pid), "/T", "/F"], capture_output=True)


def give_back_flag(ph):
    """An Empyrean run stopped from outside leaves its GPU_BELEGT.txt; it is ours, so it goes."""
    mine = ph.get("flag_mine")
    try:
        if mine and mine in open(GPU_FLAG, encoding="utf-8", errors="replace").read():
            os.remove(GPU_FLAG)
            log("GPU flag given back")
    except OSError:
        pass


def run_phase(ph):
    failures = 0
    while True:
        if os.path.exists(PAUSE):
            status("pausiert vor %s (REMEASURE_PAUSE.txt)" % ph["name"])
            log("paused before %s" % ph["name"])
            while os.path.exists(PAUSE):
                time.sleep(5)
            log("pause over")
        status("laeuft: %s" % ph["name"])
        log("start %s: %s" % (ph["name"], " ".join(ph["cmd"])))
        out = open(ph["log"], "a", encoding="utf-8")
        env = dict(os.environ, AMBIENT_MUTE="1", MSBUILDDISABLENODEREUSE="1")
        p = subprocess.Popen([PY, HEAVY, ph["label"], "--"] + ph["cmd"], cwd=ph["cwd"], stdout=out,
                             stderr=subprocess.STDOUT, env=env, creationflags=0x00004000 | 0x08000000)
        paused = False
        while p.poll() is None:
            if os.path.exists(PAUSE):
                kill_tree(p.pid)
                p.wait()
                give_back_flag(ph)
                paused = True
                log("%s stopped for the pause" % ph["name"])
                break
            time.sleep(3)
        out.close()
        if paused:
            continue
        rc = p.returncode
        log("%s ended with %d" % (ph["name"], rc))
        if rc == 0:
            open(os.path.join(W, ph["name"] + ".done"), "w").close()
            return True
        give_back_flag(ph)
        if rc in RETRY_CODES:
            status("%s wartet auf die Karte (exit %d)" % (ph["name"], rc))
            time.sleep(120)
            continue
        failures += 1
        if failures >= 3:
            status("FEHLER: %s endete dreimal mit Fehler (zuletzt %d), siehe %s" % (ph["name"], rc, ph["log"]))
            return False
        time.sleep(60)


def main():
    os.makedirs(W, exist_ok=True)
    if len(sys.argv) > 1 and sys.argv[1] == "status":
        print(open(os.path.join(W, "status.txt"), encoding="utf-8").read() if os.path.exists(
            os.path.join(W, "status.txt")) else "noch nicht gestartet")
        print("fertig:", ", ".join(p["name"] for p in PHASES if os.path.exists(os.path.join(W, p["name"] + ".done"))))
        return 0
    for ph in PHASES:
        if os.path.exists(os.path.join(W, ph["name"] + ".done")):
            continue
        if not run_phase(ph):
            log("stopped: %s failed" % ph["name"])
            return 1
    status("alles fertig")
    log("all phases done")
    return 0


if __name__ == "__main__":
    sys.exit(main())
