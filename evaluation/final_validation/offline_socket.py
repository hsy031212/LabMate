"""Connect two local loopbacks through a Unix socket without an IP route between them."""

import argparse
from pathlib import Path
import select
import socket
import socketserver


class Relay(socketserver.BaseRequestHandler):
    def handle(self):
        with socket.socket(*self.server.peer_family) as peer:
            peer.connect(self.server.peer_address)
            destinations = {self.request: peer, peer: self.request}
            while destinations:
                ready, _, _ = select.select(list(destinations), [], [], 180)
                if not ready:
                    return
                for source in ready:
                    target = destinations[source]
                    data = source.recv(65536)
                    if data:
                        target.sendall(data)
                    else:
                        target.shutdown(socket.SHUT_WR)
                        del destinations[source]


class LoopbackServer(socketserver.ThreadingTCPServer):
    allow_reuse_address = True


def serve(args):
    if args.side == "unix":
        server = socketserver.ThreadingUnixStreamServer(str(args.path), Relay)
        args.path.chmod(0o666)
        server.peer_family = (socket.AF_INET, socket.SOCK_STREAM)
        server.peer_address = ("127.0.0.1", args.port)
    else:
        server = LoopbackServer(("127.0.0.1", args.port), Relay)
        server.peer_family = (socket.AF_UNIX, socket.SOCK_STREAM)
        server.peer_address = str(args.path)
    with server:
        server.daemon_threads = True
        server.serve_forever()


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("side", choices=("unix", "tcp"))
    parser.add_argument("path", type=Path)
    parser.add_argument("port", type=int)
    serve(parser.parse_args())
