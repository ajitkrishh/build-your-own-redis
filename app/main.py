import socket
import threading
import time
from typing import Any
from .util import decode_resp, encode_resp

_expired = object()


class RedisValue:
    def __init__(self, val: str, expiry_ms: str | int | None = None) -> None:
        self.value = val
        now_ms = time.monotonic_ns() // 1_000_000
        self.expiry = now_ms + int(expiry_ms) if expiry_ms is not None else None

    def __call__(self) -> Any:
        now_ms = time.monotonic_ns() // 1_000_000
        if self.expiry is not None and now_ms >= self.expiry:
            return _expired
        return self.value


data_dict: dict[str, RedisValue] = {}
lock = threading.Lock()


def handle_client(conn: socket.socket, addr: socket.AddressInfo) -> None:
    with conn:
        while True:
            raw = conn.recv(4096)
            if not raw:
                break

            commands_list = decode_resp(raw.decode("utf-8"))
            for args in commands_list:
                if not args:
                    continue

                cmd = args[0].lower()

                if cmd == "ping":
                    conn.sendall(b"+PONG\r\n")

                elif cmd == "echo" and len(args) > 1:
                    conn.sendall(encode_resp(args[1]))

                elif cmd == "get" and len(args) > 1:
                    key = args[1]
                    with lock:
                        entry = data_dict.get(key)
                        val = entry() if entry is not None else None
                        if val is _expired:
                            del data_dict[key]
                            val = None
                    conn.sendall(encode_resp(val))

                elif cmd == "set" and len(args) > 2:
                    key, val = args[1], args[2]
                    expiry_ms = None
                    if len(args) >= 5:
                        opt = args[3].lower()
                        if opt == "px":
                            expiry_ms = int(args[4])
                        elif opt == "ex":
                            expiry_ms = int(args[4]) * 1000

                    with lock:
                        data_dict[key] = RedisValue(val, expiry_ms)
                    conn.sendall(b"+OK\r\n")


def main() -> None:
    server_socket = socket.create_server(("localhost", 6379), reuse_port=True)
    while True:
        conn, addr = server_socket.accept()
        thread = threading.Thread(target=handle_client, args=(conn, addr), daemon=True)
        thread.start()


if __name__ == "__main__":
    main()