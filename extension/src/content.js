// ClearTube — isolated-world content script.
// Fallback layer: anything that slips past inject.js gets skipped or hidden here.
(() => {
  'use strict';

  const api = globalThis.browser ?? globalThis.chrome;
  // The network proxy injects this file straight into the page, where there
  // is no extension API: settings and stats are then simply skipped.
  const hasExt = !!api?.runtime?.id;
  const root = document.documentElement;

  let enabled = true;
  let pending = 0;

  const count = (n = 1) => {
    if (!enabled) return;
    pending += n;
  };

  // Batch stat updates so we don't message the background on every frame.
  setInterval(() => {
    if (!pending || !hasExt) return;
    const n = pending;
    pending = 0;
    try {
      api.runtime.sendMessage({ type: 'blocked', count: n })?.catch?.(() => {});
    } catch {
      /* extension was reloaded; this tab's script is orphaned */
    }
  }, 2000);

  const applyEnabled = (on) => {
    enabled = on;
    root.toggleAttribute('data-cleartube-off', !on);
  };

  if (hasExt) {
    api.storage.local.get({ enabled: true }).then(({ enabled }) => applyEnabled(enabled));
    api.storage.onChanged.addListener((changes) => {
      if (changes.enabled) applyEnabled(changes.enabled.newValue);
    });
  }

  document.addEventListener('cleartube:pruned', (e) => count(Number(e.detail) || 1));

  // --- Video ad skipper ----------------------------------------------------
  const SKIP_BUTTONS = [
    '.ytp-skip-ad-button',
    '.ytp-ad-skip-button',
    '.ytp-ad-skip-button-modern',
    '.ytp-ad-skip-button-slot button',
    '.ytm-skip-ad-button', // music
    'button.ad-skip-button', // mobile web
  ].join(',');

  const AD_PLAYER = '.html5-video-player.ad-showing, .ad-showing .html5-video-player, #movie_player.ad-interrupting';
  let inAd = false;

  const skipVideoAd = () => {
    const player = document.querySelector(AD_PLAYER) || (document.querySelector('.ad-showing') && document.querySelector('.html5-video-player'));
    if (!player) {
      inAd = false;
      return;
    }
    if (!inAd) {
      inAd = true;
      count();
    }

    const skip = document.querySelector(SKIP_BUTTONS);
    if (skip) skip.click();

    const video = player.querySelector('video');
    if (video) {
      video.muted = true;
      if (Number.isFinite(video.duration) && video.duration > 0) {
        video.currentTime = Math.max(video.duration - 0.1, 0);
      }
      video.playbackRate = 16;
    }
  };

  // Mobile web (iPhone Safari) marks ads on the player container instead.
  const skipMobileAd = () => {
    const badge = document.querySelector('.ytp-ad-player-overlay, .ad-interrupting, ytm-ad-progress-bar');
    if (!badge) return;
    const video = document.querySelector('video');
    if (video && Number.isFinite(video.duration) && video.duration > 0) {
      video.muted = true;
      video.currentTime = Math.max(video.duration - 0.1, 0);
    }
  };

  // --- Overlays and "ad blockers are not allowed" nags --------------------
  const dismissOverlays = () => {
    document.querySelectorAll('.ytp-ad-overlay-close-button').forEach((b) => b.click());

    const nag = document.querySelector('ytd-enforcement-message-view-model');
    if (nag) {
      nag.closest('tp-yt-paper-dialog')?.remove();
      document.querySelector('tp-yt-iron-overlay-backdrop')?.remove();
      const v = document.querySelector('video');
      if (v?.paused) v.play().catch(() => {});
    }
  };

  const tick = () => {
    if (!enabled) return;
    skipVideoAd();
    skipMobileAd();
    dismissOverlays();
  };

  // A MutationObserver reacts instantly; the interval catches attribute-only
  // changes the observer is not watching (cheap: a few querySelector calls).
  const start = () => {
    new MutationObserver(tick).observe(root, {
      childList: true,
      subtree: true,
      attributes: true,
      attributeFilter: ['class'],
    });
    setInterval(tick, 500);
    tick();
  };

  if (document.readyState === 'loading') {
    document.addEventListener('DOMContentLoaded', start, { once: true });
  } else {
    start();
  }
})();
