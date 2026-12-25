"""Replay the image controller up to the actual decision. Add --video to decode Compare.mp4."""
import argparse
from collections import Counter
import hashlib
import json
import os
from pathlib import Path
import re
import sys

import cv2
import numpy as np
from numpy.testing import assert_allclose

sys.dont_write_bytecode = True
HERE = Path(__file__).resolve().parent
PIX = HERE.parent / 'pixel6'
CODES = 'ABCDEF'
sys.path[:0] = [str(HERE), str(PIX)]


def require(test, message):
    if not test:
        raise ValueError(message)


class ImageInputs:
    """Restrict input during import, photographic calibration, and inference."""
    def __init__(self):
        self.active = False
        self.subject = None
        self.stop = 0
        self.opened = set()
        self.glob = Path.glob
        self.fromfile = np.fromfile
        self.imread = cv2.imread

    def check(self, filename):
        p = Path(os.fsdecode(filename)).resolve()
        match = re.fullmatch(r'([0-9]{3})_([LR])\.png', p.name)
        if match and self.subject:
            f = int(match[1])
            if self.stop:
                ok = p.parent == PIX/'photos'/self.subject and (1 <= f <= 12 or 76 <= f <= self.stop)
            else:
                ok = p.parent == PIX/'calibration'/self.subject and 0 <= f <= 12
            if ok:
                self.opened.add(p)
                return
        raise RuntimeError(f'Blocked image access {p} during {self.subject}, last={self.stop}')

    def audit(self, name, args):
        if not self.active or name != 'open' or not isinstance(args[0], (str, bytes)):
            return
        p = Path(os.fsdecode(args[0])).resolve()
        if p == PIX/'hand_offsets.json':
            return
        if p.suffix.lower() in {'.py', '.pyc', '.pyd', '.dll'}:
            if not p.is_relative_to(HERE.parent):
                return  # Python dependencies
            if p in {HERE/'controller.py', PIX/'pixels.py', PIX/'imagecal.py'}:
                return
            if p.parent.name == '__pycache__' and p.name.split('.')[0] in {'controller', 'pixels', 'imagecal'}:
                return
        self.check(p)

    def __enter__(self):
        def upto(folder, pattern, *args, **kwargs):
            for p in self.glob(folder, pattern, *args, **kwargs):
                if p.parent.parent == PIX/'photos':
                    if p.parent.name != self.subject or int(p.stem.split('_')[0]) > self.stop:
                        continue
                yield p

        def read_array(file, *args, **kwargs):
            self.check(file)
            return self.fromfile(file, *args, **kwargs)

        def read_image(file, *args, **kwargs):
            self.check(file)
            return self.imread(file, *args, **kwargs)

        sys.addaudithook(self.audit)
        Path.glob, np.fromfile, cv2.imread = upto, read_array, read_image
        self.active = True
        return self

    def __exit__(self, *exc):
        self.active = False
        Path.glob, np.fromfile, cv2.imread = self.glob, self.fromfile, self.imread


def verify_gate(case):
    """Independently rederive the pixel6 gate from the estimated 3-D points."""
    hands = np.asarray(case['hands'], dtype=float)
    require(hands.shape == (2, 3) and np.isfinite(hands).all(), 'invalid hands')
    count = trigger = 0
    for f, row in enumerate(case['frames'], 76):
        label = f"{case['code']} frame {f}"
        require(row['frame'] == f and len(row['kind']) == len(row['rims']) == 2, label)
        ok = f >= 78 and 1 in row['kind']
        for s, point in enumerate(row['rims']):
            if point is None:
                require(row['lead'][s] is None and row['below'][s] is None, label)
                ok = False
                continue
            _, lead, below = (hands[s] - np.asarray(point, dtype=float)) * 1000.
            assert_allclose((lead, below), (row['lead'][s], row['below'][s]),
                            rtol=0., atol=1e-8, err_msg=label)
            ok = ok and 8 <= lead <= 22 and below > 0
        count = count + 1 if ok else 0
        require(row['run'] == count, 'streak mismatch: ' + label)
        if count == 3 and not trigger:
            trigger = f
    require(trigger == case['trigger'], 'wrong trigger ' + case['code'])


def replay(targets):
    result = {}
    with ImageInputs() as files:
        import imagecal
        import pixels
        import controller
        require(Path(imagecal.__file__).resolve() == PIX/'imagecal.py', 'unexpected imagecal')
        require(Path(pixels.__file__).resolve() == PIX/'pixels.py', 'unexpected pixels')
        offsets = json.loads((PIX/'hand_offsets.json').read_text(encoding='utf-8-sig'))
        sample = {}
        for c in CODES:
            files.subject = c
            folder = PIX/'calibration'/c
            sample[c] = imagecal.silhouette(folder)[:, None] - imagecal.fixture(folder)
        for c in CODES:
            expected = targets[c]
            files.subject = c
            stop = files.stop = expected['trigger'] or expected['frames'][-1]['frame']
            offset = np.median([v for k, v in sample.items() if k != c], axis=0)
            assert_allclose(offset, offsets[c], rtol=0., atol=1e-12, err_msg=c)
            actual = controller.trial(c, offset, last=stop)
            for key in ('code', 'hands', 'trigger'):
                require(actual[key] == expected[key], f'{c} mismatch: {key}')
            prefix = [r for r in expected['frames'] if r['frame'] <= stop]
            require(actual['frames'] == prefix, f'{c} changed when future photos were removed')
            require(prefix[-1]['frame'] == stop, f'{c} missing final observation')
            verify_gate(actual)
            result[c] = dict(last_photo_frame=stop, trigger=actual['trigger'],
                             prefix_identical=True, original_gate_checked=True)
            print(c, result[c], flush=True)
    result['photos_read'] = dict(Counter(p.parent.parent.name for p in files.opened))
    result['image_files_sha256'] = hashlib.sha256(b''.join(
        hashlib.sha256(p.read_bytes()).digest() for p in sorted(files.opened))).hexdigest()
    result['offsets_recomputed_leave_one_out'] = True
    return result


def decode_video():
    video = cv2.VideoCapture(str(HERE/'Compare.mp4'))
    try:
        require(video.isOpened(), 'Cannot open Compare.mp4')
        fps = video.get(cv2.CAP_PROP_FPS)
        total = int(video.get(cv2.CAP_PROP_FRAME_COUNT))
        require(fps > 0 and total > 0, 'Invalid video metadata')
        n = 0
        while True:
            ok, im = video.read()
            if not ok:
                break
            require(im.shape == (1080, 1920, 3), f'Unexpected frame size at {n}')
            n += 1
        require(n == total, f'Decoded {n}/{total} frames')
        return dict(frames=n, fps=fps, seconds=n/fps, width=1920, height=1080)
    finally:
        video.release()


def verify(video=False):
    data = (HERE/'detection.json').read_bytes()
    targets = json.loads(data)
    require(set(targets) == set(CODES), 'Expected A through F')
    report = replay(targets)
    report['detection_sha256'] = hashlib.sha256(data).hexdigest()
    gates = HERE/'gates.json'
    if gates.exists():
        require(json.loads(gates.read_bytes()) == {c: report[c]['trigger'] for c in CODES},
                'gates.json disagrees with replay')
        report['gates_identical'] = True
    if video:
        report['video'] = decode_video()
    (HERE/'verified.json').write_text(json.dumps(report, indent=2, allow_nan=False), encoding='utf8')
    print(report, flush=True)


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--video', action='store_true')
    verify(parser.parse_args().video)
