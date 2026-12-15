import { fmtDuration, fmtPace } from "./geo.js";
import { GPS_OPTIONS, Tracker } from "./engine.js?v=3";
import * as idb from "./idb.js";
import { createLiveMap } from "../maps/map.js?v=4";

const cfg = JSON.parse(document.getElementById("tracker-config").textContent);
const $ = (id) => document.getElementById(id);
const tracker = new Tracker(cfg.api, cfg.gpsMaxAccuracy);
let live = null, previewWatch = null;

const els = {
  time: $("t-time"), dist: $("t-dist"), pace: $("t-pace"), speed: $("t-speed"), avg: $("t-avg"), max: $("t-max"),
  calories: $("t-calories"), steps: $("t-steps"),
  gps: $("gps-badge"), gpsLabel: $("gps-badge").querySelector(".gps-status__label"),
  mapState: $("tracker-map-state"), mapStateLabel: $("tracker-map-state-label"),
  sync: $("sync-badge"), syncButton: $("btn-sync"), notice: $("notice"),
  setup: $("setup"), start: $("btn-start"), rowActive: $("row-active"), rowPaused: $("row-paused"), discard: $("btn-discard"),
};
let curSpeed = 0;

function notice(html, kind = "warning") {
  els.notice.className = `alert alert-${kind} small text-start mt-3`;
  els.notice.innerHTML = html;
}
function clearNotice() { els.notice.classList.add("d-none"); }

function setGpsStatus(state, label) {
  els.gps.className = `gps-status gps-status--${state}`;
  els.gps.dataset.state = state;
  els.gps.setAttribute("aria-label", label);
  els.gps.title = label;
  els.gpsLabel.textContent = label;
}

function renderStats() {
  const sec = tracker.elapsedSec, km = tracker.distance / 1000;
  const heightM = Number(cfg.heightCm) / 100;
  const weightKg = Number(cfg.weightKg);
  els.time.textContent = fmtDuration(sec);
  els.dist.textContent = km.toFixed(2);
  els.pace.textContent = km > 0.02 ? fmtPace(sec / km) : "--";
  els.avg.textContent = sec > 0 ? ((tracker.distance / sec) * 3.6).toFixed(1) : "0.0";
  els.max.textContent = (tracker.maxSpeed * 3.6).toFixed(1);
  els.speed.textContent = (curSpeed * 3.6).toFixed(1);
  els.calories.textContent = weightKg > 0 ? Math.round(km * weightKg) : "--";
  els.steps.textContent = heightM > 0 ? Math.round(tracker.distance / (heightM * 0.65)) : "--";
}

function renderState() {
  const s = tracker.state;
  const mapState = s === "recording" ? "active" : s === "paused" ? "paused" : "ready";
  els.mapState.dataset.state = mapState;
  els.mapStateLabel.textContent = mapState.toUpperCase();
  els.setup.classList.toggle("d-none", s !== "idle");
  els.start.classList.toggle("d-none", s !== "idle");
  els.rowActive.classList.toggle("d-none", s !== "recording");
  els.rowPaused.classList.toggle("d-none", s !== "paused");
  els.discard.classList.toggle("d-none", s !== "paused");
  renderStats();
}

function stopGPSPreview() {
  if (previewWatch !== null) {
    navigator.geolocation.clearWatch(previewWatch);
    previewWatch = null;
  }
}

function startGPSPreview() {
  if (tracker.state !== "idle" || !("geolocation" in navigator) || previewWatch !== null) return;
  try {
    previewWatch = navigator.geolocation.watchPosition(
      (position) => {
        if (tracker.state === "idle") {
          tracker.emit("fix", {
            lat: position.coords.latitude,
            lon: position.coords.longitude,
            accuracy: position.coords.accuracy,
            speed: position.coords.speed,
            heading: position.coords.heading,
          });
        }
      },
      (error) => tracker.emit("gpserror", { code: error.code, message: error.message }),
      GPS_OPTIONS
    );
  } catch {
    notice("GPS preview could not start. Check location access for this site and reload.", "danger");
  }
}

