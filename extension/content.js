/**
 * Content script for Instagram profile pages.
 * Collects Reel/video shortcodes from the open profile and resolves clean MP4 URLs.
 */

(() => {
  const RESERVED_PATHS = new Set([
    "", "explore", "reels", "direct", "accounts", "stories", "p", "reel", "tv", "nametag", "directory",
  ]);

  function getProfileUsername() {
    const parts = location.pathname.split("/").filter(Boolean);
    if (parts.length === 0) return null;
    const first = parts[0];
    if (RESERVED_PATHS.has(first)) return null;
    return first;
  }

  function decodeEscapedUrl(raw) {
    if (!raw) return "";
    return raw
      .replace(/\\u0026/g, "&")
      .replace(/\\\//g, "/")
      .replace(/&amp;/g, "&");
  }

  function extractVideoFromText(text) {
    // 1) Try video_versions array (highest resolution first)
    const versionsMatch = text.match(/"video_versions"\s*:\s*\[([^\]]+)\]/);
    if (versionsMatch) {
      const urls = [...versionsMatch[1].matchAll(/"url"\s*:\s*"([^"]+)"/g)].map((m) => decodeEscapedUrl(m[1]));
      const mp4 = urls.find((u) => u.includes(".mp4")) || urls[0];
      if (mp4) return mp4;
    }
    // 2) Try video_url field
    const videoUrlMatch = text.match(/"video_url"\s*:\s*"([^"]+)"/);
    if (videoUrlMatch) {
      return decodeEscapedUrl(videoUrlMatch[1]);
    }
    // 3) Try og:video meta tag
    const ogMatch = text.match(/<meta[^>]+property=["']og:video["'][^>]+content=["']([^"']+)["']/i);
    if (ogMatch) {
      return decodeEscapedUrl(ogMatch[1]);
    }
    return null;
  }

  function collectVisibleItems() {
    const username = getProfileUsername();
    const map = new Map();

    // Collect links to /reel/<code/> or /<user>/reel/<code/> or /p/<code/>
    const anchors = document.querySelectorAll('a[href*="/reel/"], a[href*="/p/"]');
    for (const a of anchors) {
      const href = a.getAttribute("href") || "";
      const m = href.match(/\/(reel|p)\/([A-Za-z0-9_-]+)/);
      if (!m) continue;
      const kind = m[1];
      const code = m[2];
      // On profile grid, video posts/reels usually have a video/clip SVG icon or are under /reels/
      const hasVideoBadge =
        kind === "reel" ||
        !!a.querySelector('svg[aria-label*="Reel" i], svg[aria-label*="Clipe" i], svg[aria-label*="Vídeo" i], svg[aria-label*="Video" i], video');
      if (!hasVideoBadge) continue;

      const img = a.querySelector("img");
      const thumb = img ? img.src : "";
      const existing = map.get(code) || {};
      map.set(code, {
        code,
        kind,
        username: username || "instagram",
        pageUrl: `https://www.instagram.com/${kind}/${code}/`,
        thumb: existing.thumb || thumb,
        videoUrl: existing.videoUrl || null,
      });
    }

    // Also inspect any <video> elements currently mounted
    for (const vid of document.querySelectorAll("video")) {
      const src = vid.currentSrc || vid.src;
      if (src && src.startsWith("http") && src.includes(".mp4")) {
        const link = vid.closest("a")?.getAttribute("href") || location.pathname;
        const m = link.match(/\/(reel|p)\/([A-Za-z0-9_-]+)/);
        if (m) {
          const code = m[2];
          const existing = map.get(code) || {
            code,
            kind: m[1],
            username: username || "instagram",
            pageUrl: `https://www.instagram.com/${m[1]}/${code}/`,
            thumb: "",
          };
          existing.videoUrl = src;
          map.set(code, existing);
        }
      }
    }

    return {
      username,
      items: Array.from(map.values()),
    };
  }

  async function scrollAndCollect({ maxScrolls = 120, maxItems = 1000 } = {}) {
    const targetMax = Math.min(1000, Math.max(1, Number(maxItems) || 100));
    const combined = new Map();
    const merge = (list) => {
      for (const it of list) {
        const prev = combined.get(it.code);
        combined.set(it.code, prev ? { ...prev, ...it, videoUrl: prev.videoUrl || it.videoUrl, thumb: prev.thumb || it.thumb } : it);
      }
    };

    merge(collectVisibleItems().items);
    let lastCount = combined.size;
    let staleRounds = 0;

    for (let i = 0; i < maxScrolls && combined.size < targetMax; i++) {
      window.scrollTo({ top: document.body.scrollHeight, behavior: "smooth" });
      await new Promise((r) => setTimeout(r, 1400));
      merge(collectVisibleItems().items);
      chrome.runtime.sendMessage({ type: "SCROLL_PROGRESS", count: Math.min(combined.size, targetMax), target: targetMax }).catch(() => {});
      if (combined.size === lastCount) {
        staleRounds += 1;
        if (staleRounds >= 4) break;
      } else {
        staleRounds = 0;
        lastCount = combined.size;
      }
    }

    return {
      username: getProfileUsername(),
      items: Array.from(combined.values()).slice(0, targetMax),
    };
  }

  async function resolveVideoUrl(pageUrl) {
    // Fetch the Reel/Post page within the user's logged-in browser context
    const resp = await fetch(pageUrl, { credentials: "include" });
    if (!resp.ok) {
      throw new Error(`HTTP ${resp.status}`);
    }
    const html = await resp.text();
    const url = extractVideoFromText(html);
    if (url) return url;

    // Fallback: try ?__a=1&__d=dis JSON endpoint if available
    const sep = pageUrl.includes("?") ? "&" : "?";
    const jsonResp = await fetch(`${pageUrl}${sep}__a=1&__d=dis`, { credentials: "include" });
    if (jsonResp.ok) {
      const txt = await jsonResp.text();
      const fromJson = extractVideoFromText(txt);
      if (fromJson) return fromJson;
    }
    return null;
  }

  chrome.runtime.onMessage.addListener((msg, _sender, sendResponse) => {
    if (msg?.type === "PING_PROFILE") {
      sendResponse({ ok: true, username: getProfileUsername(), url: location.href });
      return false;
    }
    if (msg?.type === "COLLECT_VISIBLE") {
      sendResponse({ ok: true, ...collectVisibleItems() });
      return false;
    }
    if (msg?.type === "SCROLL_AND_COLLECT") {
      scrollAndCollect(msg.options || {})
        .then((res) => sendResponse({ ok: true, ...res }))
        .catch((err) => sendResponse({ ok: false, error: String(err) }));
      return true;
    }
    if (msg?.type === "RESOLVE_VIDEO_URL") {
      resolveVideoUrl(msg.pageUrl)
        .then((videoUrl) => sendResponse({ ok: true, videoUrl }))
        .catch((err) => sendResponse({ ok: false, error: String(err) }));
      return true;
    }
    return false;
  });
})();
