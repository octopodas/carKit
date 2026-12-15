"""Labelled comparison sheets: the same shot before and after, stacked (or side by side), optionally cropped to a region,
so a change is judged in one image. System python3 with Pillow.

  python3 tools/sheet.py OUT.png before=A.png after=B.png [--crop x0,y0,x1,y1] [--across]
      [--scale .5]

--crop is in the source images' pixels (all the same size); --across puts them side by side instead of one above the
other."""
import sys
from PIL import Image, ImageDraw, ImageFont

a = sys.argv[1:]; out = a[0]; pairs = [x.split('=', 1) for x in a[1:] if '=' in x and not x.startswith('--')]
opt = lambda n, d=None: a[a.index(n) + 1] if n in a else d
crop = tuple(map(int, opt('--crop').split(','))) if opt('--crop') else None
scale = float(opt('--scale', '1'))
ims = []
for label, f in pairs:
    im = Image.open(f).convert('RGB')
    if crop: im = im.crop(crop)
    if scale != 1: im = im.resize((int(im.width * scale), int(im.height * scale)), Image.LANCZOS)
    d = ImageDraw.Draw(im)
    try: font = ImageFont.truetype('DejaVuSans-Bold.ttf', max(14, im.height // 28))
    except OSError: font = ImageFont.load_default()
    x0, y0, x1, y1 = d.textbbox((10, 8), label, font=font)
    d.rectangle((x0 - 6, y0 - 4, x1 + 6, y1 + 4), fill=(0, 0, 0)); d.text((10, 8), label, fill=(255, 255, 255), font=font)
    ims.append(im)
across = '--across' in a
W = sum(i.width for i in ims) if across else max(i.width for i in ims)
H = max(i.height for i in ims) if across else sum(i.height for i in ims)
sheet = Image.new('RGB', (W + 4 * (len(ims) - 1) * across, H + 4 * (len(ims) - 1) * (not across)), (255, 255, 255)); x = y = 0
for im in ims:
    sheet.paste(im, (x, y))
    if across: x += im.width + 4
    else: y += im.height + 4
sheet.save(out); print('SHEET', out, sheet.size)
