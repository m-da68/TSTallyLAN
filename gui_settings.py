"""Input validation for the desktop launcher."""
import ipaddress


def validate(ip, port, local_ip):
    ip = str(ipaddress.IPv4Address(ip.strip()))
    if local_ip.strip():
        local_ip = str(ipaddress.IPv4Address(local_ip.strip()))
    else:
        local_ip = ''
    port = int(port)
    if not 1 <= port <= 65535:
        raise ValueError('Порт должен быть от 1 до 65535')
    return ip, port, local_ip