tracker.addEventListener("state", () => {
  renderState();
  if (tracker.state !== "idle") stopGPSPreview();
});
tracker.addEventListener("tick", renderStats);
tracker.addEventListener("fix", (e) => {
  const { lat, lon, accuracy, speed, heading } = e.detail;
  if (Number.isFinite(speed) && speed >= 0) curSpeed = speed;
  const usable = accuracy <= cfg.gpsMaxAccuracy;
  setGpsStatus(usable ? "ready" : "weak", usable ? "GPS ready" : "GPS weak");
  if (live && accuracy <= cfg.gpsMaxAccuracy) {
    live.setCurrent(lat, lon, { heading, speed, tracking: tracker.state === "recording" });
  }
  if (tracker.state !== "recording") curSpeed = 0;
});
tracker.addEventListener("point", (e) => { if (live) live.addPoint(e.detail.lat, e.detail.lon, e.detail.newSegment); });
tracker.addEventListener("badaccuracy", () => { /* ignored fix; badge already shows weak signal */ });
tracker.addEventListener("gap", (e) => notice(`<i class="bi bi-exclamation-triangle"></i> GPS paused for ${e.detail.seconds}s. Tracking restarted; distance during the gap was not counted.`));
tracker.addEventListener("gpserror", (e) => {
  setGpsStatus("error", "GPS unavailable");
  notice(e.detail.code === 1
    ? "Location permission was denied. Allow precise location access for this site in your browser and device settings."
    : e.detail.code === 2
      ? "Your device could not determine a location. Turn on Location Services and try outdoors."
      : e.detail.code === 3
        ? "Still waiting for a GPS fix. Keep the tracker open outdoors; low-accuracy points are not recorded."
        : `GPS problem: ${e.detail.message}`, "danger");
});
tracker.addEventListener("sync", (e) => {
  els.sync.textContent = e.detail.ok ? `Synced${e.detail.pending ? ` (${e.detail.pending} left)` : ""}` : `Offline · ${e.detail.pending} saved on device`;
  els.sync.className = `tracker-sync-badge ${e.detail.ok ? "tracker-sync-badge--ok" : "tracker-sync-badge--offline"}`;
});
tracker.addEventListener("queued", () => notice("<i class='bi bi-wifi-off'></i> You are offline. Your run is saved on this device and will finish automatically when you reconnect. Keep this page open if you can.", "info"));
tracker.addEventListener("finished", (e) => {
  window.showToast && window.showToast("Run saved!", "success");
  window.location.href = cfg.detailBase + e.detail.activity.id + "/";
});
tracker.addEventListener("restored", () => notice(tracker.state === "recording"
  ? "Run restored and GPS tracking restarted."
  : "Run restored. Tap <strong>Resume</strong> to continue or <strong>Finish</strong> to save it.", "info"));
tracker.addEventListener("orphan", (e) => {
  els.setup.classList.add("d-none"); els.start.classList.add("d-none");
  notice(`You have an unfinished run from another device or browser. <div class="mt-2 d-flex gap-2"><button class="btn btn-sm btn-primary" id="o-fin">Finish &amp; save it</button><button class="btn btn-sm btn-outline-danger" id="o-dis">Discard it</button></div>`, "warning");
  $("o-fin").onclick = () => tracker.finishRemote(e.detail.id).catch((err) => notice(err.message, "danger"));
  $("o-dis").onclick = async () => { await tracker.sync.api(`activities/${e.detail.id}/discard/`, "POST"); location.reload(); };
});

// Controls
$("run-vis").addEventListener("change", () => { $("run-group").disabled = $("run-vis").value !== "group"; });
els.start.addEventListener("click", async () => {
  clearNotice();
  const vis = $("run-vis").value, group = vis === "group" ? Number($("run-group").value) || null : null;
  if (vis === "group" && !group) return notice("Create or join a group first to share runs.", "warning");
  els.start.disabled = true;
  try {
    await tracker.start({ title: $("run-title").value.trim(), visibility: vis, group });
    if (live) live.reset();
  } catch (err) { notice(err.message, "danger"); }
  els.start.disabled = false;
});
$("btn-pause").addEventListener("click", () => tracker.pause());
$("btn-resume").addEventListener("click", () => { clearNotice(); tracker.resume(); });
$("btn-sync").addEventListener("click", async () => {
  els.syncButton.disabled = true;
  try { await tracker.syncNow(); }
  finally { els.syncButton.disabled = false; }
});
const finish = async () => { if (confirm("Finish and save this run?")) { els.rowActive.classList.add("d-none"); els.rowPaused.classList.add("d-none"); await tracker.finish(); } };
$("btn-finish").addEventListener("click", finish);
$("btn-finish2").addEventListener("click", finish);
els.discard.addEventListener("click", async () => { if (confirm("Discard this run? Its GPS data will be deleted.")) { await tracker.discard(); location.reload(); } });

window.addEventListener("beforeunload", (e) => { if (tracker.state === "recording") { e.preventDefault(); e.returnValue = ""; } });

(async function init() {
  live = await createLiveMap($("live-map"));
  renderState();
  const result = await tracker.restore(cfg.active);
  if (result === "none") startGPSPreview();
})();
