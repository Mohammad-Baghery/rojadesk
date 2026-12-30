#!/usr/bin/env python3
"""Checks from outside that the ID server and relay can be reached.

    python3 probe.py rd.example.com
"""
import socket
import sys

# RendezvousMessage { register_peer (6): RegisterPeer { id (1): "probe-test" } }
REGISTER_PEER = b"\x32\x0c\x0a\x0aprobe-test"
REGISTER_PEER_RESPONSE = 0x3A  # field 7


def tcp(host, port):
    try:
        with socket.create_connection((host, port), 6):
            return True
    except OSError:
        return False


def udp(host, port):
    with socket.socket(socket.AF_INET, socket.SOCK_DGRAM) as sock:
        sock.settimeout(4)
        for _ in range(3):
            try:
                sock.sendto(REGISTER_PEER, (host, port))
                return sock.recv(2048)[:1] == bytes([REGISTER_PEER_RESPONSE])
            except OSError:
                continue
    return False


def main():
    if len(sys.argv) != 2:
        sys.exit(__doc__)
    host = sys.argv[1]
    results = [(f"tcp {port}", tcp(host, port)) for port in (21115, 21116, 21117)]
    results.append(("udp 21116", udp(host, 21116)))
    for name, ok in results:
        print(f"{name}: {'ok' if ok else 'NOT REACHABLE'}")
    sys.exit(0 if all(ok for _, ok in results) else 1)


if __name__ == "__main__":
    main()
