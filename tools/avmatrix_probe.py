"""Experimental AVMATRIX PVS0403U UDP state probe; does not send switch commands."""
import argparse
import datetime
import ipaddress
import socket
import sys

# Publicly documented/example command "Get current state" for PVS0403U.
# https://github.com/bitfocus/companion-module-requests/issues/936
GET_STATE = bytes.fromhex('5a0b0000000002fe0166dd')


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('ip', help='IPv4 address of the mixer')
    parser.add_argument('--local-ip', default='0.0.0.0', help='local interface address (default: all interfaces)')
    parser.add_argument('--local-port', type=int, default=19522)
    parser.add_argument('--device-port', type=int, default=19523)
    args = parser.parse_args()
    try:
        ipaddress.IPv4Address(args.ip)
        ipaddress.IPv4Address(args.local_ip)
    except ValueError as exc:
        parser.error(str(exc))
    if not 1 <= args.local_port <= 65535 or not 1 <= args.device_port <= 65535:
        parser.error('ports must be between 1 and 65535')
    try:
        with socket.socket(socket.AF_INET, socket.SOCK_DGRAM) as sock:
            sock.bind((args.local_ip, args.local_port))
            sock.settimeout(1)
            print(f'Listening on {args.local_ip}:{args.local_port}; mixer {args.ip}:{args.device_port}', flush=True)
            print('Sending one experimental state request. Press Ctrl+C to stop.', flush=True)
            sock.sendto(GET_STATE, (args.ip, args.device_port))
            while True:
                try:
                    packet, (source, port) = sock.recvfrom(65535)
                except socket.timeout:
                    continue
                if source != args.ip:
                    continue
                stamp = datetime.datetime.now().isoformat(timespec='milliseconds')
                print(f'{stamp} {source}:{port} {packet.hex(" ")}', flush=True)
    except KeyboardInterrupt:
        print('\nStopped.')
    except OSError as exc:
        print(f'Network error: {exc}', file=sys.stderr)
        sys.exit(1)


if __name__ == '__main__':
    main()
