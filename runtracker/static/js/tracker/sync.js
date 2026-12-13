import * as idb from "./idb.js";

function csrfToken() {
  const m = document.cookie.match(/(?:^|;\s*)csrftoken=([^;]+)/);
  return m ? decodeURIComponent(m[1]) : "";
}

export class Syncer {
  constructor(apiBase) { this.apiBase = apiBase; this._flushing = null; this.lastError = null; }

  api(path, method = "GET", body) {
    return fetch(this.apiBase + path, {
      method, credentials: "same-origin",
      headers: { "Content-Type": "application/json", "X-CSRFToken": csrfToken() },
      body: body === undefined ? undefined : JSON.stringify(body),
    });
  }

  /** Upload buffered points in batches. Resolves true when the buffer is empty,
   *  false if offline / server error / session expired (points stay buffered). */
  flush(activityId) {
    if (this._flushing) return this._flushing;
    this._flushing = (async () => {
      try {
        for (;;) {
          const rows = await idb.pending(activityId, 200);
          if (!rows.length) return true;
          const points = rows.map(({ activityId: _a, ...rest }) => rest);
          const r = await this.api(`activities/${activityId}/points/`, "POST", { points });
          if (r.ok) {
            const data = await r.json();
            await idb.remove(activityId, data.acked);
          } else if (r.status === 400) {
            // Poison batch (server rejects the data permanently): drop it so sync is not blocked forever.
            this.lastError = "Some GPS points were rejected by the server and discarded.";
            await idb.remove(activityId, rows.map((x) => x.seq));
          } else {
            this.lastError = r.status === 401 || r.status === 403 ? "Session expired. Please log in again." : "Server error, will retry.";
            return false;
          }
        }
      } catch (e) {
        this.lastError = "Offline. Points are saved on this device.";
        return false;
      } finally {
        this._flushing = null;
      }
    })();
    return this._flushing;
  }
}
