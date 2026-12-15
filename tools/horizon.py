"""The horizon's image row from lamp posts (or any uprights of one height standing on one level): each cuts the horizon
at the same fraction of its height, so posts at different distances fix the row. Plain python3.

  python3 tools/horizon.py top,base top,base [top,base ...]

Give each post's top and foot rows (original pixels). Prints the row from every pair and their least-squares row, which
bundle.py takes as a photograph's "horizon". Pair a near post with a far one: two at one distance tell nothing (their
fractions agree for any row). A post whose foot hides behind a flower bed, or stands on a raised lawn, skews it: two
pairs in one photograph gave rows 711 and 739.
"""
import sys, itertools
import numpy as np
posts = [tuple(map(float, a.split(','))) for a in sys.argv[1:]]
rows = []
for (t1, b1), (t2, b2) in itertools.combinations(posts, 2):
    h1, h2 = b1 - t1, b2 - t2
    if abs(h1 - h2) < 1e-6: continue
    r = (b1 * h2 - b2 * h1) / (h2 - h1); rows.append((r, abs(h1 - h2)))
    print(f'HORIZON pair ({t1:.0f},{b1:.0f}) ({t2:.0f},{b2:.0f}): row {r:.0f}')
# least squares: the row r and the fraction k with base - r = k (base - top) for every post
A = np.array([[1.0, b - t] for t, b in posts]); y = np.array([b for t, b in posts])
(r, k), *_ = np.linalg.lstsq(A, y, rcond=None)
print(f'HORIZON row {r:.0f} (the camera at {k:.2f} of the posts\' height)')
