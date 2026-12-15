"""Loopback-only workshop. Expose built assets and create fresh template models."""
from argparse import Namespace
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
import json
import mimetypes
from pathlib import Path
import subprocess
import sys
import threading
from urllib.parse import urlsplit

from catalog import ROOT, CARS, HDRI, ID, color
from parameters import STYLES, parameters

WEB = ROOT/'viewer'
THREE = ROOT/'node_modules/three'
FILES = {'/':WEB/'index.html', '/style.css':WEB/'style.css', '/app.js':WEB/'app.js', '/sky.hdr':HDRI}
for name in ['build/three.module.js', 'build/three.core.js', 'examples/jsm/loaders/GLTFLoader.js',
             'examples/jsm/loaders/HDRLoader.js','examples/jsm/controls/OrbitControls.js',
             'examples/jsm/utils/BufferGeometryUtils.js', 'examples/jsm/libs/meshopt_decoder.module.js']:
    FILES['/three/'+name] = THREE/name

def assets():
    items, files = [], {}
    for mode in ('final', 'drafts'):
        for meta in sorted((ROOT/'build'/mode).glob('*/asset.json')):
            folder = meta.parent
            key = folder.name
            if not ID.fullmatch(key) or folder.is_symlink() or meta.is_symlink():
                continue
            base = f'/assets/{mode}/{key}/'
            links = {}
            for ext, suffix in [('model','.glb'), ('portable','-portable.glb'), ('shadow','-shadow.png'),
                                ('blend','.blend')]:
                path = folder/(key+suffix)
                if path.is_file() and not path.is_symlink():
                    files[base+path.name] = path
                    links[ext] = base+path.name
            if 'model' in links:
                items.append(dict(key=key, mode=mode, report=json.loads(meta.read_text()), links=links))
    return items, files

def serve(port, create):
    lock = threading.Lock()
    state = {'status':'idle'}

    def produce(key):
        try:
            log = ROOT/'build'/f'{key}.log'
            log.parent.mkdir(exist_ok=True)
            with log.open('w') as stream:
                subprocess.run([sys.executable, ROOT/'car.py','build',key],cwd=ROOT,
                               stdout=stream,stderr=subprocess.STDOUT,check=True)
            state.update(status='ready')
        except (OSError,subprocess.CalledProcessError):
            state.update(status='error', message=f'Build failed. See build/{key}.log')
        finally:
            lock.release()

    class Workshop(BaseHTTPRequestHandler):
        def reply(self, body, code=200, mime='application/json'):
            if not isinstance(body,bytes):
                body = json.dumps(body).encode()
            self.send_response(code)
            self.send_header('Content-Type',mime)
            self.send_header('Content-Length',str(len(body)))
            self.send_header('Cache-Control','no-store')
            self.send_header('X-Content-Type-Options','nosniff')
            self.send_header('X-Frame-Options','DENY')
            self.end_headers()
            self.wfile.write(body)

        def do_GET(self):
            path = urlsplit(self.path).path
            if path == '/status':
                return self.reply(state.copy())
            if path == '/catalog':
                return self.reply({'models':assets()[0], 'styles':{k:parameters(k) for k in STYLES}})
            file = FILES.get(path)
            if not file and path.startswith('/assets/'):
                file = assets()[1].get(path)
            if not file or not file.is_file():
                return self.send_error(404)
            return self.reply(file.read_bytes(),mime=mimetypes.guess_type(str(file))[0] or 'application/octet-stream')

        def do_POST(self):
            # Reject cross-origin forms and DNS rebinding. Build only a fresh local
            # copy of the bundled template. No browser path to run an existing script.
            host = f'127.0.0.1:{self.server.server_port}'
            if (self.path != '/new' or self.headers.get('Host') != host or
                self.headers.get('Origin') != 'http://'+host or
                self.headers.get('Content-Type') != 'application/json'):
                return self.send_error(403)
            if not lock.acquire(False):
                return self.reply({'message':'A model is already building.'},409)
            try:
                size = int(self.headers['Content-Length'])
                if not 0 < size < 4096:
                    raise ValueError('Invalid request size')
                data = json.loads(self.rfile.read(size))
                key, style = data['id'], data['style']
                if not isinstance(key,str) or not ID.fullmatch(key) or style not in STYLES:
                    raise ValueError('Choose a valid model ID and style')
                if (CARS/key).exists() or any((ROOT/'build'/k/key).exists() for k in ('drafts','final')):
                    raise ValueError('That ID is taken. Choose a new name.')
                title = data['title'].strip()
                if not 0 < len(title) <= 64:
                    raise ValueError('Use a title of 1–64 characters')
                dims = {k:data[k] for k in ('length','height','width','wheelbase','wheel_radius','track')}
                if any(type(n) not in (int,float) or not .1<=n<=15 for n in dims.values()):
                    raise ValueError('Check dimensions in metres')
                create(Namespace(car=key,style=style,title=title,paint=color(data['paint']),source=None,**dims))
                state.update(status='building',key=key,message='')
                threading.Thread(target=produce,args=(key,),daemon=True).start()
            except (KeyError,ValueError,TypeError,AttributeError,OSError) as exc:
                lock.release()
                return self.reply({'message':str(exc)},400)
            return self.reply(state.copy(),202)

        def log_message(self, fmt, *args):
            pass

    with ThreadingHTTPServer(('127.0.0.1',port),Workshop) as httpd:
        print(f'carKit  http://127.0.0.1:{httpd.server_port}  •  Ctrl+C stops the viewer',flush=True)
        httpd.serve_forever()
