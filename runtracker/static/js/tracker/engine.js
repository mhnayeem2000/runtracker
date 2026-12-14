import { CFG, haversine } from "./geo.js";
import * as idb from "./idb.js";
import { Syncer } from "./sync.js";

const SESSION_KEY = "session";
export const GPS_OPTIONS = Object.freeze({ enableHighAccuracy: true, maximumAge: 0, timeout: 60000 });

/** Browser GPS engine. Emits: state, tick, fix, point, badaccuracy, gap, gpserror, sync, finished, queued, restored, orphan */
export class Tracker extends EventTarget {
  constructor(apiBase, maxAccuracy = CFG.maxAccuracy) {
    super();
    this.sync = new Syncer(apiBase);
    this.maxAccuracy = maxAccuracy;
    this.state = "idle"; // idle | recording | paused | finishing
    this._reset();
    this._timers = [];
    window.addEventListener("online", () => this._onOnline());
    document.addEventListener("visibilitychange", () => this._onVisibility());
  }

  _reset() {
    this.activityId = null; this.seq = 0; this.segment = 0;
    this.distance = 0; this.maxSpeed = 0; this.activeMs = 0; this.lastTick = null;
    this.lastAccepted = null; this.lastStoredAt = 0; this.lastFixAt = 0;
    this.watchId = null; this.sinceFlush = 0; this.gapWarned = false; this.wakeLock = null;
    this.pendingFinish = false; this._retry = 2000;
  }

  emit(type, detail) { this.dispatchEvent(new CustomEvent(type, { detail })); }
  get elapsedSec() { return (this.activeMs + (this.state === "recording" && this.lastTick ? performance.now() - this.lastTick : 0)) / 1000; }

  async _persist() {
    if (!this.activityId) return;
    await idb.setMeta(SESSION_KEY, {
      activityId: this.activityId, seq: this.seq, segment: this.segment, distance: this.distance,
      maxSpeed: this.maxSpeed,
      activeMs: this.state === "recording" && this.lastTick
        ? this.activeMs + performance.now() - this.lastTick
        : this.activeMs,
      state: this.state, pendingFinish: this.pendingFinish,
    });
  }

  _setState(s) { this.state = s; this.emit("state", { state: s }); }

  async start({ title, visibility, group }) {
    if (!("geolocation" in navigator)) throw new Error("This browser does not support GPS.");
    const r = await this.sync.api("activities/", "POST", { title: title || "Run", visibility, group: group || null });
    const data = await r.json().catch(() => ({}));
    if (!r.ok) throw new Error(firstError(data) || "Could not start the run (are you online?).");
    this._reset();
    this.activityId = data.id;
    this.lastTick = performance.now();
    this._setState("recording");
    await this._persist();
    this._beginWatch(); this._startTimers(); this._requestWakeLock();
  }

  _beginWatch() {
    this._endWatch();
    this.watchId = navigator.geolocation.watchPosition(
      (p) => this._onPosition(p),
      (e) => this.emit("gpserror", { code: e.code, message: e.message }),
      GPS_OPTIONS
    );
  }
  _endWatch() { if (this.watchId !== null) { navigator.geolocation.clearWatch(this.watchId); this.watchId = null; } }

  _startTimers() {
    this._stopTimers();
    this._timers.push(setInterval(() => {
      this.emit("tick", {});
      if (this.state === "recording" && this.lastFixAt && Date.now() - this.lastFixAt > CFG.staleMs && !this.gapWarned) {
        this.gapWarned = true; this.emit("gap", { seconds: Math.round((Date.now() - this.lastFixAt) / 1000) });
      }
    }, 1000));
    this._timers.push(setInterval(() => this._flush(), CFG.flushMs));
  }
  _stopTimers() { this._timers.forEach(clearInterval); this._timers = []; }

  _onPosition(pos) {
    const c = pos.coords;
    this.lastFixAt = Date.now(); this.gapWarned = false;
    this.emit("fix", {
      lat: c.latitude, lon: c.longitude, accuracy: c.accuracy, speed: c.speed, heading: c.heading,
    });
    if (this.state !== "recording") return;
    if (c.accuracy > this.maxAccuracy) { this.emit("badaccuracy", { accuracy: c.accuracy }); return; }
    const t = pos.timestamp;
    if (this.lastStoredAt && t - this.lastStoredAt < CFG.sampleMs) return;
    const cur = { lat: c.latitude, lon: c.longitude, t, seg: this.segment };
    const prev = this.lastAccepted;
    if (prev && prev.seg === cur.seg) {
      const dt = (cur.t - prev.t) / 1000;
      if (dt <= 0) return;
      const d = haversine(prev.lat, prev.lon, cur.lat, cur.lon), v = d / dt;
      if (v > CFG.maxSpeed) return;   // implausible GPS jump
      if (d < CFG.minMove) return;    // standing-still drift
      this.distance += d;
      if (v > this.maxSpeed) this.maxSpeed = v;
    }
    this.lastAccepted = cur; this.lastStoredAt = t;
    const point = {
      activityId: this.activityId, seq: this.seq++, segment: this.segment,
      latitude: c.latitude, longitude: c.longitude,
      altitude: Number.isFinite(c.altitude) && Math.abs(c.altitude) < 9000 ? c.altitude : null,
      speed: Number.isFinite(c.speed) && c.speed >= 0 ? c.speed : null,
      accuracy: c.accuracy, recorded_at: new Date(t).toISOString(),
    };
    idb.addPoint(point).then(() => this._persist());
    this.emit("point", { lat: c.latitude, lon: c.longitude, newSegment: !prev || prev.seg !== cur.seg });
    if (++this.sinceFlush >= CFG.flushEvery) this._flush();
  }

