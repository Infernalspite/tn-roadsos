"""Record one run of the camera detector for the public demo, which cannot run it.

    .venv/Scripts/python.exe deploy/record_camera.py

Needs requirements-detector.txt, models/yolox_s.onnx and videos/vtest.avi (see README).
Writes the annotated clip (faces already blurred by the detector), a still and the run's
counts into web/src. Build web/ afterwards.
"""
import sys
from datetime import date
from pathlib import Path

import cv2
import numpy as np

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))

from firstdoor.detect import model, video  # noqa: E402

CLIP = "vtest.avi"
SECONDS = 20
WIDTH = 576
STILL_AT_S = 4  # late enough that the tracker has boxed everyone
ASSETS = ROOT / "web" / "src" / "assets"
COUNTS = ROOT / "web" / "src" / "data" / "cameraDemo.ts"


def main():
    watcher = video.Watcher(model.Yolox(ROOT / "models" / "yolox_s.onnx"))
    capture = video.open_video(ROOT / "videos" / CLIP)
    ASSETS.mkdir(parents=True, exist_ok=True)
    writer = None
    frames = alerts = people = vehicles = 0
    try:
        for t, frame in video.frames(capture):
            if t >= SECONDS:
                break
            raised, jpeg = watcher.step(t, frame)
            picture = cv2.imdecode(np.frombuffer(jpeg, np.uint8), cv2.IMREAD_COLOR)
            scale = WIDTH / picture.shape[1]
            picture = cv2.resize(picture, None, fx=scale, fy=scale, interpolation=cv2.INTER_AREA)
            if writer is None:
                writer = cv2.VideoWriter(str(ASSETS / "camera-demo.webm"),
                                         cv2.VideoWriter_fourcc(*"VP80"), video.SAMPLE_FPS,
                                         (picture.shape[1], picture.shape[0]))
                if not writer.isOpened():
                    sys.exit("this OpenCV cannot write VP8 video")
            writer.write(picture)
            if frames == STILL_AT_S * video.SAMPLE_FPS:
                cv2.imwrite(str(ASSETS / "camera-demo.jpg"), picture, [cv2.IMWRITE_JPEG_QUALITY, 80])
            frames += 1
            alerts += len(raised)
            people = max(people, watcher.people)
            vehicles = max(vehicles, watcher.vehicles)
    finally:
        capture.release()
        if writer:
            writer.release()
    COUNTS.write_text(
        "/* Written by deploy/record_camera.py from one real run. Do not edit by hand. */\n"
        f'export const CAMERA_DEMO = {{ clip: "{CLIP}", recorded: "{date.today()}", seconds: {SECONDS}, '
        f"frames: {frames}, people: {people}, vehicles: {vehicles}, alerts: {alerts} }};\n",
        encoding="utf-8")
    size = (ASSETS / "camera-demo.webm").stat().st_size
    print(f"{frames} frames, {size / 1e6:.2f} MB | people {people}, vehicles {vehicles}, alerts {alerts}")


if __name__ == "__main__":
    main()
