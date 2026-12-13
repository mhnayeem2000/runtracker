"""Google encoded polyline algorithm (precision 5)."""


def _enc(value: int) -> str:
    value = ~(value << 1) if value < 0 else (value << 1)
    out = ""
    while value >= 0x20:
        out += chr((0x20 | (value & 0x1F)) + 63)
        value >>= 5
    return out + chr(value + 63)


def encode(coords, max_points: int = 1000) -> str:
    coords = list(coords)
    if len(coords) > max_points:
        step = len(coords) / max_points
        coords = [coords[int(i * step)] for i in range(max_points - 1)] + [coords[-1]]
    plat = plon = 0
    out = []
    for lat, lon in coords:
        ilat, ilon = round(lat * 1e5), round(lon * 1e5)
        out.append(_enc(ilat - plat))
        out.append(_enc(ilon - plon))
        plat, plon = ilat, ilon
    return "".join(out)


def decode(s: str):
    coords, i, lat, lon = [], 0, 0, 0
    while i < len(s):
        for which in (0, 1):
            shift = result = 0
            while True:
                b = ord(s[i]) - 63
                i += 1
                result |= (b & 0x1F) << shift
                shift += 5
                if b < 0x20:
                    break
            delta = ~(result >> 1) if result & 1 else result >> 1
            if which == 0:
                lat += delta
            else:
                lon += delta
        coords.append((lat / 1e5, lon / 1e5))
    return coords
