const DEFAULT_CENTER = [23.8103, 90.4125];
const ROUTE_COLOR = "#fc4c02";
const TILE_URL = "https://tile.openstreetmap.org/{z}/{x}/{y}.png";
const TILE_ATTRIBUTION = '&copy; <a href="https://www.openstreetmap.org/copyright">OpenStreetMap</a> contributors';

function placeholder(el, msg) {
  el.innerHTML = `<div class="map-placeholder"><div><i class="bi bi-map display-5"></i><p class="mt-2 mb-0">${msg}</p></div></div>`;
}

function createMap(el, zoom, options = {}) {
  const map = L.map(el, { rotateControl: false, ...options }).setView(DEFAULT_CENTER, zoom);
  L.tileLayer(TILE_URL, { attribution: TILE_ATTRIBUTION, maxZoom: 19 }).addTo(map);
  return map;
}

function distanceMeters(from, to) {
  const radians = Math.PI / 180;
  const lat1 = from[0] * radians, lat2 = to[0] * radians;
  const dLat = (to[0] - from[0]) * radians, dLon = (to[1] - from[1]) * radians;
  const a = Math.sin(dLat / 2) ** 2
    + Math.cos(lat1) * Math.cos(lat2) * Math.sin(dLon / 2) ** 2;
  return 6371008.8 * 2 * Math.atan2(Math.sqrt(a), Math.sqrt(1 - a));
}

function bearingBetween(from, to) {
  const radians = Math.PI / 180;
  const lat1 = from[0] * radians, lat2 = to[0] * radians;
  const dLon = (to[1] - from[1]) * radians;
  const y = Math.sin(dLon) * Math.cos(lat2);
  const x = Math.cos(lat1) * Math.sin(lat2) - Math.sin(lat1) * Math.cos(lat2) * Math.cos(dLon);
  return (Math.atan2(y, x) * 180 / Math.PI + 360) % 360;
}

function angularDifference(from, to) {
  return ((to - from + 540) % 360) - 180;
}

function pin(map, position, color, title) {
  return L.circleMarker(position, {
    radius: 7,
    color: "#fff",
    weight: 2,
    fillColor: color,
    fillOpacity: 1,
    title,
  }).addTo(map);
}

function decodePolyline(encoded) {
  const points = [];
  let index = 0, lat = 0, lng = 0;
  while (index < encoded.length) {
    let result = 0, shift = 0, byte;
    do {
      byte = encoded.charCodeAt(index++) - 63;
      result |= (byte & 0x1f) << shift;
      shift += 5;
    } while (byte >= 0x20 && index < encoded.length);
    lat += result & 1 ? ~(result >> 1) : result >> 1;

    result = 0;
    shift = 0;
    do {
      byte = encoded.charCodeAt(index++) - 63;
      result |= (byte & 0x1f) << shift;
      shift += 5;
    } while (byte >= 0x20 && index < encoded.length);
    lng += result & 1 ? ~(result >> 1) : result >> 1;
    points.push([lat / 1e5, lng / 1e5]);
  }
  return points;
}

