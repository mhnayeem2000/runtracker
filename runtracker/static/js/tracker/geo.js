// Mirrors apps/core/geo.py so live numbers match what the server computes.
export const CFG = { maxAccuracy: 20, maxSpeed: 12, minMove: 2, sampleMs: 2500, staleMs: 20000, flushMs: 10000, flushEvery: 20 };

export function haversine(aLat, aLon, bLat, bLon) {
  const R = 6371008.8, r = Math.PI / 180;
  const dphi = (bLat - aLat) * r, dl = (bLon - aLon) * r;
  const a = Math.sin(dphi / 2) ** 2 + Math.cos(aLat * r) * Math.cos(bLat * r) * Math.sin(dl / 2) ** 2;
  return 2 * R * Math.asin(Math.min(1, Math.sqrt(a)));
}

export function fmtDuration(totalSec) {
  const s = Math.max(0, Math.floor(totalSec));
  const h = Math.floor(s / 3600), m = Math.floor((s % 3600) / 60), sec = s % 60;
  const mm = String(m).padStart(h ? 2 : 1, "0"), ss = String(sec).padStart(2, "0");
  return h ? `${h}:${mm}:${ss}` : `${mm}:${ss}`;
}

export function fmtPace(secPerKm) {
  if (!isFinite(secPerKm) || secPerKm <= 0 || secPerKm > 3600) return "--";
  let m = Math.floor(secPerKm / 60), s = Math.round(secPerKm % 60);
  if (s === 60) { m += 1; s = 0; }
  return `${m}:${String(s).padStart(2, "0")}`;
}
