/**
 * Background service worker for bulk Instagram Reel/video downloads.
 * Resolves MP4 URLs directly in the service worker so downloads continue
 * even if the user navigates away from or closes the Instagram tab.
 */

const IG_APP_ID = "936619743392459";
const SHORTCODE_ALPHABET = "ABCDEFGHIJKLMNOPQRSTUVWXYZabcdefghijklmnopqrstuvwxyz0123456789-_";

let cancelled = false;
let running = false;

async function setState(patch) {
  const prev = (await chrome.storage.local.get("downloadState")).downloadState || {};
  const next = { ...prev, ...patch, updatedAt: Date.now() };
  await chrome.storage.local.set({ downloadState: next });
  chrome.runtime.sendMessage({ type: "DOWNLOAD_STATE", state: next }).catch(() => {});
}

function sanitizePart(name) {
  return (name || "instagram").replace(/[^a-zA-Z0-9._-]/g, "_");
}

function shortcodeToMediaId(shortcode) {
  if (!shortcode) return null;
  const clean = shortcode.slice(0, 11);
  let id = 0n;
  for (const ch of clean) {
    const idx = SHORTCODE_ALPHABET.indexOf(ch);
    if (idx === -1) return null;
    id = id * 64n + BigInt(idx);
  }
  return id.toString();
}

function decodeEscapedUrl(raw) {
  if (!raw) return "";
  return raw
    .replace(/\\u0026/g, "&")
    .replace(/\\\//g, "/")
    .replace(/&amp;/g, "&");
}

function extractVideoFromText(text) {
  const versionsMatch = text.match(/"video_versions"\s*:\s*\[([^\]]+)\]/);
  if (versionsMatch) {
    const urls = [...versionsMatch[1].matchAll(/"url"\s*:\s*"([^"]+)"/g)].map((m) => decodeEscapedUrl(m[1]));
    const mp4 = urls.find((u) => u.includes(".mp4")) || urls[0];
    if (mp4) return mp4;
  }
  const videoUrlMatch = text.match(/"video_url"\s*:\s*"([^"]+)"/);
  if (videoUrlMatch) {
    return decodeEscapedUrl(videoUrlMatch[1]);
  }
  const ogMatch = text.match(/<meta[^>]+property=["']og:video["'][^>]+content=["']([^"']+)["']/i);
  if (ogMatch) {
    return decodeEscapedUrl(ogMatch[1]);
  }
  return null;
}

function pickBestVideoVersion(versions) {
  if (!Array.isArray(versions) || versions.length === 0) return null;
  const sorted = [...versions].sort((a, b) => (b.width || 0) * (b.height || 0) - (a.width || 0) * (a.height || 0));
  return sorted[0]?.url || null;
}

async function resolveVideoUrlDirect(item) {
  const mediaId = shortcodeToMediaId(item.code);
  const apiHeaders = {
    "x-ig-app-id": IG_APP_ID,
    "x-requested-with": "XMLHttpRequest",
    Accept: "application/json, text/plain, */*",
  };

  // 1) Primary: Instagram v1 media info API (works with browser cookies in service worker)
  if (mediaId) {
    try {
      const resp = await fetch(`https://www.instagram.com/api/v1/media/${mediaId}/info/`, {
        credentials: "include",
        headers: apiHeaders,
      });
      if (resp.ok) {
        const data = await resp.json();
        const media = data?.items?.[0];
        const direct = pickBestVideoVersion(media?.video_versions);
        if (direct) return direct;
        if (Array.isArray(media?.carousel_media)) {
          for (const cm of media.carousel_media) {
            const cUrl = pickBestVideoVersion(cm?.video_versions);
            if (cUrl) return cUrl;
          }
        }
      }
    } catch {
      // fall through to HTML / GraphQL fallback
    }
  }

  // 2) Fallback: fetch the post/reel HTML directly in background
  try {
    const resp = await fetch(item.pageUrl, { credentials: "include" });
    if (resp.ok) {
      const html = await resp.text();
      const url = extractVideoFromText(html);
      if (url) return url;
    }
  } catch {
    // fall through
  }

  // 3) Fallback: ?__a=1&__d=dis
  try {
    const sep = item.pageUrl.includes("?") ? "&" : "?";
    const resp = await fetch(`${item.pageUrl}${sep}__a=1&__d=dis`, {
      credentials: "include",
      headers: apiHeaders,
    });
    if (resp.ok) {
      const txt = await resp.text();
      const url = extractVideoFromText(txt);
      if (url) return url;
    }
  } catch {
    // ignore
  }

  return null;
}

async function runBulkDownload({ username, items }) {
  running = true;
  cancelled = false;
  const userSlug = sanitizePart(username);
  const total = items.length;
  let completed = 0;
  let failed = 0;

  await setState({
    running: true,
    cancelled: false,
    username: userSlug,
    total,
    completed: 0,
    failed: 0,
    currentCode: "",
    lastError: "",
  });

  for (let i = 0; i < items.length; i++) {
    if (cancelled) break;
    const item = items[i];
    await setState({ currentCode: item.code, completed, failed });

    try {
      let videoUrl = item.videoUrl;
      if (!videoUrl) {
        videoUrl = await resolveVideoUrlDirect(item);
        // Polite delay between API calls to avoid rate limits
        await new Promise((r) => setTimeout(r, 650));
      }
      if (!videoUrl) {
        throw new Error(`Não foi possível obter MP4 de ${item.code}`);
      }

      const filename = `EditorReels/${userSlug}/${userSlug}_${sanitizePart(item.code)}.mp4`;
      await new Promise((resolve, reject) => {
        chrome.downloads.download(
          {
            url: videoUrl,
            filename,
            conflictAction: "uniquify",
            saveAs: false,
          },
          (downloadId) => {
            if (chrome.runtime.lastError || !downloadId) {
              reject(new Error(chrome.runtime.lastError?.message || "Falha ao iniciar download"));
            } else {
              resolve(downloadId);
            }
          }
        );
      });
      completed += 1;
    } catch (err) {
      failed += 1;
      await setState({ lastError: String(err?.message || err) });
    }

    await setState({ completed, failed });
  }

  running = false;
  await setState({
    running: false,
    cancelled,
    currentCode: "",
  });
}

chrome.runtime.onMessage.addListener((msg, _sender, sendResponse) => {
  if (msg?.type === "START_BULK_DOWNLOAD") {
    if (running) {
      sendResponse({ ok: false, error: "Já existe um download em andamento." });
      return false;
    }
    runBulkDownload(msg.payload);
    sendResponse({ ok: true });
    return false;
  }
  if (msg?.type === "CANCEL_BULK_DOWNLOAD") {
    cancelled = true;
    sendResponse({ ok: true });
    return false;
  }
  if (msg?.type === "GET_DOWNLOAD_STATE") {
    chrome.storage.local.get("downloadState").then((res) => {
      sendResponse({ ok: true, state: res.downloadState || null });
    });
    return true;
  }
  return false;
});
