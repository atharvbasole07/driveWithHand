"""Main application loop and CLI."""
from __future__ import annotations

import argparse
import logging
import sys
import threading
import time
from collections.abc import Callable
from pathlib import Path
from typing import Any

import cv2
from cvzone.HandTrackingModule import HandDetector

from . import __version__
from .calibration import CalibratedClassifier, CalibrationProfile, default_calibration_path
from .camera import ThreadedCamera
from .config import ConfigError, Profile, Settings, list_profiles, resolve_profile_path
from .controller import DryRunBackend, KeyBackend, KeyController, PyAutoGUIBackend
from .gestures import (
    Gesture,
    HandRole,
    MultiHandStabilizer,
    Stabilizer,
    classify_hands,
    resolve_hand_role,
)
from .mouse import DryRunMouseBackend, MouseBackend, MouseController, PyAutoGUIMouseBackend
from .recorder import CustomGestureMatcher

log = logging.getLogger("gesturedrive")


def parse_args(argv=None) -> argparse.Namespace:
    p = argparse.ArgumentParser(prog="gesturedrive", description=__doc__)
    p.add_argument("-p", "--profile", default="hill_climb_racing", help="profile name or .json path")
    p.add_argument("-c", "--config", type=Path, help="settings JSON (default: config/default.json)")
    p.add_argument("--camera", type=int, help="override camera index")
    p.add_argument("--dry-run", action="store_true", help="log keys instead of sending them")
    p.add_argument("--no-preview", action="store_true", help="hide the camera window")
    p.add_argument("--calibration", type=Path, help="path to calibration JSON file")
    p.add_argument("--list-profiles", action="store_true")
    p.add_argument("--gui", action="store_true", help="launch the desktop settings GUI")
    p.add_argument("--tray", action="store_true", help="run minimized in the system tray")
    p.add_argument("-v", "--verbose", action="store_true")
    p.add_argument("--version", action="version", version=f"%(prog)s {__version__}")
    return p.parse_args(argv)


def _gesture_label(gesture: Gesture | str) -> str:
    return gesture.name if isinstance(gesture, Gesture) else str(gesture)


def draw_hud(
    frame,
    profile,
    gesture,
    fps,
    latency_ms,
    paused,
    dry_run,
    status_text: str | None = None,
) -> None:
    color = (0, 165, 255) if paused else (0, 255, 0)
    status = "PAUSED" if paused else (status_text or _gesture_label(gesture))
    cv2.putText(frame, f"{profile.name}: {status}", (10, 30), cv2.FONT_HERSHEY_SIMPLEX, 0.8, color, 2)
    cv2.putText(
        frame,
        f"FPS {fps:4.1f} | {latency_ms:4.1f} ms",
        (10, 58),
        cv2.FONT_HERSHEY_SIMPLEX,
        0.6,
        (255, 200, 0),
        2,
    )
    if dry_run:
        cv2.putText(frame, "DRY RUN", (10, 84), cv2.FONT_HERSHEY_SIMPLEX, 0.6, (0, 0, 255), 2)
    cv2.putText(
        frame,
        "q quit | p pause",
        (10, frame.shape[0] - 12),
        cv2.FONT_HERSHEY_SIMPLEX,
        0.5,
        (200, 200, 200),
        1,
    )


def _emit_status(on_status: Callable[[dict[str, Any]], None] | None, payload: dict[str, Any]) -> None:
    if on_status is None:
        return
    try:
        on_status(payload)
    except Exception:
        log.exception("Status callback failed")


