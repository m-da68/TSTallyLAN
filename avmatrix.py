"""Experimental read-only PVS0403U Program/Preview over UDP."""
import socket
import threading
import time

GET_STATE = bytes.fromhex('5a0b0000000002fe0166dd')
POLL_INTERVAL = 1.0
STALE_AFTER = 4.0


def parse_selection(data):
    """Return (command, source), or None for malformed/unrelated datagrams."""
    if (len(data) != 11 or data[0] != 0x5a or data[1:3] != b'\x0b\x00'
            or data[6] != 2 or data[-1] != 0xdd
            or sum(data[:-2]) & 0xff != data[-2]
            or data[7] not in (0x12, 0x13)):
        return None
    return data[7], data[8]


class NetworkState:
    def __init__(self):
        self.lock = threading.Lock()
        self.values = {0x12: None, 0x13: None}
        self.updated = {0x12: 0.0, 0x13: 0.0}

    def accept(self, packet):
        selection = parse_selection(packet)
        if selection is None:
            return False
        command, value = selection
        with self.lock:
            # 1..4 are inputs; 5 is Pattern. Unknown values fail closed.
            self.values[command] = value if value in range(1, 6) else None
            self.updated[command] = time.monotonic()
        return True

    def clear(self):
        with self.lock:
            self.values = {0x12: None, 0x13: None}
            self.updated = {0x12: 0.0, 0x13: 0.0}

    def get(self, cam, active_low=True):
        del active_low  # GPIO polarity does not apply to LAN.
        with self.lock:
            now = time.monotonic()
            if any(self.values[k] is None or now - self.updated[k] >= STALE_AFTER for k in (0x12, 0x13)):
                return {'status': 'offline'}
            program, preview = self.values[0x12], self.values[0x13]
        return {'status': 'program' if cam == program else 'preview' if cam == preview else 'idle'}


def network_worker(state, device_ip, local_ip='0.0.0.0', local_port=19522, device_port=19523):
    while True:
        try:
            with socket.socket(socket.AF_INET, socket.SOCK_DGRAM) as sock:
                sock.bind((local_ip, local_port))
                sock.settimeout(0.2)
                state.clear()
                print(f'AVMATRIX: {device_ip}:{device_port}, local {local_ip}:{local_port}', flush=True)
                next_poll = 0.0
                while True:
                    now = time.monotonic()
                    if now >= next_poll:
                        sock.sendto(GET_STATE, (device_ip, device_port))
                        next_poll = now + POLL_INTERVAL
                    try:
                        packet, source = sock.recvfrom(65535)
                    except socket.timeout:
                        continue
                    if source == (device_ip, device_port):
                        state.accept(packet)
        except OSError as exc:
            state.clear()
            print(f'AVMATRIX network error: {exc}; retrying', flush=True)
            time.sleep(2)