export async function createLiveMap(el) {
  const map = createMap(el, 16);
  map.dragging.disable();
  const positionMarker = L.DomUtil.create("div", "live-position-marker", map.getContainer());
  positionMarker.setAttribute("aria-hidden", "true");
  let lines = [], line = null, startMarker = null, lastHeadingPosition = null;
  let currentHeading = null;
  let hasPosition = false;
  return {
    reset() {
      lines.forEach((item) => map.removeLayer(item));
      lines = [];
      line = null;
      if (startMarker) map.removeLayer(startMarker);
      startMarker = null;
      lastHeadingPosition = null;
      currentHeading = null;
      positionMarker.style.transform = "translate(-50%, -50%) rotate(0deg)";
      hasPosition = false;
    },
    setCurrent(lat, lng, { heading = null, speed = null, tracking = false } = {}) {
      const position = [lat, lng];
      if (tracking) {
        const reportedHeading = Number.isFinite(heading) && (speed == null || speed > 0.5)
          ? ((heading % 360) + 360) % 360
          : null;
        const moved = lastHeadingPosition && distanceMeters(lastHeadingPosition, position) >= 4;
        const nextHeading = reportedHeading ?? (moved ? bearingBetween(lastHeadingPosition, position) : null);
        if (nextHeading !== null) {
          if (currentHeading === null) currentHeading = nextHeading;
          else currentHeading += angularDifference(currentHeading, nextHeading);
          positionMarker.style.transform = `translate(-50%, -50%) rotate(${currentHeading}deg)`;
        }
        if (moved || !lastHeadingPosition) lastHeadingPosition = position;
      }
      if (!hasPosition) map.setView(position, map.getZoom(), { animate: false });
      else map.panTo(position, { animate: true, duration: 0.35 });
      hasPosition = true;
    },
    addPoint(lat, lng, newSegment) {
      const position = [lat, lng];
      if (!line || newSegment) {
        line = L.polyline([], { color: ROUTE_COLOR, weight: 6, opacity: 0.95 }).addTo(map);
        lines.push(line);
      }
      line.addLatLng(position);
      if (!startMarker) startMarker = pin(map, position, "#2e9e4f", "Start");
    },
  };
}

/** Draw static segments, start/finish markers, fit bounds. segments = [[[lat,lng],...],...] */
export async function drawRoute(el, segments, fastestPoint = null) {
  const map = createMap(el, 14);
  const bounds = L.latLngBounds([]);
  let first = null, last = null;
  segments.forEach((segment) => {
    if (!segment.length) return;
    const path = segment.map(([lat, lng]) => [lat, lng]);
    L.polyline(path, { color: ROUTE_COLOR, weight: 5, opacity: 0.95 }).addTo(map);
    path.forEach((position) => bounds.extend(position));
    first = first || path[0];
    last = path[path.length - 1];
  });
  if (!first) { placeholder(el, "No GPS route recorded for this activity."); return; }
  pin(map, first, "#2e9e4f", "Start");
  pin(map, last, "#d93025", "Finish");
  if (fastestPoint) {
    const peak = pin(map, [fastestPoint.lat, fastestPoint.lon], "#6f42c1", "Fastest point");
    peak.bindPopup(
      `<strong>Fastest point</strong><br>${(fastestPoint.speed_mps * 3.6).toFixed(1)} km/h<br>` +
      `${fastestPoint.lat.toFixed(5)}, ${fastestPoint.lon.toFixed(5)}<br>` +
      `${new Date(fastestPoint.recorded_at * 1000).toLocaleTimeString()}`
    );
  }
  if (bounds.getSouthWest().equals(bounds.getNorthEast())) map.setView(first, 16);
  else map.fitBounds(bounds, { padding: [48, 48] });
}

export async function drawOverview(el, routes, detailBase) {
  const map = createMap(el, 12);
  const bounds = L.latLngBounds([]);
  const palette = ["#fc4c02", "#1a73e8", "#2e9e4f", "#9334e6", "#d93025", "#f9ab00"];
  let any = false;
  routes.forEach((route, index) => {
    const path = decodePolyline(route.polyline);
    if (!path.length) return;
    any = true;
    L.polyline(path, { color: palette[index % palette.length], weight: 4, opacity: 0.85 })
      .addTo(map)
      .on("click", () => { window.location.href = `${detailBase}${route.id}/`; });
    path.forEach((position) => bounds.extend(position));
  });
  if (!any) { placeholder(el, "No saved routes yet. Finish a run to see it here."); return; }
  if (bounds.getSouthWest().equals(bounds.getNorthEast())) map.setView(bounds.getSouthWest(), 16);
  else map.fitBounds(bounds, { padding: [48, 48] });
}
