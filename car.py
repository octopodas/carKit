#!/usr/bin/env python3
"""carKit • build editable Blender cars and game-ready glTF assets."""
import argparse
from importlib.util import find_spec
import json
import os
from pathlib import Path
import shutil
import subprocess as sp
import sys
import tempfile

ROOT = Path(__file__).resolve().parent
sys.path.insert(0, str(ROOT/'models'))
import catalog
from parameters import STYLES, parameters

BLENDER = os.getenv('BLENDER', 'blender')
TRANSFORM = ROOT/'node_modules/@gltf-transform/cli/bin/cli.js'
BUILD = ROOT/'build'

def doctor():
    ready = True
    for cmd in ([BLENDER, '--version'], ['node','-v']):
        try:
            print(cmd[0], sp.check_output(cmd,text=True).splitlines()[0])
        except (OSError,sp.CalledProcessError):
            print('Missing',cmd[0])
            ready = False
    for name in ['numpy', 'PIL', 'matplotlib']:
        print(name, 'available' if find_spec(name) else 'optional • see requirements.txt')
    for f in [TRANSFORM, ROOT/'node_modules/three/build/three.module.js',
              catalog.HDRI]:
        print(f.relative_to(ROOT), 'available' if f.is_file() else 'missing')
        ready &= f.is_file()
    if not ready:
        raise SystemExit('See README.md for setup instructions.')

def new(args):
    kind = args.car
    if not catalog.ID.fullmatch(kind):
        raise ValueError('use a short lowercase ID with letters, digits, hyphens or underscores')
    dest = catalog.CARS/kind
    if dest.exists():
        raise ValueError(f'{dest} already exists')
    if args.source:
        if any(getattr(args,k) is not None for k in ('length','height','width','wheelbase','wheel_radius','track')):
            raise ValueError('dimensions apply to --style. Edit the copied model for a custom body')
        cfg = catalog.metadata(args.source)
        source = catalog.CARS/args.source
    else:
        dimensions = {k: getattr(args, k) for k in ('length','height','width','wheelbase','wheel_radius','track')}
        cfg = {'dimensions': parameters(args.style or 'coupe', **dimensions)}
    cfg['title'] = args.title or kind.replace('-',' ').replace('_',' ').title()
    cfg['paint'] = args.paint or cfg.get('paint')
    with tempfile.TemporaryDirectory(dir=catalog.CARS) as tmp:
        folder = Path(tmp)/kind
        if args.source:
            shutil.copytree(source,folder,ignore=shutil.ignore_patterns('__pycache__','*.pyc'))
        else:
            folder.mkdir()
            shutil.copyfile(ROOT/'templates/road.py',folder/'model.py')
        (folder/'car.json').write_text(json.dumps(cfg,indent=2)+'\n')
        folder.rename(dest)
    print(f'Created {dest}\nEdit car.json and model.py, then run python3 car.py build {kind} --draft')

def compress(directory, kind):
    # Quantize only mesh children. Keep normals at 12 bits for clearcoat reflections.
    glb = directory/f'{kind}.glb'
    portable = directory/f'{kind}-portable.glb'
    glb.rename(portable)
    for args in (['dedup',portable,glb], ['weld',glb,glb],
                 ['meshopt',glb,glb,'--level','high','--quantize-position','14',
                  '--quantize-normal','12','--quantize-texcoord','12']):
        sp.run(['node',TRANSFORM,*args],check=True,stdout=sp.DEVNULL)

def check(directory, kind, draft=False, portable=False):
    file = directory/(kind + ('-portable' if portable else '') + '.glb')
    if not file.is_file():
        raise ValueError(f'build {kind} first. Missing {file}')
    data = sp.check_output(['node',ROOT/'tools/inspect.mjs',file,catalog.CARS/kind/'car.json',
                            'draft' if draft else 'baked'],text=True)
    stats = json.loads(data)
    if stats['meshopt'] != (not draft and not portable):
        raise ValueError(f'unexpected compression in {file.name}')
    m = stats['metres']
    print(f"{file.name}  {stats['triangles']:,} triangles  {len(stats['nodes'])} parts  "
          f"{m['length']:.3f} × {m['width']:.3f} × {m['height']:.3f} m  {stats['bytes']/1e6:.2f} MB")
    return stats

