"""Automated PyInstaller build and smoke-test verification script for GestureDrive."""
from __future__ import annotations

import importlib.util
import shutil
import subprocess
import sys
import time
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
SPEC_FILE = ROOT / "GestureDrive.spec"
DIST_DIR = ROOT / "dist"
BUILD_DIR = ROOT / "build"


def _exe_path() -> Path:
    suffix = ".exe" if sys.platform.startswith("win") else ""
    return DIST_DIR / f"GestureDrive{suffix}"


def _clean_dirs() -> None:
    for directory in (BUILD_DIR, DIST_DIR):
        if directory.exists():
            try:
                shutil.rmtree(directory)
            except OSError as exc:
                raise RuntimeError(
                    f"Cannot clean {directory} (is GestureDrive.exe running?): {exc}"
                ) from exc


def _run_smoke_test(exe: Path, args: list[str], expected_rc: int, expected_substr: str = "") -> None:
    proc = subprocess.run(
        [str(exe), *args],
        check=False,
        capture_output=True,
        text=True,
        timeout=60,
        cwd=str(ROOT),
    )
    combined = f"{proc.stdout}\n{proc.stderr}".strip()
    if proc.returncode != expected_rc:
        raise RuntimeError(
            f"Smoke test {args} exited {proc.returncode} (expected {expected_rc}):\n{combined}"
        )
    if expected_substr and expected_substr not in combined:
        raise RuntimeError(
            f"Smoke test {args} missing expected output {expected_substr!r}:\n{combined}"
        )
    print(f"[PASS] {' '.join(args)} (rc={proc.returncode})")


def main() -> int:
    if importlib.util.find_spec("PyInstaller") is None:
        print("Error: PyInstaller is not installed. Run: pip install -r requirements-dev.txt", file=sys.stderr)
        return 1
    if not SPEC_FILE.exists():
        print(f"Error: Missing spec file: {SPEC_FILE}", file=sys.stderr)
        return 1

    t0 = time.perf_counter()
    try:
        _clean_dirs()
        print(f"Building {SPEC_FILE.name} with {sys.executable}...")
        build_proc = subprocess.run(
            [sys.executable, "-m", "PyInstaller", str(SPEC_FILE), "--noconfirm"],
            check=False,
            cwd=str(ROOT),
        )
        if build_proc.returncode != 0:
            print(f"Error: PyInstaller failed with exit code {build_proc.returncode}", file=sys.stderr)
            return build_proc.returncode

        exe = _exe_path()
        if not exe.exists():
            print(f"Error: Expected executable not found at {exe}", file=sys.stderr)
            return 1

        sys.path.insert(0, str(ROOT))
        from gesturedrive import __version__

        _run_smoke_test(exe, ["--version"], 0, __version__)
        _run_smoke_test(exe, ["--list-profiles"], 0, "hill_climb_racing")
        _run_smoke_test(exe, ["-p", "does_not_exist"], 2, "Profile not found")

        size_mb = exe.stat().st_size / (1024 * 1024)
        elapsed = time.perf_counter() - t0
        print(f"Build & smoke tests succeeded: {exe} ({size_mb:.1f} MB) in {elapsed:.1f}s")
        return 0
    except (RuntimeError, subprocess.TimeoutExpired) as exc:
        print(f"Build verification failed: {exc}", file=sys.stderr)
        return 1


if __name__ == "__main__":
    sys.exit(main())
