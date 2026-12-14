"""Web tally server for Arduino USB or AVMATRIX LAN."""
import argparse
import json
import ipaddress
import threading
import time
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from urllib.parse import urlsplit

TIMEOUT = 2.0

class State:
    def __init__(self):
        self.lock = threading.Lock()
        self.program = '0000'
        self.preview = '0000'
        self.updated = 0.0

    def set_line(self, line):
        parts = line.strip().split(',')
        if len(parts) != 3 or parts[0] != 'TALLY':
            return False
        if any(len(part) != 4 or set(part) - {'0', '1'} for part in parts[1:]):
            return False
        with self.lock:
            self.program, self.preview = parts[1:]
            self.updated = time.monotonic()
        return True

    def get(self, cam, active_low):
        with self.lock:
            connected = time.monotonic() - self.updated < TIMEOUT
            p, v = self.program[cam-1], self.preview[cam-1]
        if not connected:
            return {'status': 'offline'}
        active = '0' if active_low else '1'
        return {'status': 'program' if p == active else 'preview' if v == active else 'idle'}


def serial_worker(state, port):
    import serial
    while True:
        try:
            with serial.Serial(port, 115200, timeout=1) as connection:
                print('Arduino connected:', port, flush=True)
                while True:
                    line = connection.readline().decode('ascii', errors='replace')
                    state.set_line(line)
        except (serial.SerialException, OSError) as exc:
            print('Arduino unavailable:', exc, flush=True)
            time.sleep(2)

PAGE = '''<!doctype html><html lang="ru"><head><meta charset="utf-8"><meta name="viewport" content="width=device-width,initial-scale=1"><title>CAM {cam}</title><style>
*{{box-sizing:border-box}} body{{margin:0;background:#24272c;color:white;font-family:system-ui,sans-serif;display:grid;place-items:center;min-height:100vh;text-align:center}} body.program{{background:#d31522}} body.preview{{background:#008f46}} body.offline{{background:#424752}} h1{{font-size:clamp(4rem,18vw,12rem);margin:0}} p{{font-size:clamp(1.5rem,5vw,3rem);margin:.4em}}
</style></head><body class="offline"><main><h1>CAM {cam}</h1><p id="status">НЕТ СВЯЗИ</p></main><script>
const labels={{program:'В ЭФИРЕ',preview:'PREVIEW',idle:'НЕ ВЫБРАНА',offline:'НЕТ СВЯЗИ'}};
async function update(){{try{{let r=await fetch('/api/cam{cam}',{{cache:'no-store',signal:AbortSignal.timeout(1500)}});if(!r.ok)throw Error();let d=await r.json();if(!(d.status in labels))throw Error();document.body.className=d.status;document.getElementById('status').textContent=labels[d.status];}}catch(e){{document.body.className='offline';document.getElementById('status').textContent=labels.offline;}}}}
update();setInterval(update,500);
</script></body></html>'''


def handler_for(state, active_low):
    class Handler(BaseHTTPRequestHandler):
        def do_GET(self):
            path = urlsplit(self.path).path
            if path == '/':
                data = ('<!doctype html><meta charset="utf-8"><h1>TSTallyLAN</h1>' + ''.join(f'<p><a href="/cam{i}">Камера {i}</a></p>' for i in range(1, 5))).encode()
                content_type = 'text/html; charset=utf-8'
            elif path in [f'/cam{i}' for i in range(1, 5)]:
                data = PAGE.format(cam=int(path[-1])).encode()
                content_type = 'text/html; charset=utf-8'
            elif path in [f'/api/cam{i}' for i in range(1, 5)]:
                data = json.dumps(state.get(int(path[-1]), active_low)).encode()
                content_type = 'application/json'
            else:
                self.send_error(404)
                return
            self.send_response(200)
            self.send_header('Content-Type', content_type)
            self.send_header('Content-Length', str(len(data)))
            self.send_header('Cache-Control', 'no-store')
            self.end_headers()
            self.wfile.write(data)
        def log_message(self, format, *args):
            pass
    return Handler


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    sources = parser.add_mutually_exclusive_group(required=True)
    sources.add_argument('--port', help='Arduino serial port, e.g. COM3 or /dev/ttyACM0')
    sources.add_argument('--mixer-ip', help='AVMATRIX mixer IPv4 address (experimental)')
    sources.add_argument('--demo', action='store_true', help='Show simulated states without hardware')
    parser.add_argument('--local-ip', default='0.0.0.0', help='Local IPv4 interface for mixer UDP')
    parser.add_argument('--http-port', type=int, default=8080)
    parser.add_argument('--active', choices=('low', 'high'), default='low')
    args = parser.parse_args()
    if args.mixer_ip:
        try:
            ipaddress.IPv4Address(args.mixer_ip)
            ipaddress.IPv4Address(args.local_ip)
        except ValueError as exc:
            parser.error(str(exc))
        from avmatrix import NetworkState, network_worker
        state = NetworkState()
        threading.Thread(target=network_worker, args=(state, args.mixer_ip, args.local_ip), daemon=True).start()
    else:
        state = State()
    if args.demo:
        def demo():
            while True:
                active, inactive = ('0', '1') if args.active == 'low' else ('1', '0')
                state.set_line(f'TALLY,{active}{inactive}{inactive}{inactive},{inactive}{active}{inactive}{inactive}')
                time.sleep(.5)
        threading.Thread(target=demo, daemon=True).start()
    elif args.port:
        try:
            import serial  # noqa: F401
        except ImportError:
            parser.error('install pyserial: python -m pip install pyserial')
        if not hasattr(serial, 'Serial') or not hasattr(serial, 'SerialException'):
            parser.error(
                'imported an incompatible serial module from '
                f'{getattr(serial, "__file__", None)!r}; install pyserial and check '
                'for a conflicting serial package or local serial.py/serial folder'
            )
        threading.Thread(target=serial_worker, args=(state, args.port), daemon=True).start()
    server = ThreadingHTTPServer(('0.0.0.0', args.http_port), handler_for(state, args.active == 'low'))
    print(f'Open http://<computer-IP>:{args.http_port}/cam1 (Ctrl+C to stop)', flush=True)
    try:
        server.serve_forever()
    except KeyboardInterrupt:
        pass
    finally:
        server.server_close()

if __name__ == '__main__':
    main()