def run_session(
    settings: Settings,
    profile: Profile,
    backend: KeyBackend,
    *,
    stop_event: threading.Event | None = None,
    pause_event: threading.Event | None = None,
    on_status: Callable[[dict[str, Any]], None] | None = None,
    dry_run: bool = False,
    calibration_profile: CalibrationProfile | None = None,
    custom_matcher: CustomGestureMatcher | None = None,
    mouse_backend: MouseBackend | None = None,
    camera_factory: Callable[..., Any] | None = None,
    detector_factory: Callable[..., Any] | None = None,
) -> int:
    """Run the real-time gesture recognition session until stopped or camera failure."""
    cam_cls = camera_factory or ThreadedCamera
    det_cls = detector_factory or HandDetector

    mouse_mode = profile.mode == "mouse"
    two_hand = (not mouse_mode) and (profile.is_two_hand or settings.max_hands >= 2)
    max_hands = 2 if two_hand else settings.max_hands
    controller = KeyController(profile, backend, settings.tap_cooldown_ms)
    mouse_ctrl: MouseController | None = None
    if mouse_mode:
        m_backend: MouseBackend = (
            mouse_backend
            if mouse_backend is not None
            else (DryRunMouseBackend() if dry_run else PyAutoGUIMouseBackend())
        )
        mouse_ctrl = MouseController(
            m_backend,
            smoothing=settings.mouse_smoothing,
            sensitivity=settings.mouse_sensitivity,
            pinch_threshold=settings.pinch_threshold,
            drag_threshold_ms=settings.drag_threshold_ms,
        )
    stabilizer = Stabilizer(settings.stable_frames, settings.no_hand_release_frames)
    multi_stabilizer = MultiHandStabilizer(settings.stable_frames, settings.no_hand_release_frames)
    calibrated = CalibratedClassifier(calibration_profile)
    matcher = custom_matcher if custom_matcher is not None else CustomGestureMatcher.from_directory()
    detector = det_cls(maxHands=max_hands, detectionCon=settings.detection_confidence)

    cam = cam_cls(settings.camera_index, settings.frame_width, settings.frame_height)
    if not cam.opened:
        log.error("Cannot open camera %d. Try --camera 1 or close other apps using it.", settings.camera_index)
        return 1
    cam.start()
    log.info("Profile '%s' loaded. Click your game window to focus it.", profile.name)

    local_paused = False
    frame_i = 0
    fps = 0.0
    last_hands: list[Any] = []
    stable: Gesture | str = Gesture.NONE
    hud_status = Gesture.NONE.name
    prev = time.perf_counter()
    last_logged: Gesture | str = Gesture.NONE
    last_logged_two = ""

    try:
        while stop_event is None or not stop_event.is_set():
            frame = cam.read(timeout=1.0)
            if frame is None:
                if not cam.alive:
                    log.error("Camera stopped delivering frames.")
                    return 1
                continue
            t0 = time.perf_counter()
            if settings.mirror:
                frame = cv2.flip(frame, 1)

            paused = local_paused or (pause_event is not None and pause_event.is_set())
            frame_i += 1
            processed = frame_i % settings.process_every == 0

            if paused:
                controller.release_all()
                if mouse_ctrl is not None:
                    mouse_ctrl.release_all()
                stabilizer.reset()
                multi_stabilizer.reset()
                matcher.reset()
                stable = Gesture.NONE
                hud_status = "PAUSED"
            elif processed:
                last_hands, frame = detector.findHands(
                    frame, draw=settings.show_preview, flipType=settings.flip_handedness
                )
                if mouse_ctrl is not None:
                    lm0 = (
                        last_hands[0].get("lmList")
                        if last_hands and isinstance(last_hands[0], dict)
                        else None
                    )
                    m_state = mouse_ctrl.update(lm0, (frame.shape[1], frame.shape[0]))
                    hud_status = f"MOUSE:{m_state}"
                elif two_hand:
                    detected_pairs: list[tuple[HandRole | None, list[int]]] = []
                    for idx, hand in enumerate(last_hands[:2]):
                        label = hand.get("type") if isinstance(hand, dict) else None
                        role = (
                            resolve_hand_role(str(label))
                            if label
                            else (HandRole.LEFT if idx == 0 else HandRole.RIGHT)
                        )
                        detected_pairs.append((role, detector.fingersUp(hand)))
                    raw_map = classify_hands(detected_pairs)
                    stable_map = multi_stabilizer.update(raw_map)
                    controller.apply(stable_map[HandRole.LEFT], hand_role=HandRole.LEFT)
                    controller.apply(stable_map[HandRole.RIGHT], hand_role=HandRole.RIGHT)
                    hud_status = (
                        f"L:{_gesture_label(stable_map[HandRole.LEFT])} "
                        f"R:{_gesture_label(stable_map[HandRole.RIGHT])}"
                    )
                    if hud_status != last_logged_two:
                        log.info("gestures -> %s", hud_status)
                        last_logged_two = hud_status
                else:
                    if last_hands:
                        hand0 = last_hands[0]
                        lm0 = hand0.get("lmList") if isinstance(hand0, dict) else None
                        raw: Gesture | str = calibrated.classify_hand(detector.fingersUp(hand0), lm0)
                        if raw == Gesture.NONE and lm0 is not None:
                            custom_name, _ = matcher.match(lm0)
                            if custom_name is not None:
                                raw = custom_name
                    else:
                        raw = Gesture.NONE
                        matcher.reset()
                    stable = stabilizer.update(raw)
                    controller.apply(stable)
                    hud_status = _gesture_label(stable)
                    if stable != last_logged:
                        log.info("gesture -> %s", hud_status)
                        last_logged = stable

            now = time.perf_counter()
            fps = 0.9 * fps + 0.1 * (1.0 / max(now - prev, 1e-6))
            latency_ms = (now - t0) * 1000
            prev = now

            _emit_status(
                on_status,
                {
                    "paused": paused,
                    "gesture": hud_status if (two_hand or mouse_mode) else _gesture_label(stable),
                    "fps": fps,
                    "latency_ms": latency_ms,
                },
            )

            if settings.show_preview:
                draw_hud(
                    frame,
                    profile,
                    stable,
                    fps,
                    latency_ms,
                    paused,
                    dry_run,
                    status_text=hud_status if (two_hand or mouse_mode) else None,
                )
                cv2.imshow("GestureDrive", frame)
                key = cv2.waitKey(1) & 0xFF
                if key == ord("q"):
                    break
                if key == ord("p"):
                    if pause_event is not None:
                        if pause_event.is_set():
                            pause_event.clear()
                        else:
                            pause_event.set()
                        local_paused = False
                    else:
                        local_paused = not local_paused
                    stabilizer.reset()
                    multi_stabilizer.reset()
                    log.info(
                        "paused"
                        if (local_paused or (pause_event is not None and pause_event.is_set()))
                        else "resumed"
                    )
    except KeyboardInterrupt:
        pass
    finally:
        controller.release_all()  # never leave a key stuck down
        if mouse_ctrl is not None:
            mouse_ctrl.release_all()
        cam.stop()
        cv2.destroyAllWindows()
    return 0


