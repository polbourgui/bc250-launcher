"""Lecture des fichiers PARAM.SFO (PS4 : sce_sys/param.sfo, PS3 : PARAM.SFO) : titre, identifiant, catégorie."""
import struct


def parse_sfo(data):
    """{clé: valeur} d'un PARAM.SFO ; {} si le fichier n'en est pas un."""
    if len(data) < 20 or data[:4] != b"\x00PSF":
        return {}
    try:
        keys_at, data_at, count = struct.unpack_from("<III", data, 8)
        out = {}
        for i in range(count):
            k_off, fmt, length, _max, d_off = struct.unpack_from("<HHIII", data, 20 + i * 16)
            end = data.index(b"\x00", keys_at + k_off)
            key = data[keys_at + k_off:end].decode("ascii", "replace")
            raw = data[data_at + d_off:data_at + d_off + length]
            if fmt == 0x0404:
                out[key] = struct.unpack_from("<I", raw)[0] if len(raw) >= 4 else 0
            else:
                out[key] = raw.split(b"\x00", 1)[0].decode("utf-8", "replace")
        return out
    except (struct.error, ValueError):
        return {}


def read_sfo(path):
    try:
        with open(path, "rb") as f:
            return parse_sfo(f.read(1 << 16))
    except OSError:
        return {}


def build_sfo(values):
    """Fabrique un PARAM.SFO (tests) : {clé: str | int}."""
    keys, data, entries = b"", b"", []
    for k, v in values.items():
        k_off = len(keys)
        keys += k.encode() + b"\x00"
        if isinstance(v, int):
            raw, fmt = struct.pack("<I", v), 0x0404
        else:
            raw, fmt = v.encode() + b"\x00", 0x0204
        size = (len(raw) + 3) // 4 * 4
        entries.append(struct.pack("<HHIII", k_off, fmt, len(raw), size, len(data)))
        data += raw.ljust(size, b"\x00")
    keys = keys.ljust((len(keys) + 3) // 4 * 4, b"\x00")
    keys_at = 20 + 16 * len(entries)
    return (b"\x00PSF" + struct.pack("<IIII", 0x101, keys_at, keys_at + len(keys), len(entries))
            + b"".join(entries) + keys + data)
