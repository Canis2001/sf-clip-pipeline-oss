"""
Windowless sequential runner for Yellow-B & Blue-C v3 build -> turnaround renders -> metrics & sheets.
Strictly 1 Blender process at a time, CREATE_NO_WINDOW on Windows.
"""
import os
import sys
import time
import shutil
import subprocess

BASE = os.path.dirname(os.path.abspath(__file__))
ASSET_DIR = os.path.join(BASE, "asset")
BAK_DIR = os.path.join(ASSET_DIR, "bak_v2")
OUT_DIR = os.path.join(BASE, "out_v3")
BLENDER = r"C:\Program Files\Blender Foundation\Blender 5.3\blender.exe"
BRAIN_DIR = os.environ.get("SFCP_SCREENSHOT_DIR", "")
FLAGS = getattr(subprocess, "CREATE_NO_WINDOW", 0)


def run_step(label, cmd, log_path):
    t0 = time.time()
    print(f"[START] {label}")
    with open(log_path, "w", encoding="utf-8", errors="replace") as lf:
        proc = subprocess.run(
            cmd,
            stdout=lf,
            stderr=subprocess.STDOUT,
            creationflags=FLAGS,
            cwd=BASE,
        )
    dt = time.time() - t0
    print(f"[END] {label} rc={proc.returncode} elapsed={dt:.1f}s log={log_path}")
    if proc.returncode != 0:
        with open(log_path, "r", encoding="utf-8", errors="replace") as lf:
            tail = lf.read()[-2500:]
        print(f"--- TAIL {label} ---\n{tail}")
        raise SystemExit(proc.returncode)
    # Show summary marker lines from log
    with open(log_path, "r", encoding="utf-8", errors="replace") as lf:
        for line in lf:
            if any(line.startswith(p) for p in ("SAVED ", "BBOX_", "GN_STATS_", "CYCLES_GPU_READY", "TURNAROUND_DONE", "GN_INPUT_WARN", "Error", "Traceback")):
                print("  " + line.rstrip())


def main():
    os.makedirs(BAK_DIR, exist_ok=True)
    os.makedirs(OUT_DIR, exist_ok=True)
    os.makedirs(BRAIN_DIR, exist_ok=True)

    # Backup v2 .blend files once
    for fname in ("yellow_ship_asset.blend", "yellow_ship_gn.blend", "blue_ship_asset.blend", "blue_ship_gn.blend"):
        src = os.path.join(ASSET_DIR, fname)
        dst = os.path.join(BAK_DIR, fname)
        if os.path.exists(src) and not os.path.exists(dst):
            shutil.copy2(src, dst)
            print(f"BACKUP {dst}")

    for ship in ("yellow", "blue"):
        run_step(
            f"build_{ship}_v3",
            [BLENDER, "-b", "--python-exit-code", "1", "--python", os.path.join(BASE, "build_ships_v3.py"), "--", ship],
            os.path.join(OUT_DIR, f"build_{ship}.log"),
        )

    for ship in ("yellow", "blue"):
        run_step(
            f"render_{ship}_v3",
            [BLENDER, "-b", "--python-exit-code", "1", "--python", os.path.join(BASE, "render_turnarounds_v3.py"), "--", ship],
            os.path.join(OUT_DIR, f"render_{ship}.log"),
        )

    run_step(
        "check_and_sheet_v3",
        [sys.executable, "-X", "utf8", os.path.join(BASE, "check_and_sheet_v3.py")],
        os.path.join(OUT_DIR, "check_and_sheet.log"),
    )

    if BRAIN_DIR:
        for sheet in ("sheet_yellow_variants.jpg", "sheet_blue_variants.jpg", "sheet_pairwise_compare.jpg"):
            src = os.path.join(OUT_DIR, sheet)
            if os.path.exists(src):
                dst = os.path.join(BRAIN_DIR, sheet)
                shutil.copy2(src, dst)
                print(f"COPIED_BRAIN {dst}")

    with open(os.path.join(OUT_DIR, "check_and_sheet.log"), "r", encoding="utf-8", errors="replace") as lf:
        print(lf.read())


if __name__ == "__main__":
    main()
