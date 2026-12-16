import socket
import threading
import time
from argparse import ArgumentParser, Namespace
from typing import Any
from pathlib import Path

from .rdb import load_rdb
from .util import decode_resp, encode_resp_array, encode_resp_bulk
from .helper_class import AOF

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


class MiniRedisServer:

    def __init__(self, config:Namespace) -> None:
        self._server = socket.create_server((config.host, config.port), reuse_port=True)
        self._data_dict: dict[str, RedisValue|list[Any]] = {}
        self._dir = config.dir
        self._dbfilename = config.dbfilename
        self._lock = threading.Lock()
        self.aof_config = AOF(config)

    def start(self):
        file = load_rdb(self._dir + f"/{self._dbfilename}")
        # check for AOF file, if present and AOF is enabled; rewrite on redis
        if self.aof_config._is_enabled:
           aof_dir = self.aof_config._dir
           if aof_dir.exists():
               self.load_from_aof(self.aof_config)

        # adb takes precedence over aof
        data_from_rdb = {k: RedisValue(v[0],v[1]) for k,v in file.items()}
        self._data_dict.update(data_from_rdb)
        while True:
            conn, addr = self._server.accept()
            thread = threading.Thread(target=self.handle_client, args=(conn, addr), daemon=True)
            thread.start()

    def load_from_aof(self, aof_config):
        file = aof_config.get_file_from_manifest()
        with open(file, "rb") as f:
            commands = decode_resp( f.read().decode("utf-8"))
            for cmd in commands:
                self.set_value(cmd)

    def set_value(self, vals):
        print(vals)
        key, val = vals[1], vals[2]
        expiry_ms = None
        if len(vals) >= 5:
            opt = vals[3].lower()
            if opt == "px":
                expiry_ms = int(vals[4])
            elif opt == "ex":
                expiry_ms = int(vals[4]) * 1000

        with self._lock:
            self._data_dict[key] = RedisValue(val, expiry_ms)


    def handle_client(self, conn: socket.socket, addr: socket.AddressInfo) -> None:
        with conn:
            while True:
                raw = conn.recv(4096)
                if not raw:
                    break

                commands_list = decode_resp(raw.decode("utf-8"))
                # print(commands_list)
                # print(self._data_dict)
                for args in commands_list:
                    if not args:
                        continue

                    cmd = args[0].lower()

                    if cmd == "ping":
                        conn.sendall(b"+PONG\r\n")

                    elif cmd == "echo" and len(args) > 1:
                        conn.sendall(encode_resp_bulk(args[1]))

                    elif cmd == "rpush":
                        list_name, vals = args[1], args[2:]
                        list_val = self._data_dict.get(list_name)
                        if list_val and isinstance(list_val, list):
                            with self._lock:
                                self._data_dict[list_name].extend(vals)
                        else:
                            with self._lock:
                                self._data_dict[list_name] = vals
                        conn.sendall(encode_resp_bulk(len(self._data_dict[list_name])))

                    elif cmd == "get" and len(args) > 1:
                        key = args[1]
                        entry = self._data_dict.get(key)
                        val = entry() if entry is not None else None
                        # check in rdb
                        with self._lock:
                            if val is _expired:
                                del self._data_dict[key]
                                val = None
                        conn.sendall(encode_resp_bulk(val))

                    elif cmd == "set" and len(args) > 2:
                        self.set_value(args)
                        self.aof_config.append_cmd(encode_resp_array(commands_list[0]))
                        conn.sendall(b"+OK\r\n")

                    elif cmd == "config":
                        arg1, arg2 = args[1].lower(), args[2]
                        if arg1 == "get":
                            match arg2:
                                case "dir":
                                    conn.sendall(encode_resp_array([arg2, self._dir]))
                                case "appendonly":
                                    conn.sendall(encode_resp_array([arg2, self.aof_config._is_enabled]))
                                case "appenddirname":
                                    conn.sendall(encode_resp_array([arg2, self.aof_config._dir.name]))
                                case "appendfilename":
                                    conn.sendall(encode_resp_array([arg2, self.aof_config._file_name]))
                                case "appendfsync":
                                    conn.sendall(encode_resp_array([arg2, self.aof_config._sync_freq]))

                    elif cmd == "keys":
                        pattern = args[1]
                        if pattern == "*":
                            conn.sendall(encode_resp_array(self._data_dict.keys()))

def main() -> None:
    parser = ArgumentParser(description="Process Redis's config settings.")
    parser.add_argument("--host", default="localhost")
    parser.add_argument("--port", type=int, default=6379)
    parser.add_argument("--dir", default=str(Path.cwd()), help="the path to the directory where the RDB file is stored")
    parser.add_argument("--dbfilename", default="myredis", help="the name of the RDB file")

    # AOF config flags
    parser.add_argument("--appendonly", default="no", help="the name of the RDB file")
    parser.add_argument("--appenddirname", default="appendonlydir", help="the name of the RDB file")
    parser.add_argument("--appendfilename", default="appendonly.aof", help="the name of the RDB file")
    parser.add_argument("--appendfsync", default="everysec", help="the name of the RDB file")


    config = parser.parse_args()
    my_redis = MiniRedisServer(config)
    my_redis.start()

if __name__ == "__main__":
    main()
