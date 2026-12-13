import { drawRoute } from "./map.js";

const el = document.getElementById("route-map");
(async () => {
  try {
    const r = await fetch(el.dataset.routeUrl, { credentials: "same-origin" });
    if (!r.ok) throw new Error("route");
    const data = await r.json();
    await drawRoute(el, data.segments);
  } catch (e) {
    el.innerHTML = '<div class="map-placeholder">Could not load the route.</div>';
  }
})();
