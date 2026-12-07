/* ============================================================
   Maktabah Al-Irshad — shared API client (assets/js/api.js)

   Connects the section pages to the backend API
   (http://127.0.0.1:8000/api/v1 — see backend/API.md).

   - window.MAKTABA_API_BASE is the API *origin* (no /api/v1),
     e.g. 'http://127.0.0.1:8000'. It is set here only if the page
     (or an earlier script) did not already set it. The
     testimonials form on tassurat.html builds its submit URL as
     MAKTABA_API_BASE + '/api/v1/testimonials/submit', so the
     origin form is what that page needs.
     Point the whole app at a production host later by setting
     window.MAKTABA_API_BASE to that host's origin BEFORE this
     script loads. A value that already ends in '/api/v1' is
     normalised back to the origin.
   - All fetches use an 8-second AbortController timeout.
   - On ANY failure (network error, timeout, non-OK status,
     malformed JSON) the helpers resolve to null / [] silently —
     they NEVER throw to the page and NEVER show anything to the
     user. Failures are only logged with console.warn.
   - On DOMContentLoaded, if window.MaktabaSection exists, the
     section's published items are fetched and handed to
     window.MaktabaSection.setItems(). A failed or empty fetch
     does nothing — the page keeps its local (empty) data and its
     honest empty state. Detail/reader pages (?id= / ?book=)
     fetch just that one item instead of the whole list.
   - The audio page has no window.MaktabaSection hook, so it is
     handled through its own AUDIO_ITEMS array + renderList().

   Field mapping (API -> page-local shape):
     audio:        id, title, description, topic,
                   duration = duration_seconds -> "m:ss",
                   date = published_date (YYYY-MM-DD),
                   src = /media/... URL built from file_path
     video:        id, title, description,
                   duration = duration_seconds -> "m:ss",
                   date = published_date,
                   src = stream_url (external) or /media/... from file_path,
                   poster = /media/... from thumbnail_path
     books:        id, title, description, author, intro,
                   cover = /media/... from cover_path,
                   published = published_info, status,
                   volumes[] = { no: volume_no, title,
                                 pdf: /media/... from file_path,
                                 pages, size: file_size -> "x.x MB" }
     articles:     id, title, body, description, source,
                   date = created_at date part,
                   issue = issue_no, page = page_no, category,
                   pdf = /media/... from pdf_path,
                   allowDownload = allow_download
     testimonials: id, name = person_name, designation,
                   photo = /media/... from photo_path,
                   text, date = created_at date part,
                   status, approved
     biography:    chapters: { id, chapter_no, title, body,
                               description }, ordered by the API
                   (sort_order, chapter_no)
                   attachments: { id, title,
                                  pdf: /media/... from file_path,
                                  size: file_size -> "x.x MB" }
                   (events and photos have no API endpoint yet, so
                   the biography page always receives empty lists
                   for those two.)
   file_path values look like 'uploads/audio/<file>.mp3' and are
   served at '<origin>/media/audio/<file>.mp3'. Absolute URLs
   (stream_url) are used as-is.
   ============================================================ */
