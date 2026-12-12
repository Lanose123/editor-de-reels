const profileLabel = document.getElementById("profileLabel");
const maxItemsSel = document.getElementById("maxItems");
const btnVisible = document.getElementById("btnVisible");
const btnScroll = document.getElementById("btnScroll");
const btnAll = document.getElementById("btnAll");
const btnNone = document.getElementById("btnNone");
const btnDownload = document.getElementById("btnDownload");
const btnCancel = document.getElementById("btnCancel");
const countLabel = document.getElementById("countLabel");
const videoList = document.getElementById("videoList");
const pbarWrap = document.getElementById("pbarWrap");
const pbar = document.getElementById("pbar");
const statusLabel = document.getElementById("statusLabel");

let activeTabId = null;
let activeUsername = null;
let collectedItems = [];
let selectedCodes = new Set();

async function getActiveTab() {
  const [tab] = await chrome.tabs.query({ active: true, currentWindow: true });
  return tab || null;
}

async function ensureContentScript(tabId) {
  try {
    return await chrome.tabs.sendMessage(tabId, { type: "PING_PROFILE" });
  } catch {
    await chrome.scripting.executeScript({ target: { tabId }, files: ["content.js"] });
    return await chrome.tabs.sendMessage(tabId, { type: "PING_PROFILE" });
  }
}

function renderList() {
  countLabel.textContent = `${collectedItems.length} vídeo(s) encontrado(s)`;
  btnDownload.textContent = `Baixar selecionados (${selectedCodes.size})`;
  btnDownload.disabled = selectedCodes.size === 0;

  if (collectedItems.length === 0) {
    videoList.innerHTML = '<div class="empty">Nenhum vídeo encontrado ainda. Abra a aba Reels do perfil e tente novamente.</div>';
    return;
  }

  videoList.innerHTML = "";
  for (const it of collectedItems) {
    const row = document.createElement("label");
    row.className = "item";

    const cb = document.createElement("input");
    cb.type = "checkbox";
    cb.checked = selectedCodes.has(it.code);
    cb.addEventListener("change", () => {
      if (cb.checked) selectedCodes.add(it.code);
      else selectedCodes.delete(it.code);
      btnDownload.textContent = `Baixar selecionados (${selectedCodes.size})`;
      btnDownload.disabled = selectedCodes.size === 0;
    });

    const img = document.createElement("img");
    if (it.thumb) img.src = it.thumb;

    const meta = document.createElement("div");
    meta.className = "meta";
    const code = document.createElement("div");
    code.className = "code";
    code.textContent = it.code;
    const kind = document.createElement("div");
    kind.className = "kind";
    kind.textContent = it.videoUrl ? "MP4 direto pronto" : `/${it.kind}/${it.code}/`;
    meta.appendChild(code);
    meta.appendChild(kind);

    row.appendChild(cb);
    row.appendChild(img);
    row.appendChild(meta);
    videoList.appendChild(row);
  }
}

function applyDownloadState(st) {
  if (!st) return;
  if (st.running) {
    pbarWrap.style.display = "block";
    btnCancel.style.display = "inline-block";
    btnDownload.disabled = true;
    const pct = st.total > 0 ? Math.round(((st.completed + st.failed) / st.total) * 100) : 0;
    pbar.style.width = `${pct}%`;
    statusLabel.className = "status";
    statusLabel.textContent = `Baixando ${st.completed + 1}/${st.total} (${st.currentCode})…`;
  } else if (st.total > 0) {
    pbarWrap.style.display = "block";
    pbar.style.width = "100%";
    btnCancel.style.display = "none";
    btnDownload.disabled = selectedCodes.size === 0;
    statusLabel.className = st.failed > 0 ? "status err" : "status ok";
    const errHint = st.failed && st.lastError ? ` — ${st.lastError}` : "";
    const msg = st.cancelled
      ? `Cancelado. ${st.completed} baixado(s).`
      : `Concluído! ${st.completed} vídeo(s) salvo(s) em Downloads/EditorReels/${st.username}` +
        (st.failed ? ` (${st.failed} falhou${errHint})` : "");
    statusLabel.textContent = msg;
  }
}

