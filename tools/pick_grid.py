"""A crop of a photograph with a labelled pixel grid in the photograph's own pixels, for reading feature positions by eye
(a lamp's chrome tip, a door's corner, a tyre's contact), with optional marks to check picks. Plain python3 (Pillow).

  python3 tools/pick_grid.py PHOTO OUT x0 y0 x1 y1 [--scale 3] [--grid 10] \
      [--pts "x,y;x,y"]

Lines every --grid px, labelled every five; --pts circles points (original pixels). Zoom (--scale 3-4) until the edge
you pick is several pixels wide: picks off by 5 px moved a rear camera's scale by 2 % on one car.
"""
import sys
from PIL import Image, ImageDraw
a = sys.argv[1:]
def opt(k, d):
    return a[a.index(k) + 1] if k in a else d
s = float(opt('--scale', '2')); g = int(opt('--grid', '20')); pts = opt('--pts', '')
x0, y0, x1, y1 = map(int, a[2:6])
im = Image.open(a[0]).convert('RGB').crop((x0, y0, x1, y1)); im = im.resize((int((x1 - x0) * s), int((y1 - y0) * s)), Image.LANCZOS)
d = ImageDraw.Draw(im)
for x in range((x0 // g + 1) * g, x1, g):
    X = (x - x0) * s; big = x % (g * 5) == 0
    d.line([(X, 0), (X, im.size[1])], fill=(255, 255, 0) if big else (90, 90, 0), width=1)
    if big: d.text((X + 2, 2), str(x), fill=(255, 255, 0))
for y in range((y0 // g + 1) * g, y1, g):
    Y = (y - y0) * s; big = y % (g * 5) == 0
    d.line([(0, Y), (im.size[0], Y)], fill=(0, 255, 255) if big else (0, 90, 90), width=1)
    if big: d.text((2, Y + 2), str(y), fill=(0, 255, 255))
for p in filter(None, pts.split(';')):
    x, y = map(float, p.split(',')); X, Y = (x - x0) * s, (y - y0) * s
    d.ellipse([X - 4, Y - 4, X + 4, Y + 4], outline=(255, 0, 255), width=2)
im.save(a[1], quality=92)