  async _flush() {
    if (!this.activityId) return true;
    this.sinceFlush = 0;
    const ok = await this.sync.flush(this.activityId);
    this.emit("sync", { ok, pending: await idb.count(this.activityId), error: ok ? null : this.sync.lastError });
    return ok;
  }

  async syncNow() {
    if (this.state === "finishing") return this._finalize();
    return this._flush();
  }

  pause() {
    if (this.state !== "recording") return;
    this.activeMs += performance.now() - this.lastTick; this.lastTick = null;
    this._endWatch(); this._setState("paused"); this._persist();
    this.sync.api(`activities/${this.activityId}/pause/`, "POST").catch(() => {});
    this._flush();
  }

  resume() {
    if (this.state !== "paused") return;
    this.segment += 1; this.lastAccepted = null; this.lastStoredAt = 0;  // new segment: never count the gap
    this.lastTick = performance.now(); this.lastFixAt = 0; this.gapWarned = false;
    this._setState("recording"); this._persist();
    this._beginWatch(); this._startTimers(); this._requestWakeLock();
    this.sync.api(`activities/${this.activityId}/resume/`, "POST").catch(() => {});
  }

  async finish() {
    if (this.state !== "recording" && this.state !== "paused") return null;
    if (this.state === "recording") this.activeMs += performance.now() - this.lastTick;
    this.lastTick = null; this._endWatch(); this._releaseWakeLock();
    this.pendingFinish = true; this._setState("finishing"); await this._persist();
    return this._finalize();
  }

  async _finalize() {
    const id = this.activityId;
    if (!id) return null;
    const ok = await this._flush();
    if (ok) {
      try {
        const r = await this.sync.api(`activities/${id}/finish/`, "POST");
        if (r.ok) {
          const activity = await r.json();
          await idb.clearActivity(id); await idb.delMeta(SESSION_KEY);
          this._stopTimers(); this._setState("idle");
          this.emit("finished", { activity });
          return activity;
        }
      } catch (e) { /* fall through to retry */ }
    }
    this.emit("queued", { error: this.sync.lastError });
    clearTimeout(this._retryTimer);
    this._retryTimer = setTimeout(() => this._finalize(), this._retry);
    this._retry = Math.min(this._retry * 2, 60000);
    return null;
  }

  async discard() {
    const id = this.activityId;
    this._endWatch(); this._stopTimers(); this._releaseWakeLock();
    if (id) {
      try { await this.sync.api(`activities/${id}/discard/`, "POST"); } catch (e) { /* ignore */ }
      await idb.clearActivity(id); await idb.delMeta(SESSION_KEY);
    }
    this._reset(); this._setState("idle");
  }

  /** Called on page load. serverActive = {id, status} | null */
  async restore(serverActive) {
    const s = await idb.getMeta(SESSION_KEY);
    if (!serverActive) {
      if (s) { // server has no open run: just push leftover points (late sync allowed) then clean up
        const ok = await this.sync.flush(s.activityId);
        if (ok) { await idb.clearActivity(s.activityId); await idb.delMeta(SESSION_KEY); }
      }
      return "none";
    }
    if (s && s.activityId === serverActive.id) {
      Object.assign(this, {
        activityId: s.activityId, seq: s.seq, segment: s.segment, distance: s.distance,
        maxSpeed: s.maxSpeed, activeMs: s.activeMs, pendingFinish: !!s.pendingFinish,
      });
      this._startTimers();
      if (this.pendingFinish) { this._setState("finishing"); this._finalize(); return "finishing"; }
      if (serverActive.status === "recording") {
        this.segment = Math.max(this.segment, Number(serverActive.current_segment) || 0) + 1;
        this.lastAccepted = null; this.lastStoredAt = 0;
        this.lastTick = performance.now();
        this._setState("recording");
        await this._persist();
        this._beginWatch(); this._requestWakeLock();
      } else {
        this.lastTick = null;
        this._setState("paused");
      }
      this.emit("restored", {});
      this._flush();
      return this.state;
    }
    this.activityId = serverActive.id;
    this.emit("orphan", { id: serverActive.id });
    return "orphan";
  }

  async finishRemote(id) {   // finish a run that was started elsewhere (server computes from stored points)
    const r = await this.sync.api(`activities/${id}/finish/`, "POST");
    if (!r.ok) throw new Error("Could not finish the run.");
    const activity = await r.json();
    this.emit("finished", { activity });
  }

  _onOnline() {
    if (this.state === "finishing") { clearTimeout(this._retryTimer); this._finalize(); } else if (this.activityId) this._flush();
  }
  _onVisibility() {
    if (document.visibilityState === "hidden") {
      this._releaseWakeLock();
      return;
    }
    if (document.visibilityState === "visible" && this.state === "recording") {
      const gap = this.lastFixAt && Date.now() - this.lastFixAt > CFG.staleMs;
      if (gap) {
        this.segment += 1;
        this.lastAccepted = null;
        this.lastStoredAt = 0;
        this.gapWarned = true;
        this._persist();
      }
      this._beginWatch();
      this._startTimers();
      this._requestWakeLock();
      if (gap) this.emit("gap", { seconds: Math.round((Date.now() - this.lastFixAt) / 1000) });
    }
  }
  async _requestWakeLock() {
    try { if ("wakeLock" in navigator) this.wakeLock = await navigator.wakeLock.request("screen"); } catch (e) { /* not available */ }
  }
  _releaseWakeLock() { try { if (this.wakeLock) this.wakeLock.release(); } catch (e) { /* ignore */ } this.wakeLock = null; }
}

function firstError(data) {
  if (!data) return "";
  if (typeof data === "string") return data;
  if (Array.isArray(data)) return data.join(" ");
  if (data.detail) return data.detail;
  return Object.values(data).flat().join(" ");
}
