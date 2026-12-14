"""Serve this local simulator only; no real-device control endpoints."""
from functools import partial
from http.server import SimpleHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path
import argparse
import webbrowser
import urllib.request
import sys

parser=argparse.ArgumentParser();parser.add_argument('--port',type=int,default=8765);parser.add_argument('--open',action='store_true')
args=parser.parse_args()
root=Path(__file__).resolve().parent
class LocalHandler(SimpleHTTPRequestHandler):
    def end_headers(self):
        # This is a mutable local project. Avoid mixing an older Worker/module
        # with newly saved UI code or analysis data after an update.
        self.send_header('Cache-Control','no-store')
        super().end_headers()

class LocalHTTPServer(ThreadingHTTPServer):
    # Initial module imports arrive together, sometimes alongside a 3D load.
    # The stdlib default queue of five is small for that burst.
    request_queue_size=64

url=f'http://127.0.0.1:{args.port}/'
try:
    server=LocalHTTPServer(('127.0.0.1',args.port),partial(LocalHandler,directory=str(root)))
except OSError as error:
    try:
        with urllib.request.urlopen(url,timeout=1) as response:
            same_app=response.read(300000)==(root/'index.html').read_bytes()
    except (OSError,ValueError):
        same_app=False
    if same_app:
        print('Opening the running Sejong Nightmap at',url,flush=True)
        if args.open:webbrowser.open(url)
        sys.exit(0)
    print(f'Port {args.port} is unavailable. Try --port 8766. ({error})',file=sys.stderr)
    sys.exit(1)
print('Sejong Nightmap:',url,flush=True)
print('Press Ctrl+C to stop the local server.',flush=True)
if args.open:webbrowser.open(url)
try:server.serve_forever()
except KeyboardInterrupt:pass
finally:server.server_close()
