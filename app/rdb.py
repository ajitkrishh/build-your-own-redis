# AI assisted
import io
import os
import struct
import time

def read_length(f: io.BytesIO):
    first = f.read(1)[0]
    enc_type = (first & 0xC0) >> 6

    if enc_type == 0:  # 00: 6-bit length
        return first & 0x3F, False
    elif enc_type == 1:  # 01: 14-bit length
        second = f.read(1)[0]
        return ((first & 0x3F) << 8) | second, False
    elif enc_type == 2:  # 10: 32-bit length (big-endian)
        return struct.unpack(">I", f.read(4))[0], False
    else:  # 11: Special string encoding
        return first & 0x3F, True

def read_string(f: io.BytesIO) -> str:
    length, is_encoded = read_length(f)
    if not is_encoded:
        return f.read(length).decode("utf-8")
    if length == 0:  # 8-bit int
        return str(struct.unpack("<b", f.read(1))[0])
    elif length == 1:  # 16-bit int
        return str(struct.unpack("<h", f.read(2))[0])
    elif length == 2:  # 32-bit int
        return str(struct.unpack("<i", f.read(4))[0])
    raise ValueError(f"Unsupported special encoding: {length}")

def load_rdb(filepath: str) -> dict:
    store = {}  # key -> (value, expiry_ms or None)
    if not os.path.exists(filepath):
        return store

    with open(filepath, "rb") as raw_file:
        f = io.BytesIO(raw_file.read())

    header = f.read(9)
    if not header.startswith(b"REDIS"):
        return store

    expiry_ms = None
    while True:
        byte = f.read(1)
        if not byte:
            break
        opcode = byte[0]

        if opcode == 0xFF:  # EOF
            break
        elif opcode == 0xFA:  # Metadata
            read_string(f)
            read_string(f)
        elif opcode == 0xFE:  # Select DB
            read_length(f)
        elif opcode == 0xFB:  # Resize DB
            read_length(f)
            read_length(f)
        elif opcode == 0xFC:  # Expiry in ms (8-byte unsigned little-endian)
            expiry_ms = struct.unpack("<Q", f.read(8))[0]
        elif opcode == 0xFD:  # Expiry in seconds (4-byte unsigned little-endian)
            expiry_ms = struct.unpack("<I", f.read(4))[0] * 1000
        elif opcode == 0x00:  # String value type
            key = read_string(f)
            val = read_string(f)
            # Only store if not already expired
            if expiry_ms is None or expiry_ms > int(time.time() * 1000):
                store[key] = (val, expiry_ms)
            expiry_ms = None  # Reset expiry for the next key

    return store
