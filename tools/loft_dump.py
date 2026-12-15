"""The car's loft (its levels, no cut) sampled densely, for loft_view.py and loft_shade.py: the fast loop for reshaping a
skin against photographs (a few seconds, against ~50 s for render_cameras.py --source skin).

  blender -b -t 0 --python tools/loft_dump.py -- --car classic-saloon OUT.npz

Writes the right half's points on a grid (97 across the levels, 4 per span along them) and the wheels' numbers.
"""
import os, sys
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import numpy as np
import kit
A = kit.args(); car = kit.module(kit.opt(A, '--car', 'classic-saloon')); out = [a for a in A if a.endswith('.npz')][0]
import carkit
b = car.loft()
TH = np.linspace(0, b.n - 1, 97); T = np.linspace(0, b.K - 1, 4 * (b.K - 1) + 1)
G, H = np.meshgrid(TH, T, indexing='ij')
P = b.eval(G.ravel(), H.ravel()).reshape(len(TH), len(T), 3)
tyre = getattr(car, 'TYRE_F', getattr(car, 'TYRE_W', .165))
np.savez(out, P=P, axle=[car.AXLE_F, car.AXLE_R], track=[car.TRACK_F, car.TRACK_R] if hasattr(car, 'TRACK_F') else [car.TRACK]*2, tyre=tyre, radius=car.WHEEL_R)
print('DUMP', out, P.shape)