(function () {
  'use strict';

  /* ---------- base URLs ---------- */
  var origin = (window.MAKTABA_API_BASE || 'http://127.0.0.1:8000');
  origin = String(origin).replace(/\/+$/, '');
  if (/\/api\/v1$/.test(origin)) origin = origin.slice(0, -7);
  window.MAKTABA_API_BASE = origin;
  var API = origin + '/api/v1';
  /* Also expose the full API base for any later page that needs it. */
  window.MAKTABA_API_URL = API;

  var TIMEOUT_MS = 8000;

  /* ---------- helpers ---------- */
  /* Section folders (bulk uploads) are served at /media/files/<section>/...;
     single-upload type folders at /media/<type>/... . A stored logical path
     ('uploads/<dir>/...') maps to the route that actually serves it:
     first segment a section -> /media/files/..., otherwise /media/... . */
  var MEDIA_SECTIONS = { audio: 1, video: 1, books: 1, articles: 1, biography: 1, testimonials: 1 };
  function mediaUrl(path) {
    if (!path) return '';
    var p = String(path);
    if (/^https?:\/\//i.test(p) || p.indexOf('blob:') === 0 || p.indexOf('data:') === 0) return p;
    if (p.indexOf('uploads/') === 0) {
      var rest = p.slice('uploads/'.length);
      var first = rest.split('/')[0];
      if (MEDIA_SECTIONS[first]) return origin + '/media/files/' + rest;
      return origin + '/media/' + rest;
    }
    if (p.charAt(0) === '/') return origin + p;
    var firstSeg = p.split('/')[0];
    if (MEDIA_SECTIONS[firstSeg]) return origin + '/media/files/' + p;
    return origin + '/media/' + p;
  }

  function fmtDuration(seconds) {
    if (seconds == null || !isFinite(seconds)) return '';
    var s = Math.max(0, Math.floor(seconds));
    return Math.floor(s / 60) + ':' + String(s % 60).padStart(2, '0');
  }

  function fmtSize(bytes) {
    if (bytes == null || !isFinite(bytes) || bytes <= 0) return '';
    if (bytes < 1024) return bytes + ' B';
    if (bytes < 1024 * 1024) return (bytes / 1024).toFixed(0) + ' KB';
    return (bytes / (1024 * 1024)).toFixed(1) + ' MB';
  }

  function datePart(iso) {
    if (!iso) return '';
    var s = String(iso);
    return s.length >= 10 ? s.slice(0, 10) : s;
  }

  /* Fetch JSON with timeout; null on any failure (never throws).
     cache:'no-store' — a newly published item must appear on the very
     next visit with no rebuild and no stale HTTP-cache copy in between.
     (The backend sends no Cache-Control header, so without this the
     browser/WebView could serve a heuristically cached list.) */
  async function fetchJson(url) {
    var controller = new AbortController();
    var timer = setTimeout(function () { controller.abort(); }, TIMEOUT_MS);
    try {
      var res = await fetch(url, { signal: controller.signal, cache: 'no-store' });
      if (!res.ok) return null;
      return await res.json();
    } catch (e) {
      console.warn('[maktaba-api] request failed:', url, e && e.name ? e.name : e);
      return null;
    } finally {
      clearTimeout(timer);
    }
  }

  function itemsOf(data) {
    if (!data) return [];
    if (Array.isArray(data)) return data;
    if (Array.isArray(data.items)) return data.items;
    return [];
  }

  /* ---------- per-section mapping (API -> page shape) ---------- */
  var MAPPERS = {
    audio: function (a) {
      return {
        id: a.id, title: a.title || '', description: a.description || '',
        topic: a.topic || '', duration: fmtDuration(a.duration_seconds),
        date: a.published_date || datePart(a.created_at),
        src: mediaUrl(a.file_path)
      };
    },
    video: function (v) {
      return {
        id: v.id, title: v.title || '', description: v.description || '',
        duration: fmtDuration(v.duration_seconds),
        date: v.published_date || datePart(v.created_at),
        topic: '',
        src: v.stream_url || mediaUrl(v.file_path),
        poster: mediaUrl(v.thumbnail_path)
      };
    },
    books: function (b) {
      return {
        id: b.id, title: b.title || '', description: b.description || '',
        author: b.author || '', intro: b.intro || '',
        cover: mediaUrl(b.cover_path),
        published: b.published_info || '', status: b.status || '',
        volumes: (b.volumes || []).map(function (vol) {
          return {
            no: vol.volume_no, title: vol.title || '',
            pdf: mediaUrl(vol.file_path),
            pages: vol.pages || null, size: fmtSize(vol.file_size)
          };
        })
      };
    },
    articles: function (a) {
      return {
        id: a.id, title: a.title || '', body: a.body || '',
        description: a.description || '', source: a.source || '',
        date: datePart(a.created_at),
        issue: a.issue_no || '', page: a.page_no || '',
        category: a.category || '',
        pdf: mediaUrl(a.pdf_path),
        allowDownload: a.allow_download !== false,
        status: a.status || ''
      };
    },
    testimonials: function (t) {
      return {
        id: t.id, name: t.person_name || '', designation: t.designation || '',
        photo: mediaUrl(t.photo_path), text: t.text || '',
        date: datePart(t.created_at),
        status: t.status || '', approved: t.approved === true
      };
    },
    biography: function (c) {
      return {
        id: c.id, chapter_no: c.chapter_no, title: c.title || '',
        body: c.body || '', description: c.description || ''
      };
    },
    'biography-attachments': function (a) {
      return {
        id: a.id, title: a.title || '',
        pdf: mediaUrl(a.file_path), size: fmtSize(a.file_size)
      };
    }
  };

  /* Section name used by pages -> public API path segment. */
  var ENDPOINTS = {
    audio: 'audio',
    video: 'videos',
    books: 'books',
    articles: 'articles',
    testimonials: 'testimonials',
    biography: 'biography',
    'biography-attachments': 'biography/attachments/list'
  };

  function mapItems(section, rawItems) {
    var fn = MAPPERS[section];
    if (!fn) return rawItems || [];
    return (rawItems || []).map(fn);
  }

  function mapOne(section, raw) {
    if (!raw) return null;
    var fn = MAPPERS[section];
    return fn ? fn(raw) : raw;
  }

  /* ---------- public client API ---------- */
  var client = {
    base: API,
    origin: origin,
    mediaUrl: mediaUrl,

    /* List endpoint -> mapped items array ([] on any failure). */
    getPublished: async function (section, params) {
      var ep = ENDPOINTS[section];
      if (!ep) return [];
      var q = new URLSearchParams();
      q.set('page', '1');
      q.set('per_page', '100');
      if (params) {
        Object.keys(params).forEach(function (k) {
          if (params[k] != null) q.set(k, String(params[k]));
        });
      }
      var data = await fetchJson(API + '/' + ep + '?' + q.toString());
      return mapItems(section, itemsOf(data));
    },

    /* Single published item -> mapped item, or null on any failure. */
    getOne: async function (section, id) {
      var ep = ENDPOINTS[section];
      if (!ep || id == null || id === '') return null;
      /* The attachments list endpoint has no single-item list path;
         single attachments live at /biography/attachments/{id}. */
      var path = section === 'biography-attachments'
        ? 'biography/attachments/' + encodeURIComponent(id)
        : ep + '/' + encodeURIComponent(id);
      var data = await fetchJson(API + '/' + path);
      if (!data || typeof data !== 'object' || Array.isArray(data)) return null;
      return mapOne(section, data);
    },

    /* Grouped search (used later by the search page). */
    searchAll: async function (q, limit) {
      if (!q) return null;
      var data = await fetchJson(API + '/search?q=' + encodeURIComponent(q) +
        '&limit=' + encodeURIComponent(limit || 10));
      return data;
    }
  };

  window.MaktabaApi = client;

  /* ---------- auto-load on page boot ---------- */
  function singleId(section) {
    /* Detail/reader pages carry the item id in the URL:
       book-detail.html?id=, article-reader.html?id=,
       book-reader.html?book= . */
    try {
      var p = new URLSearchParams(window.location.search);
      if (section === 'books' && p.get('book')) return p.get('book');
      if (p.get('id')) return p.get('id');
    } catch (e) { /* ignore */ }
    return null;
  }

  function boot() {
    var section = null;
    var setItems = null;

    if (window.MaktabaSection && window.MaktabaSection.section &&
        typeof window.MaktabaSection.setItems === 'function') {
      section = window.MaktabaSection.section;
      setItems = window.MaktabaSection.setItems;
    } else if (typeof AUDIO_ITEMS !== 'undefined' &&
               Array.isArray(AUDIO_ITEMS) &&
               typeof renderList === 'function') {
      /* audio-bayanat.html has no MaktabaSection hook; inject through
         its own list array + renderer instead. */
      section = 'audio';
      setItems = function (items) {
        AUDIO_ITEMS.length = 0;
        (items || []).forEach(function (it) { AUDIO_ITEMS.push(it); });
        try { renderList(''); } catch (e) { /* page render failed: ignore */ }
      };
    }

    if (!section || !setItems) return;

    /* Reader pages with a direct file URL (?src= / ?pdf=) need no data. */
    try {
      var p = new URLSearchParams(window.location.search);
      if (p.get('src') || p.get('pdf')) return;
    } catch (e) { /* ignore */ }

    if (section === 'biography') {
      /* Chapters + attachments are two separate endpoints; the page
         takes one object { chapters, events, photos, attachments }. */
      Promise.all([
        client.getPublished('biography'),
        client.getPublished('biography-attachments')
      ]).then(function (results) {
        var chapters = results[0] || [];
        var attachments = results[1] || [];
        if (!chapters.length && !attachments.length) return;
        try {
          setItems({ chapters: chapters, events: [], photos: [], attachments: attachments });
        } catch (e) { console.warn('[maktaba-api] setItems failed:', e); }
      });
      return;
    }

    var id = singleId(section);
    if (id != null) {
      /* Detail / reader page: fetch just this one item. If it is not
         published (or does not exist) do nothing — the page shows its
         honest "not found" state. */
      client.getOne(section, id).then(function (item) {
        if (!item) return;
        try { setItems([item]); } catch (e) { console.warn('[maktaba-api] setItems failed:', e); }
      });
      return;
    }

    client.getPublished(section).then(function (items) {
      if (!items || !items.length) return;
      try { setItems(items); } catch (e) { console.warn('[maktaba-api] setItems failed:', e); }
    });
  }

  if (document.readyState === 'loading') {
    document.addEventListener('DOMContentLoaded', boot);
  } else {
    boot();
  }
})();
