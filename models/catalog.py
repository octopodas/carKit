"""The CLI can read metadata without importing Blender or executing a model."""
import importlib.util
import json
from pathlib import Path
import re

ROOT = Path(__file__).resolve().parents[1]
CARS = ROOT / 'cars'
HDRI = ROOT / 'models/lighting/kloofendal_48d_partly_cloudy_puresky-hdri.hdr'
ID = re.compile(r'[a-z0-9][a-z0-9_-]{0,62}')

def ids():
    return sorted(p.name for p in CARS.iterdir()
                  if ID.fullmatch(p.name) and (p/'model.py').is_file() and (p/'car.json').is_file())

def color(value):
    if not isinstance(value, str) or not re.fullmatch(r'#[a-fA-F0-9]{6}', value):
        raise ValueError('paint must be a quoted sRGB hex value like "#2a405e"')
    return value.lower()

def metadata(kind):
    if kind not in ids():
        raise ValueError(f'unknown car {kind!r}. Choose from {", ".join(ids())}')
    cfg = json.loads((CARS/kind/'car.json').read_text())
    if not isinstance(cfg.get('title'), str) or not cfg['title'].strip():
        raise ValueError(f'{kind} needs a title in car.json')
    if cfg.get('paint') is not None:
        color(cfg['paint'])
    if 'max_triangles' in cfg and (type(cfg['max_triangles']) is not int or cfg['max_triangles'] < 1):
        raise ValueError('max_triangles must be a positive integer')
    return cfg

def load(kind):
    cfg = metadata(kind)
    spec = importlib.util.spec_from_file_location('vehicle_' + kind, CARS/kind/'model.py')
    car = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(car)
    car.config = cfg
    return car

def palette(car, paint=None):
    import details
    mats = car.materials()
    plate = getattr(car, 'PLATE_TEXTURE', None)
    if plate:
        for end, suffix in [('front', ''), ('rear', '-rear')]:
            mats['plate_' + end] = details.image_material(
                f'Number plate {plate} {end}', f'plate-{plate}{suffix}.jpg')
    paint = paint or car.config.get('paint')
    if paint:
        # Principled BSDF uses linear RGB. Match the color picked in the viewer.
        def linear(i):
            c = int(color(paint)[i:i+2], 16) / 255
            return c/12.92 if c <= .04045 else ((c+.055)/1.055)**2.4
        rgba = (linear(1), linear(3), linear(5), 1)
        mats['paint'].node_tree.nodes['Principled BSDF'].inputs['Base Color'].default_value = rgba
        mats['paint'].diffuse_color = rgba
    # Export material properties directly so viewers don't need custom shaders.
    for key, alpha in [('glass', .39), ('cover', .08), ('lens', .22), ('lens_amber', .30)]:
        if key in mats:
            mat = mats[key]
            mat.node_tree.nodes['Principled BSDF'].inputs['Alpha'].default_value = alpha
            mat.surface_render_method = 'BLENDED'
            mat.use_backface_culling = key in ('glass', 'cover')
    return mats
