// IndexedDB buffer for GPS points + session metadata. Falls back to memory
// (private browsing / blocked storage) so tracking still works, just without crash-safety.
const DB_NAME = "runtracker", DB_VERSION = 1;
let dbPromise = null;
const mem = { points: new Map(), meta: new Map() };
let useMem = !("indexedDB" in window);

function open() {
  if (useMem) return Promise.reject(new Error("mem"));
  if (!dbPromise) {
    dbPromise = new Promise((resolve, reject) => {
      let req;
      try { req = indexedDB.open(DB_NAME, DB_VERSION); } catch (e) { reject(e); return; }
      req.onupgradeneeded = () => {
        const d = req.result;
        d.createObjectStore("points", { keyPath: ["activityId", "seq"] });
        d.createObjectStore("meta", { keyPath: "key" });
      };
      req.onsuccess = () => resolve(req.result);
      req.onerror = () => reject(req.error);
    }).catch((e) => { useMem = true; throw e; });
  }
  return dbPromise;
}

function run(store, mode, fn) {
  return open().then((db) => new Promise((resolve, reject) => {
    const t = db.transaction(store, mode);
    let req;
    try { req = fn(t.objectStore(store)); } catch (e) { reject(e); return; }
    t.oncomplete = () => resolve(req ? req.result : undefined);
    t.onerror = t.onabort = () => reject(t.error);
  }));
}

const range = (id) => IDBKeyRange.bound([id, 0], [id, Number.MAX_SAFE_INTEGER]);

export async function addPoint(p) {
  try { await run("points", "readwrite", (s) => s.put(p)); }
  catch (e) { mem.points.set(`${p.activityId}:${p.seq}`, p); }
}

export async function pending(activityId, limit = 200) {
  let rows = [];
  try { rows = await run("points", "readonly", (s) => s.getAll(range(activityId), limit)); } catch (e) { /* memory below */ }
  if (useMem || mem.points.size) {
    for (const [k, v] of mem.points) if (v.activityId === activityId) rows.push(v);
    rows.sort((a, b) => a.seq - b.seq);
  }
  return rows.slice(0, limit);
}

export async function remove(activityId, seqs) {
  for (const s of seqs) mem.points.delete(`${activityId}:${s}`);
  try {
    const db = await open();
    await new Promise((resolve, reject) => {
      const t = db.transaction("points", "readwrite");
      const st = t.objectStore("points");
      seqs.forEach((s) => st.delete([activityId, s]));
      t.oncomplete = resolve; t.onerror = t.onabort = () => reject(t.error);
    });
  } catch (e) { /* ignore */ }
}

export async function count(activityId) {
  let n = 0;
  try { n = await run("points", "readonly", (s) => s.count(range(activityId))); } catch (e) { /* ignore */ }
  for (const v of mem.points.values()) if (v.activityId === activityId) n++;
  return n;
}

export async function clearActivity(activityId) {
  for (const [k, v] of [...mem.points]) if (v.activityId === activityId) mem.points.delete(k);
  try { await run("points", "readwrite", (s) => s.delete(range(activityId))); } catch (e) { /* ignore */ }
}

export async function getMeta(key) {
  try { const r = await run("meta", "readonly", (s) => s.get(key)); return r ? r.value : null; }
  catch (e) { return mem.meta.has(key) ? mem.meta.get(key) : null; }
}
export async function setMeta(key, value) {
  try { await run("meta", "readwrite", (s) => s.put({ key, value })); } catch (e) { mem.meta.set(key, value); }
}
export async function delMeta(key) {
  mem.meta.delete(key);
  try { await run("meta", "readwrite", (s) => s.delete(key)); } catch (e) { /* ignore */ }
}
