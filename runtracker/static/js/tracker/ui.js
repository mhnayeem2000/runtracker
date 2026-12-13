import { fmtDuration, fmtPace } from "./geo.js";
import { GPS_OPTIONS, Tracker } from "./engine.js";
import * as idb from "./idb.js";
import { createLiveMap } from "../maps/map.js";

const cfg = JSON.parse(document.getElementById("tracker-config").textContent);
const $ = (id) => document.getElementById(id);
const tracker = new Tracker(cfg.api, cfg.gpsMaxAccuracy);
let live = null, previewWatch = null;

const els = {
  time: $("t-time"), dist: $("t-dist"), pace: $("t-pace"), speed: $("t-speed"), avg: $("t-avg"), max: $("t-max"),
  acc: $("t-acc"), coords: $("t-coords"), gps: $("gps-badge"), gpsGuidance: $("gps-guidance"),
  sync: $("sync-badge"), notice: $("notice"),
  setup: $("setup"), start: $("btn-start"), rowActive: $("row-active"), rowPaused: $("row-paused"), discard: $("btn-discard"),
};
let curSpeed = 0;

function notice(html, kind = "warning") {
  els.notice.className = `alert alert-${kind} small text-start mt-3`;
  els.notice.innerHTML = html;
}
function clearNotice() { els.notice.classList.add("d-none"); }

function renderStats() {
  const sec = tracker.elapsedSec, km = tracker.distance / 1000;
  els.time.textContent = fmtDuration(sec);
  els.dist.textContent = km.toFixed(2);
  els.pace.textContent = km > 0.02 ? fmtPace(sec / km) : "--";
  els.avg.textContent = sec > 0 ? ((tracker.distance / sec) * 3.6).toFixed(1) : "0.0";
  els.max.textContent = (tracker.maxSpeed * 3.6).toFixed(1);
  els.speed.textContent = (curSpeed * 3.6).toFixed(1);
}

function renderState() {
  const s = tracker.state;
  els.setup.classList.toggle("d-none", s !== "idle");
  els.start.classList.toggle("d-none", s !== "idle");
  els.rowActive.classList.toggle("d-none", s !== "recording");
  els.rowPaused.classList.toggle("d-none", s !== "paused");
  els.discard.classList.toggle("d-none", s !== "paused");
  renderStats();
}

function formatAccuracy(accuracy) {
  return accuracy >= 1000 ? `${(accuracy / 1000).toFixed(1)} km` : `${Math.round(accuracy)} m`;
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
  const { lat, lon, accuracy, speed } = e.detail;
  els.acc.textContent = `±${formatAccuracy(accuracy)}`;
  els.coords.textContent = `Lat/Lng: ${lat.toFixed(5)}, ${lon.toFixed(5)}`;
  if (Number.isFinite(speed) && speed >= 0) curSpeed = speed;
  const quality = accuracy >= 1000 ? "approximate"
    : accuracy <= Math.min(5, cfg.gpsMaxAccuracy / 2) ? "excellent"
      : accuracy <= Math.min(10, cfg.gpsMaxAccuracy) ? "good"
        : accuracy <= cfg.gpsMaxAccuracy ? "fair"
          : accuracy <= cfg.gpsMaxAccuracy * 1.75 ? "weak" : "poor";
  const badge = quality === "excellent" || quality === "good" ? "success"
    : quality === "fair" || quality === "weak" ? "warning" : "danger";
  els.gps.className = `badge text-bg-${badge}`;
  els.gps.innerHTML = `<i class="bi bi-crosshair"></i> GPS: ${quality} (±${formatAccuracy(accuracy)})`;
  if (accuracy > cfg.gpsMaxAccuracy) {
    els.gpsGuidance.className = "gps-guidance mt-2";
    els.gpsGuidance.querySelector("span").textContent = accuracy >= 1000
      ? `Your device is reporting an approximate location (±${formatAccuracy(accuracy)}), likely from network location rather than GPS. Turn on Location Services and Precise Location for this site, move outdoors, and wait. Run points are saved only at ±${cfg.gpsMaxAccuracy} m or better.`
      : `GPS is not precise enough yet. Stay outdoors with this page open; run points are saved only at ±${cfg.gpsMaxAccuracy} m or better.`;
  } else {
    els.gpsGuidance.className = "gps-guidance gps-guidance-ready mt-2 d-none";
  }
  if (live && accuracy <= cfg.gpsMaxAccuracy) live.setCurrent(lat, lon);
  if (tracker.state !== "recording") curSpeed = 0;
});
tracker.addEventListener("point", (e) => { if (live) live.addPoint(e.detail.lat, e.detail.lon, e.detail.newSegment); });
tracker.addEventListener("badaccuracy", () => { /* ignored fix; badge already shows weak signal */ });
tracker.addEventListener("gap", (e) => notice(`<i class="bi bi-exclamation-triangle"></i> No GPS update for ${e.detail.seconds}s. The browser may have throttled tracking because the page was in the background. Keep this tab visible. Distance during the gap is not counted.`));
tracker.addEventListener("gpserror", (e) => notice(e.detail.code === 1
  ? "Location permission was denied. Allow precise location access for this site in your browser and device settings."
  : e.detail.code === 2
    ? "Your device could not determine a location. Turn on Location Services and try outdoors."
    : e.detail.code === 3
      ? "Still waiting for a GPS fix. Keep the tracker open outdoors; low-accuracy points are not recorded."
      : `GPS problem: ${e.detail.message}`, "danger"));
tracker.addEventListener("sync", (e) => {
  els.sync.textContent = e.detail.ok ? `Synced${e.detail.pending ? ` (${e.detail.pending} left)` : ""}` : `Offline · ${e.detail.pending} saved on device`;
  els.sync.className = `badge ${e.detail.ok ? "text-bg-light text-muted" : "text-bg-warning"}`;
});
tracker.addEventListener("queued", () => notice("<i class='bi bi-wifi-off'></i> You are offline. Your run is saved on this device and will finish automatically when you reconnect. Keep this page open if you can.", "info"));
tracker.addEventListener("finished", (e) => {
  window.showToast && window.showToast("Run saved!", "success");
  window.location.href = cfg.detailBase + e.detail.activity.id + "/";
});
tracker.addEventListener("restored", () => notice("We restored your unfinished run. Tap <strong>Resume</strong> to continue (the time while the page was closed is not counted), or <strong>Finish</strong> to save it.", "info"));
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
