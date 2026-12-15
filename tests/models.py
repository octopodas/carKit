"""Quick Blender preflight for shared hooks, palettes and all installed car sources."""
import sys
from pathlib import Path
import bpy
import numpy as np
sys.path.insert(0,str(Path(__file__).resolve().parents[1]/'models'))
import catalog

for kind in catalog.ids():
    bpy.ops.wm.read_factory_settings(use_empty=True)
    car = catalog.load(kind)
    assert callable(car.build) and callable(car.dress), kind
    assert catalog.palette(car), kind
    if hasattr(car, 'loft'):
        surface = car.loft()
        pos = surface.eval([(surface.n-1)/2],[(surface.K-1)/2])
        assert pos.shape==(1,3) and np.isfinite(pos).all(), kind
    print('Loaded',kind)
assert 'FINISHED' in bpy.ops.wm.read_factory_settings(use_empty=True)
assert bpy.ops.export_scene.gltf.get_rna_type()
print('Verified Blender source hooks, textures and glTF exporter')