async function collect(scroll) {
  if (!activeTabId) return;
  btnVisible.disabled = true;
  btnScroll.disabled = true;
  statusLabel.className = "status";
  statusLabel.textContent = scroll ? "Rolando a página e coletando vídeos…" : "Coletando vídeos visíveis…";

  try {
    const limit = Math.min(1000, Math.max(1, Number(maxItemsSel.value) || 100));
    maxItemsSel.value = String(limit);
    const maxScrolls = Math.max(20, Math.ceil(limit / 6) + 12);
    const msg = scroll
      ? { type: "SCROLL_AND_COLLECT", options: { maxItems: limit, maxScrolls } }
      : { type: "COLLECT_VISIBLE" };
    const res = await chrome.tabs.sendMessage(activeTabId, msg);
    if (!res?.ok) throw new Error(res?.error || "Erro ao coletar");
    activeUsername = res.username || activeUsername || "perfil";
    collectedItems = (res.items || []).slice(0, limit);
    selectedCodes = new Set(collectedItems.map((i) => i.code));
    renderList();
    statusLabel.textContent = `${collectedItems.length} vídeo(s) pronto(s) para baixar de @${activeUsername}.`;
  } catch (err) {
    statusLabel.className = "status err";
    statusLabel.textContent = `Erro: ${err.message || err}`;
  } finally {
    btnVisible.disabled = false;
    btnScroll.disabled = false;
  }
}

btnVisible.addEventListener("click", () => collect(false));
btnScroll.addEventListener("click", () => collect(true));

btnAll.addEventListener("click", () => {
  selectedCodes = new Set(collectedItems.map((i) => i.code));
  renderList();
});

btnNone.addEventListener("click", () => {
  selectedCodes.clear();
  renderList();
});

btnDownload.addEventListener("click", async () => {
  const chosen = collectedItems.filter((i) => selectedCodes.has(i.code));
  if (!chosen.length || !activeTabId) return;
  await chrome.runtime.sendMessage({
    type: "START_BULK_DOWNLOAD",
    payload: {
      tabId: activeTabId,
      username: activeUsername || "instagram",
      items: chosen,
    },
  });
});

btnCancel.addEventListener("click", async () => {
  await chrome.runtime.sendMessage({ type: "CANCEL_BULK_DOWNLOAD" });
});

chrome.runtime.onMessage.addListener((msg) => {
  if (msg?.type === "DOWNLOAD_STATE") {
    applyDownloadState(msg.state);
  }
  if (msg?.type === "SCROLL_PROGRESS") {
    statusLabel.className = "status";
    statusLabel.textContent = `Rolando e coletando… ${msg.count}/${msg.target} vídeo(s)…`;
  }
});

(async () => {
  const stRes = await chrome.runtime.sendMessage({ type: "GET_DOWNLOAD_STATE" });
  if (stRes?.state) applyDownloadState(stRes.state);

  const tab = await getActiveTab();
  if (!tab || !tab.url || !tab.url.startsWith("https://www.instagram.com/")) {
    profileLabel.textContent = stRes?.state?.running
      ? `Baixando em segundo plano (@${stRes.state.username})…`
      : "Abra um perfil em instagram.com";
    btnVisible.disabled = true;
    btnScroll.disabled = true;
    return;
  }
  activeTabId = tab.id;
  try {
    const info = await ensureContentScript(activeTabId);
    activeUsername = info?.username || null;
    profileLabel.textContent = activeUsername
      ? `Perfil detectado: @${activeUsername}`
      : "Navegue até a página de um perfil (ex: /usuario/reels/)";
    if (!activeUsername) {
      btnVisible.disabled = true;
      btnScroll.disabled = true;
    }
  } catch {
    profileLabel.textContent = "Recarregue a página do Instagram e tente novamente.";
    btnVisible.disabled = true;
    btnScroll.disabled = true;
  }
})();
