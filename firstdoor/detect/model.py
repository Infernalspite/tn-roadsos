"""YOLOX-s (Megvii, Apache 2.0) through onnxruntime. Trained on COCO, so no auto-rickshaws."""
from pathlib import Path

import numpy as np

from firstdoor.detect.track import FAINT, Detection

SIZE = 640
STRIDES = (8, 16, 32)
ANCHORS = sum((SIZE // s) ** 2 for s in STRIDES)
KINDS = {0: "person", 1: "two_wheeler", 2: "vehicle", 3: "two_wheeler", 5: "vehicle", 7: "vehicle"}
MERGE_IOU = 0.45


def _grid():
    cells, strides = [], []
    for stride in STRIDES:
        side = SIZE // stride
        y, x = np.mgrid[:side, :side]
        cells.append(np.stack((x, y), axis=-1).reshape(-1, 2))
        strides.append(np.full((side * side, 1), stride))
    return np.concatenate(cells).astype(np.float32), np.concatenate(strides).astype(np.float32)


CELLS, CELL_STRIDE = _grid()


def _overlaps(box, boxes):
    lo = np.maximum(box[:2], boxes[:, :2])
    hi = np.minimum(box[2:], boxes[:, 2:])
    both = np.prod(np.clip(hi - lo, 0, None), axis=1)
    area = np.prod(boxes[:, 2:] - boxes[:, :2], axis=1)
    return both / (area + np.prod(box[2:] - box[:2]) - both + 1e-9)


def decode(output, ratio, min_score=FAINT):
    """Raw (anchors, 85) model output to road users, in the original frame's pixels."""
    centre = (output[:, :2] + CELLS) * CELL_STRIDE
    size = np.exp(output[:, 2:4]) * CELL_STRIDE
    boxes = np.concatenate((centre - size / 2, centre + size / 2), axis=1) / ratio
    scores = output[:, 4:5] * output[:, 5:]
    cls = scores.argmax(axis=1)
    best = scores[np.arange(len(scores)), cls]
    found = []
    for kind in ("person", "two_wheeler", "vehicle"):
        wanted = [c for c, k in KINDS.items() if k == kind]
        index = np.flatnonzero(np.isin(cls, wanted) & (best >= min_score))
        index = index[np.argsort(-best[index])]
        while len(index):
            i, index = index[0], index[1:]
            found.append(Detection(kind, tuple(float(v) for v in boxes[i]), float(best[i])))
            if len(index):
                index = index[_overlaps(boxes[i], boxes[index]) < MERGE_IOU]
    return found


class Yolox:
    def __init__(self, path):
        import onnxruntime

        if not Path(path).is_file():
            raise FileNotFoundError(f"model not found: {path}")
        self.session = onnxruntime.InferenceSession(str(path), providers=["CPUExecutionProvider"])
        self.input = self.session.get_inputs()[0].name

    def __call__(self, frame):
        """frame: a BGR picture as OpenCV reads it."""
        import cv2

        ratio = min(SIZE / frame.shape[0], SIZE / frame.shape[1])
        high, wide = int(frame.shape[0] * ratio), int(frame.shape[1] * ratio)
        padded = np.full((SIZE, SIZE, 3), 114, dtype=np.uint8)
        padded[:high, :wide] = cv2.resize(frame, (wide, high))
        blob = padded.transpose(2, 0, 1)[None].astype(np.float32)
        return decode(self.session.run(None, {self.input: blob})[0][0], ratio)
