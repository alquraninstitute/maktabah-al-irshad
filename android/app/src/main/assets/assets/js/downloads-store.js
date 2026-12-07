/* ============================================================
   Maktabah Al-Irshad — shared downloads store (localStorage)
   Every section's download manager records its downloads here so
   the unified Downloads page can list them in one place.
   Only metadata + the source URL are stored (blob URLs cannot
   persist across sessions). Completed files are saved to the
   device by the browser download; this store is the record of
   what was downloaded, its status and its source for re-download.
   ============================================================ */
(function () {
  var KEY = 'maktaba_downloads_v1';

  function read() {
    try { return JSON.parse(localStorage.getItem(KEY) || '{}'); }
    catch (e) { return {}; }
  }
  function write(obj) {
    try { localStorage.setItem(KEY, JSON.stringify(obj)); } catch (e) { /* storage full/blocked: ignore */ }
  }
  function key(type, id) { return type + ':' + id; }

  window.MaktabaDownloads = {
    /* Start (or restart) a download record. status: 'downloading' | 'done' | 'failed' */
    record: function (type, item, status) {
      var all = read();
      var k = key(type, item.id);
      all[k] = {
        type: type,
        id: item.id,
        title: item.title || '',
        src: item.src || item.url || '',
        kind: item.kind || type,
        status: status || 'downloading',
        progress: 0,
        size: item.size || null,
        downloadedAt: new Date().toISOString()
      };
      write(all);
      return all[k];
    },
    update: function (type, id, patch) {
      var all = read();
      var k = key(type, id);
      if (!all[k]) return null;
      Object.assign(all[k], patch);
      write(all);
      return all[k];
    },
    list: function () {
      var all = read();
      return Object.keys(all).map(function (k) { return all[k]; })
        .sort(function (a, b) { return (b.downloadedAt || '').localeCompare(a.downloadedAt || ''); });
    },
    remove: function (type, id) {
      var all = read();
      delete all[key(type, id)];
      write(all);
    },
    clear: function (finishedOnly) {
      var all = read();
      if (!finishedOnly) { write({}); return; }
      Object.keys(all).forEach(function (k) {
        if (all[k].status !== 'downloading') delete all[k];
      });
      write(all);
    }
  };
})();
