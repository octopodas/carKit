"""The photo's and the model's end silhouettes compared row by row, through the camera photo_match.py solved: where
photo_match's ENDS samples eight rows, this reads every few, so a step a few centimetres tall shows (one van's
ledge under its rear window was 4 cm proud over 13 cm of height, and ENDS saw none of it). Plain python3 (numpy,
Pillow).

  python3 tools/silhouette_rows.py OUT/side-camera.json OUT/TAG-side-model.png \
      [--end left|right] [--rows 340:900] [--step 6] [--run 20] [--plane x=0]

Each row's edge is the first run of car pixels at least --run wide from that end of the image, so small parts standing
off the body (a hinge, a lid's corner, a mirror) are skipped. The photo's car is what differs from its backdrop (as
trace.py's --auto), the model's what is not black in photo_match's -model.png. Both edges are traced onto --plane (the
centre line, x = 0, for a side view's nose and tail) and printed as build-frame (z, photo y, model y) with the
difference in mm (+ the model stands out past the photo). Both go through the same camera, so the perspective that puts
a silhouette a centimetre or so off the centre line cancels; compare the differences, not the absolute y.
"""
import sys, json
import numpy as np
from PIL import Image

argv = sys.argv[1:]
def opt(name, default=None): return argv[argv.index(name) + 1] if name in argv else default
cam = json.load(open(argv[0])); R = np.array(cam['rotation']); C = np.array(cam['position']); f = cam['focal']
cx, cy = cam['centre']
axis, value = opt('--plane', 'x=0').split('='); K = 'xyz'.index(axis.strip()); value = float(value)
def on(u, v):
    d = R.T @ np.array([(u - cx) / f, (v - cy) / f, 1.0]); return C + d * ((value - C[K]) / d[K])
p = np.asarray(Image.open(cam['photo']).convert('RGB')).astype(int)
m = np.asarray(Image.open(argv[1]).convert('RGB')).astype(int)
bg = np.median(np.concatenate([p[:20].reshape(-1, 3), p[:, :20].reshape(-1, 3)]), 0)
photo, model = np.abs(p - bg).max(-1) > 13, m.max(-1) > 12
right = opt('--end', 'left') == 'right'; run = int(opt('--run', '20')); step = int(opt('--step', '6'))
a, b = (int(s) for s in opt('--rows', '340:900').split(':'))

def edge(row):
    r = row[::-1] if right else row; idx = np.flatnonzero(r)
    if not len(idx): return None
    br = np.flatnonzero(np.diff(idx) > 1); starts = np.r_[idx[0], idx[br + 1]]; ends = np.r_[idx[br], idx[-1]]
    for s_, e_ in zip(starts, ends):
        if e_ - s_ >= run: return (len(row) - 1 - s_) if right else s_
    return None

free = [i for i in range(3) if i != K]; j = free[0]
print(f'ROWS {"right" if right else "left"} end on {axis}={value:g}: z, photo {"xyz"[j]}, model {"xyz"[j]}, model past photo (mm)')
for v in range(a, b, step):
    e1, e2 = edge(photo[v]), edge(model[v])
    if e1 is None or e2 is None: continue
    P1, P2 = on(e1, v), on(e2, v); out = (P2[j] - P1[j]) * (-1 if (P1[j] < 0) else 1)
    print(f'ROW z {P1[2]:.3f}  photo {P1[j]:+.3f}  model {P2[j]:+.3f}  {1000 * out:+5.0f}')