def output(kind, draft):
    return BUILD/('drafts' if draft else 'final')/kind

def finish(directory, kind, draft):
    if not draft:
        compress(directory, kind)
        check(directory, kind, portable=True)
    stats = check(directory, kind, draft)
    (directory/'asset.json').write_text(json.dumps(stats,indent=2)+'\n')

def build(args):
    if not TRANSFORM.is_file() or not shutil.which('node') or not (ROOT/'node_modules/three').is_dir():
        raise ValueError('install Node and run npm ci first')
    dest = output(args.car, args.draft)
    dest.parent.mkdir(parents=True,exist_ok=True)
    with tempfile.TemporaryDirectory(dir=dest.parent, prefix='.building-') as tmp:
        stage = Path(tmp)/args.car
        command = [BLENDER,'-b','--factory-startup','-t',str(args.threads),'--python-exit-code','1',
                   '--python',ROOT/'models/pipeline.py','--',args.car,stage]
        if args.draft:
            command.append('--draft')
        if args.preview:
            command.append('--preview')
        if args.paint:
            command.extend(['--paint',args.paint])
        print(f'Building {args.car} with Blender',flush=True)
        sp.run(command,check=True)
        finish(stage,args.car,args.draft)
        # A failed bake or failed check must leave the last usable asset in place.
        dest.mkdir(exist_ok=True)
        for f in stage.iterdir():
            f.replace(dest/f.name)
        if not args.preview:
            for tag in ('front','rear'):
                (dest/f'{args.car}-{tag}.png').unlink(missing_ok=True)
    print('Ready',dest)

def main():
    parser = argparse.ArgumentParser(description=__doc__)
    sub = parser.add_subparsers(dest='command',required=True)
    sub.add_parser('list',help='show installed models')
    sub.add_parser('doctor',help='check local dependencies')
    n = sub.add_parser('new',help='create an independent editable model')
    n.add_argument('car')
    base = n.add_mutually_exclusive_group()
    base.add_argument('--style',choices=STYLES,help='initial proportions (default coupe)')
    base.add_argument('--from',dest='source',help='copy an existing model instead')
    n.add_argument('--title')
    n.add_argument('--paint',type=catalog.color)
    for key in ('length','height','width','wheelbase','track','wheel-radius'):
        n.add_argument('--'+key,type=float,help='metres')
    b = sub.add_parser('build',help='create, bake, export and validate')
    b.add_argument('car')
    b.add_argument('--draft',action='store_true',help='skip baking and compression')
    b.add_argument('--preview',action='store_true',help='render front and rear studio views')
    b.add_argument('--paint',type=catalog.color,help='override paint on this build')
    b.add_argument('--threads',type=int,default=0,help='Blender CPU threads (0 uses all cores)')
    c = sub.add_parser('check',help='decode and inspect an existing GLB')
    c.add_argument('car')
    c.add_argument('--draft',action='store_true')
    v = sub.add_parser('view',help='start the local 3D inspector')
    v.add_argument('--port',type=int,default=8844)
    args = parser.parse_args()
    if args.command=='doctor':
        doctor()
    elif args.command=='list':
        for name in catalog.ids():
            print(f"{name:18} {catalog.metadata(name)['title']}")
    elif args.command=='new':
        new(args)
    elif args.command=='view':
        from viewer.server import serve
        serve(args.port, new)
    else:
        catalog.metadata(args.car)
        if args.command=='build':
            build(args)
        else:
            path = output(args.car,args.draft)
            check(path,args.car,args.draft)
            if not args.draft:
                check(path,args.car,portable=True)

if __name__ == '__main__':
    try:
        main()
    except (OSError,ValueError,sp.CalledProcessError) as error:
        sys.exit(f'carKit • {error}')
    except KeyboardInterrupt:
        sys.exit(130)
