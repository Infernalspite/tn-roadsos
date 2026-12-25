"""The cameras the control room is watching, one thread each."""
import threading
import time
from pathlib import Path

from firstdoor.detect import video
from firstdoor.detect.stats import Stats

IDLE = {"running": False, "finished": False, "seconds": 0, "duration": 0, "people": 0,
        "vehicles": 0, "alerts": 0, "two_wheeler_alerts": 0, "person_down_alerts": 0,
        "speed": 0, "error": ""}


class Feeds:
    def __init__(self, root, cameras, make_detector, on_alert, real_time=True,
                 fps=video.SAMPLE_FPS):
        """on_alert(camera id, alert, clip pictures, pictures per second)."""
        self.root, self.cameras = Path(root), {c.id: c for c in cameras}
        self.make_detector, self.on_alert, self.real_time = make_detector, on_alert, real_time
        self.fps = fps
        self.lock = threading.Lock()
        self.running = {}  # camera id -> (thread, stop event)
        self.states, self.latest, self.watchers = {}, {}, {}

    def status(self, camera_id):
        with self.lock:
            return dict(self.states.get(camera_id, IDLE))

    def frame(self, camera_id):
        return self.latest.get(camera_id)

    def counts(self, camera_id):
        """What the camera screen shows: how the run is going and what was followed."""
        watcher = self.watchers.get(camera_id)
        return {**self.status(camera_id), **(watcher.stats if watcher else Stats()).snapshot()}

    def start(self, camera_id):
        camera = self.cameras.get(camera_id)
        if camera is None or not camera.video:
            raise ValueError(f"camera {camera_id} has no video set in cameras.csv")
        path = self.root / camera.video
        if not path.is_file():
            raise ValueError(f"video not found: {camera.video}")
        with self.lock:
            if camera_id in self.running and self.running[camera_id][0].is_alive():
                return
            stop = threading.Event()
            thread = threading.Thread(target=self._watch, args=(camera_id, path, stop),
                                      daemon=True)
            self.running[camera_id] = (thread, stop)
            self.states[camera_id] = dict(IDLE, running=True)
        thread.start()

    def stop(self, camera_id):
        with self.lock:
            entry = self.running.pop(camera_id, None)
        if entry:
            entry[1].set()
            entry[0].join(timeout=10)

    def stop_all(self):
        for camera_id in list(self.running):
            self.stop(camera_id)

    def _set(self, camera_id, **values):
        with self.lock:
            self.states[camera_id].update(values)

    @staticmethod
    def _tally(raised):
        return {"alerts": len(raised),
                "two_wheeler_alerts": sum(1 for a in raised if a["two_wheeler"]),
                "person_down_alerts": sum(1 for a in raised if a["person_down"])}

    def _watch(self, camera_id, path, stop):
        capture, raised = None, []
        try:
            watcher = video.Watcher(self.make_detector())
            self.watchers[camera_id] = watcher
            capture = video.open_video(path)
            self._set(camera_id, duration=round(video.duration(capture), 1))
            started = time.monotonic()
            pending = []  # alerts waiting for the rest of their clip
            for t, frame in video.frames(capture, self.fps):
                if stop.is_set():
                    return
                new, self.latest[camera_id] = watcher.step(t, frame)
                pending += new
                for alert in [a for a in pending if t >= a["impact"] + video.CLIP_AFTER_S]:
                    pending.remove(alert)
                    raised.append(alert)
                    self.on_alert(camera_id, alert, watcher.clip(alert["impact"]), self.fps)
                elapsed = max(time.monotonic() - started, 1e-6)
                self._set(camera_id, seconds=round(t, 1), people=watcher.people,
                          vehicles=watcher.vehicles, speed=round(t / elapsed, 2),
                          **self._tally(raised))
                if self.real_time:  # never faster than the video; slower is allowed
                    stop.wait(max(0, t - (time.monotonic() - started)))
            for alert in pending:
                raised.append(alert)
                self.on_alert(camera_id, alert, watcher.clip(alert["impact"]), self.fps)
            self._set(camera_id, finished=True, **self._tally(raised))
        except Exception as err:  # shown on the screen: a silent dead camera is worse
            self._set(camera_id, error=f"detector stopped: {err}")
        finally:
            if capture:
                capture.release()
            self._set(camera_id, running=False)
