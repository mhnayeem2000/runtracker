from xml.sax.saxutils import escape


def build_gpx(title, segments_with_times):
    """segments_with_times: list of segments, each a list of (lat, lon, ele, iso_time)."""
    out = ['<?xml version="1.0" encoding="UTF-8"?>',
           '<gpx version="1.1" creator="RunTracker" xmlns="http://www.topografix.com/GPX/1/1">',
           f"<trk><name>{escape(title)}</name>"]
    for seg in segments_with_times:
        out.append("<trkseg>")
        for lat, lon, ele, t in seg:
            el = f"<ele>{ele:.1f}</ele>" if ele is not None else ""
            out.append(f'<trkpt lat="{lat:.6f}" lon="{lon:.6f}">{el}<time>{t}</time></trkpt>')
        out.append("</trkseg>")
    out.append("</trk></gpx>")
    return "\n".join(out)
