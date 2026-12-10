// ClearTube — page-world script.
// Strips ad payloads out of YouTube's player/browse data before the player
// ever sees them, so most video ads are never scheduled in the first place.
(() => {
  'use strict';

  // If the browser ran us in the extension's isolated world (some Safari
  // versions ignore "world": "MAIN"), re-inject ourselves into the page.
  const ext = globalThis.browser?.runtime?.id ? globalThis.browser : globalThis.chrome;
  if (ext?.runtime?.id) {
    const s = document.createElement('script');
    s.src = ext.runtime.getURL('src/inject.js');
    s.onload = () => s.remove();
    (document.head || document.documentElement).append(s);
    return;
  }

  if (window.__clearTube) return;
  window.__clearTube = true;

  const AD_KEYS = ['adPlacements', 'adSlots', 'playerAds', 'adBreakHeartbeatParams'];
  const root = document.documentElement;
  const enabled = () => !root.hasAttribute('data-cleartube-off');

  const report = (n) => {
    if (n > 0) document.dispatchEvent(new CustomEvent('cleartube:pruned', { detail: n }));
  };

  // Remove ad keys from a player response object. Returns how many were removed.
  const prunePlayer = (pr) => {
    if (!pr || typeof pr !== 'object') return 0;
    let n = 0;
    for (const k of AD_KEYS) {
      if (k in pr) {
        delete pr[k];
        n++;
      }
    }
    return n;
  };

  // Player responses show up at the top level, under .playerResponse, or
  // inside an array of page chunks (desktop /watch navigation).
  const prune = (obj) => {
    if (!obj || typeof obj !== 'object' || !enabled()) return obj;
    let n = 0;
    const visit = (o) => {
      if (!o || typeof o !== 'object') return;
      n += prunePlayer(o);
      if (o.playerResponse) n += prunePlayer(o.playerResponse);
    };
    if (Array.isArray(obj)) obj.forEach(visit);
    else visit(obj);
    report(n);
    return obj;
  };

  const hasAdMarker = (text) =>
    typeof text === 'string' && AD_KEYS.some((k) => text.includes(`"${k}"`));

  // 1) JSON.parse — used for XHR responses and embedded config blobs.
  const origParse = JSON.parse;
  JSON.parse = function (text, reviver) {
    const out = origParse.call(this, text, reviver);
    return hasAdMarker(text) ? prune(out) : out;
  };

  // 2) fetch() — /youtubei/v1/player, /next, /browse are read via Response.json().
  const origJson = Response.prototype.json;
  Response.prototype.json = function () {
    return origJson.call(this).then(prune);
  };

  // 3) Inline bootstrap: `var ytInitialPlayerResponse = {...}` and friends.
  const trap = (name) => {
    let value;
    try {
      Object.defineProperty(window, name, {
        configurable: true,
        get: () => value,
        set: (v) => {
          value = prune(v);
        },
      });
    } catch {
      /* already defined non-configurable — fall back to the other hooks */
    }
  };
  trap('ytInitialPlayerResponse');
  trap('ytInitialData');
})();
