def decode_resp(data: str) -> list[list[str]]:
    """
    Parses one or more RESP arrays in a single buffer into a list of commands.
    Example: '*2\r\n$4\r\nECHO\r\n$3\r\nhey\r\n' -> [['ECHO', 'hey']]
    """
    if not data:
        return []

    lines = data.split("\r\n")
    commands: list[list[str]] = []
    i = 0

    while i < len(lines):
        line = lines[i]
        if not line:
            i += 1
            continue

        if line.startswith("*"):
            num_args = int(line[1:])
            i += 1
            args: list[str] = []
            for _ in range(num_args):
                if i + 1 < len(lines) and lines[i].startswith("$"):
                    args.append(lines[i + 1])
                    i += 2
                else:
                    break
            commands.append(args)
        else:
            i += 1

    return commands


def encode_resp_bulk(data: str | None) -> bytes:
    if data is not None:
        return f"${len(data)}\r\n{data}\r\n".encode("utf-8")
    return b"$-1\r\n"

def encode_resp_array(data: list[bytes | None] | None) -> bytes:
    if data is None:
        return b"*-1\r\n"

    header = f"*{len(data)}\r\n".encode("ascii")
    body = b"".join(encode_resp_bulk(val) for val in data)
    return header + body
