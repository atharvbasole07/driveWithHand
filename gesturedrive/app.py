"""Main application loop and CLI."""
from __future__ import annotations

import argparse
import logging
import sys
import time
from pathlib import Path

import cv2
from cvzone.HandTrackingModule import HandDetector

from . import __version__
from .camera import ThreadedCamera
from .config import ConfigError, Profile, Settings, list_profiles, resolve_profile_path
from .controller import DryRunBackend, KeyController, PyAutoGUIBackend
from .gestures import Gesture, Stabilizer, classify

log = logging.getLogger("gesturedrive")


def parse_args(argv=None) -> argparse.Namespace:
    p = argparse.ArgumentParser(prog="gesturedrive", description=__doc__)
    p.add_argument("-p", "--profile", default="hill_climb_racing", help="profile name or .json path")
    p.add_argument("-c", "--config", type=Path, help="settings JSON (default: config/default.json)")
    p.add_argument("--camera", type=int, help="override camera index")
    p.add_argument("--dry-run", action="store_true", help="log keys instead of sending them")
    p.add_argument("--no-preview", action="store_true", help="hide the camera window")
    p.add_argument("--list-profiles", action="store_true")
    p.add_argument("-v", "--verbose", action="store_true")
    p.add_argument("--version", action="version", version=f"%(prog)s {__version__}")
    return p.parse_args(argv)


def draw_hud(frame, profile, gesture, fps, latency_ms, paused, dry_run) -> None:
    color = (0, 165, 255) if paused else (0, 255, 0)
    status = "PAUSED" if paused else gesture.name
    cv2.putText(frame, f"{profile.name}: {status}", (10, 30), cv2.FONT_HERSHEY_SIMPLEX, 0.8, color, 2)
    cv2.putText(frame, f"FPS {fps:4.1f} | {latency_ms:4.1f} ms", (10, 58),
                cv2.FONT_HERSHEY_SIMPLEX, 0.6, (255, 200, 0), 2)
    if dry_run:
        cv2.putText(frame, "DRY RUN", (10, 84), cv2.FONT_HERSHEY_SIMPLEX, 0.6, (0, 0, 255), 2)
    cv2.putText(frame, "q quit | p pause", (10, frame.shape[0] - 12),
                cv2.FONT_HERSHEY_SIMPLEX, 0.5, (200, 200, 200), 1)


def run(args: argparse.Namespace) -> int:
    settings = Settings.load(args.config)
    if args.camera is not None:
        settings.camera_index = args.camera
    if args.no_preview:
        settings.show_preview = False
    profile = Profile.load(resolve_profile_path(args.profile))

    backend = DryRunBackend() if args.dry_run else PyAutoGUIBackend()
    controller = KeyController(profile, backend, settings.tap_cooldown_ms)
    stabilizer = Stabilizer(settings.stable_frames, settings.no_hand_release_frames)
    detector = HandDetector(maxHands=settings.max_hands, detectionCon=settings.detection_confidence)

    cam = ThreadedCamera(settings.camera_index, settings.frame_width, settings.frame_height)
    if not cam.opened:
        log.error("Cannot open camera %d. Try --camera 1 or close other apps using it.", settings.camera_index)
        return 1
    cam.start()
    log.info("Profile '%s' loaded. Click your game window to focus it.", profile.name)

    paused, frame_i, fps, last_hands, prev = False, 0, 0.0, [], time.perf_counter()
    last_logged = Gesture.NONE
    try:
        while True:
            frame = cam.read(timeout=1.0)
            if frame is None:
                if not cam.alive:
                    log.error("Camera stopped delivering frames.")
                    return 1
                continue
            t0 = time.perf_counter()
            if settings.mirror:
                frame = cv2.flip(frame, 1)
            frame_i += 1
            if frame_i % settings.process_every == 0:
                last_hands, frame = detector.findHands(
                    frame, draw=settings.show_preview, flipType=settings.flip_handedness)

            raw = Gesture.NONE
            if last_hands and not paused:
                raw = classify(detector.fingersUp(last_hands[0]))
            stable = stabilizer.update(raw)

            if paused:
                controller.release_all()
            else:
                controller.apply(stable)
            if stable != last_logged:
                log.info("gesture -> %s", stable.name)
                last_logged = stable

            now = time.perf_counter()
            fps = 0.9 * fps + 0.1 * (1.0 / max(now - prev, 1e-6))
            prev = now

            if settings.show_preview:
                draw_hud(frame, profile, stable, fps, (now - t0) * 1000, paused, args.dry_run)
                cv2.imshow("GestureDrive", frame)
                key = cv2.waitKey(1) & 0xFF
                if key == ord("q"):
                    break
                if key == ord("p"):
                    paused = not paused
                    stabilizer.reset()
                    log.info("paused" if paused else "resumed")
    except KeyboardInterrupt:
        pass
    finally:
        controller.release_all()  # never leave a key stuck down
        cam.stop()
        cv2.destroyAllWindows()
    return 0


def main(argv=None) -> int:
    args = parse_args(argv)
    logging.basicConfig(level=logging.DEBUG if args.verbose else logging.INFO,
                        format="%(asctime)s %(levelname)s %(message)s", datefmt="%H:%M:%S")
    if args.list_profiles:
        print("\n".join(list_profiles()))
        return 0
    try:
        return run(args)
    except ConfigError as exc:
        log.error("Config error: %s", exc)
        return 2


if __name__ == "__main__":
    sys.exit(main())
