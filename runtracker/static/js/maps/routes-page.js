import { drawOverview } from "./map.js";

const el = document.getElementById("routes-map");
(async () => {
  try {
    const r = await fetch(el.dataset.routesUrl, { credentials: "same-origin" });
    if (!r.ok) throw new Error("routes");
    await drawOverview(el, await r.json(), el.dataset.detailBase);
  } catch (e) {
    el.innerHTML = '<div class="map-placeholder">Could not load routes.</div>';
  }
})();