def run(args: argparse.Namespace) -> int:
    settings = Settings.load(args.config)
    if args.camera is not None:
        settings.camera_index = args.camera
    if args.no_preview:
        settings.show_preview = False
    profile = Profile.load(resolve_profile_path(args.profile))
    calibration_profile: CalibrationProfile | None = None
    if args.calibration is not None:
        calibration_profile = CalibrationProfile.load(args.calibration)
    elif default_calibration_path().exists():
        calibration_profile = CalibrationProfile.load()
    backend: KeyBackend = DryRunBackend() if args.dry_run else PyAutoGUIBackend()
    return run_session(
        settings,
        profile,
        backend,
        dry_run=args.dry_run,
        calibration_profile=calibration_profile,
    )


def main(argv=None) -> int:
    args = parse_args(argv)
    logging.basicConfig(
        level=logging.DEBUG if args.verbose else logging.INFO,
        format="%(asctime)s %(levelname)s %(message)s",
        datefmt="%H:%M:%S",
    )
    if args.list_profiles:
        print("\n".join(list_profiles()))
        return 0
    if args.gui:
        from .gui import launch_gui

        return launch_gui()
    if args.tray:
        try:
            settings = Settings.load(args.config)
        except ConfigError as exc:
            log.error("Config error: %s", exc)
            return 2
        if args.camera is not None:
            settings.camera_index = args.camera
        from .tray import launch_tray

        return launch_tray(settings=settings, profile_name=args.profile, dry_run=args.dry_run)
    try:
        return run(args)
    except ConfigError as exc:
        log.error("Config error: %s", exc)
        return 2


if __name__ == "__main__":
    sys.exit(main())
