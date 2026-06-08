const ACTIVE_TAB_KEY = "assistant.activeTab";
const FALLBACK_TAB = "chat";

function readActiveTabPreference() {
  try {
    return window.localStorage.getItem(ACTIVE_TAB_KEY) || FALLBACK_TAB;
  } catch {
    return FALLBACK_TAB;
  }
}

function saveActiveTabPreference(tabId) {
  try {
    window.localStorage.setItem(ACTIVE_TAB_KEY, tabId);
  } catch {
    // Visual preference only. Private browsing or blocked storage should not break the app.
  }
}

const state = {
  sessionId: "",
  sessions: [],
  plugins: [],
  installPrompt: null,
  activeTab: readActiveTabPreference(),
  chatQueue: [],
  chatQueueRunning: false,
  music: {},
  musicQueueDragging: false,
  musicProgressTimer: null,
  browserAudioId: "",
  browserAudioWanted: false,
  musicLibrary: {},
  knowledgeEntries: [],
  documents: [],
  trainingExamples: [],
  trainingStatus: {},
  personality: {},
  diagnosticsErrors: [],
  lastUiAction: {},
};

const els = {
  apiStatus: document.getElementById("apiStatus"),
  modelStatus: document.getElementById("modelStatus"),
  sessionStatus: document.getElementById("sessionStatus"),
  performanceModeStatus: document.getElementById("performanceModeStatus"),
  personalityStatus: document.getElementById("personalityStatus"),
  toggleLightModeBtn: document.getElementById("toggleLightModeBtn"),
  pluginCount: document.getElementById("pluginCount"),
  sessionsList: document.getElementById("sessionsList"),
  pluginsList: document.getElementById("pluginsList"),
  chatFeed: document.getElementById("chatFeed"),
  chatTitle: document.getElementById("chatTitle"),
  chatHint: document.getElementById("chatHint"),
  sendState: document.getElementById("sendState"),
  messageInput: document.getElementById("messageInput"),
  sendBtn: document.getElementById("sendBtn"),
  installBtn: document.getElementById("installBtn"),
  messageTemplate: document.getElementById("messageTemplate"),
  musicPluginBadge: document.getElementById("musicPluginBadge"),
  musicState: document.getElementById("musicState"),
  musicTrack: document.getElementById("musicTrack"),
  musicVolume: document.getElementById("musicVolume"),
  musicBackend: document.getElementById("musicBackend"),
  musicOutput: document.getElementById("musicOutput"),
  musicProgressStatus: document.getElementById("musicProgressStatus"),
  musicMessage: document.getElementById("musicMessage"),
  musicQueue: document.getElementById("musicQueue"),
  musicHistory: document.getElementById("musicHistory"),
  musicDownloads: document.getElementById("musicDownloads"),
  musicQueueCount: document.getElementById("musicQueueCount"),
  musicHistoryCount: document.getElementById("musicHistoryCount"),
  musicDownloadsCount: document.getElementById("musicDownloadsCount"),
  musicCommandInput: document.getElementById("musicCommandInput"),
  musicSendBtn: document.getElementById("musicSendBtn"),
  musicForm: document.getElementById("musicForm"),
  musicProgress: document.getElementById("musicProgress"),
  musicElapsed: document.getElementById("musicElapsed"),
  musicDuration: document.getElementById("musicDuration"),
  musicSeekBtn: document.getElementById("musicSeekBtn"),
  musicVolumeSlider: document.getElementById("musicVolumeSlider"),
  musicVolumeValue: document.getElementById("musicVolumeValue"),
  musicDownloadsClearBtn: document.getElementById("musicDownloadsClearBtn"),
  musicBrowserAudio: document.getElementById("musicBrowserAudio"),
  musicBrowserAudioStatus: document.getElementById("musicBrowserAudioStatus"),
  musicBrowserAudioPlayBtn: document.getElementById("musicBrowserAudioPlayBtn"),
  musicLibraryRoots: document.getElementById("musicLibraryRoots"),
  musicLibraryCurrent: document.getElementById("musicLibraryCurrent"),
  musicLibraryForm: document.getElementById("musicLibraryForm"),
  musicLibraryPath: document.getElementById("musicLibraryPath"),
  musicLibraryOpenBtn: document.getElementById("musicLibraryOpenBtn"),
  musicLibraryUpBtn: document.getElementById("musicLibraryUpBtn"),
  musicLibraryList: document.getElementById("musicLibraryList"),
  knowledgeCount: document.getElementById("knowledgeCount"),
  knowledgeSearchForm: document.getElementById("knowledgeSearchForm"),
  knowledgeSearchInput: document.getElementById("knowledgeSearchInput"),
  knowledgeSearchBtn: document.getElementById("knowledgeSearchBtn"),
  knowledgeRefreshBtn: document.getElementById("knowledgeRefreshBtn"),
  knowledgeList: document.getElementById("knowledgeList"),
  documentsCount: document.getElementById("documentsCount"),
  documentsUploadForm: document.getElementById("documentsUploadForm"),
  documentsUploadInput: document.getElementById("documentsUploadInput"),
  documentsUploadBtn: document.getElementById("documentsUploadBtn"),
  documentsRefreshBtn: document.getElementById("documentsRefreshBtn"),
  documentsList: document.getElementById("documentsList"),
  trainingCount: document.getElementById("trainingCount"),
  trainingStatus: document.getElementById("trainingStatus"),
  trainingRefreshBtn: document.getElementById("trainingRefreshBtn"),
  trainingTrainBtn: document.getElementById("trainingTrainBtn"),
  trainingExampleForm: document.getElementById("trainingExampleForm"),
  trainingQueryInput: document.getElementById("trainingQueryInput"),
  trainingAnswerInput: document.getElementById("trainingAnswerInput"),
  trainingActionInput: document.getElementById("trainingActionInput"),
  trainingStatusInput: document.getElementById("trainingStatusInput"),
  trainingPluginsInput: document.getElementById("trainingPluginsInput"),
  trainingFlagsInput: document.getElementById("trainingFlagsInput"),
  trainingStyleTagsInput: document.getElementById("trainingStyleTagsInput"),
  trainingQualityTagsInput: document.getElementById("trainingQualityTagsInput"),
  trainingSaveBtn: document.getElementById("trainingSaveBtn"),
  trainingSearchForm: document.getElementById("trainingSearchForm"),
  trainingSearchInput: document.getElementById("trainingSearchInput"),
  trainingSearchBtn: document.getElementById("trainingSearchBtn"),
  trainingList: document.getElementById("trainingList"),
  personalityActiveLabel: document.getElementById("personalityActiveLabel"),
  personalityForm: document.getElementById("personalityForm"),
  personalityStyleInput: document.getElementById("personalityStyleInput"),
  personalityCustomInput: document.getElementById("personalityCustomInput"),
  personalitySaveBtn: document.getElementById("personalitySaveBtn"),
  personalityRefreshBtn: document.getElementById("personalityRefreshBtn"),
  personalityStylesList: document.getElementById("personalityStylesList"),
  diagnosticsErrorCount: document.getElementById("diagnosticsErrorCount"),
  diagnosticsErrorsList: document.getElementById("diagnosticsErrorsList"),
  refreshErrorsBtn: document.getElementById("refreshErrorsBtn"),
  copyErrorsBtn: document.getElementById("copyErrorsBtn"),
  clearOldErrorsBtn: document.getElementById("clearOldErrorsBtn"),
  clearErrorsBtn: document.getElementById("clearErrorsBtn"),
  systemMetricsUpdated: document.getElementById("systemMetricsUpdated"),
  refreshSystemMetricsBtn: document.getElementById("refreshSystemMetricsBtn"),
  cpuMetricValue: document.getElementById("cpuMetricValue"),
  cpuMetricBar: document.getElementById("cpuMetricBar"),
  cpuMetricDetail: document.getElementById("cpuMetricDetail"),
  gpuMetricValue: document.getElementById("gpuMetricValue"),
  gpuMetricBar: document.getElementById("gpuMetricBar"),
  gpuMetricDetail: document.getElementById("gpuMetricDetail"),
  ramMetricValue: document.getElementById("ramMetricValue"),
  ramMetricBar: document.getElementById("ramMetricBar"),
  ramMetricDetail: document.getElementById("ramMetricDetail"),
  diskMetricValue: document.getElementById("diskMetricValue"),
  diskMetricBar: document.getElementById("diskMetricBar"),
  diskMetricDetail: document.getElementById("diskMetricDetail"),
  tempMetricValue: document.getElementById("tempMetricValue"),
  tempMetricBar: document.getElementById("tempMetricBar"),
  tempMetricDetail: document.getElementById("tempMetricDetail"),
  netMetricValue: document.getElementById("netMetricValue"),
  netMetricBar: document.getElementById("netMetricBar"),
  netMetricDetail: document.getElementById("netMetricDetail"),
  systemMetricsNotes: document.getElementById("systemMetricsNotes"),
  networkAddresses: document.getElementById("networkAddresses"),
  tabButtons: Array.from(document.querySelectorAll("[data-tab-target]")),
  tabPanels: Array.from(document.querySelectorAll("[data-tab-panel]")),
};

function errorMessage(error) {
  if (error instanceof Error) {
    return error.message || error.name || "Erro sem mensagem.";
  }
  return String(error || "Erro sem mensagem.");
}

function recordClientError(source, error, context = {}) {
  const message = errorMessage(error);
  if (!message || String(source || "").startsWith("diagnostics")) {
    return;
  }
  const payload = {
    source: source || "client",
    message,
    context: {
      tab: state.activeTab,
      action: state.lastUiAction || {},
      ...context,
    },
  };
  const body = JSON.stringify(payload);
  try {
    if (navigator.sendBeacon) {
      const blob = new Blob([body], { type: "application/json" });
      if (navigator.sendBeacon("/diagnostics/errors", blob)) {
        return;
      }
    }
  } catch {
    // Logging must never break the UI.
  }
  fetch("/diagnostics/errors", {
    method: "POST",
    headers: { "Content-Type": "application/json" },
    body,
    keepalive: true,
  }).catch(() => {});
}

async function api(path, options = {}) {
  const finalOptions = { ...options };
  const isFormData = typeof FormData !== "undefined" && finalOptions.body instanceof FormData;
  const existingHeaders = { ...(finalOptions.headers || {}) };
  if (!isFormData && !existingHeaders["Content-Type"]) {
    existingHeaders["Content-Type"] = "application/json";
  }
  let response;
  try {
    response = await fetch(path, {
      ...finalOptions,
      headers: existingHeaders,
    });
  } catch (error) {
    recordClientError("api_fetch", error, { path, method: finalOptions.method || "GET" });
    throw error;
  }
  if (!response.ok) {
    const text = await response.text();
    const error = new Error(text || `Falha em ${path}`);
    recordClientError("api_response", error, {
      path,
      method: finalOptions.method || "GET",
      status: response.status,
      response: text.slice(0, 800),
    });
    throw error;
  }
  const contentType = response.headers.get("content-type") || "";
  if (contentType.includes("application/json")) {
    return response.json();
  }
  return response.text();
}

function toast(message) {
  els.chatHint.textContent = message;
}

function setActiveTab(tabId) {
  const hasTarget = els.tabPanels.some((panel) => panel.dataset.tabPanel === tabId);
  const nextTab = hasTarget ? tabId : FALLBACK_TAB;
  state.activeTab = nextTab;
  saveActiveTabPreference(nextTab);

  els.tabButtons.forEach((button) => {
    const isActive = button.dataset.tabTarget === nextTab;
    button.classList.toggle("active", isActive);
    button.setAttribute("aria-selected", isActive ? "true" : "false");
  });

  els.tabPanels.forEach((panel) => {
    const isActive = panel.dataset.tabPanel === nextTab;
    panel.classList.toggle("active", isActive);
    panel.toggleAttribute("hidden", !isActive);
  });

  if (nextTab === "errors") {
    loadDiagnosticsErrors();
  } else if (nextTab === "monitor") {
    loadSystemMetrics();
  } else if (nextTab === "personality") {
    loadPersonality();
  }
}

function renderNetworkAccess(apiStatus = {}) {
  if (!els.networkAddresses) {
    return;
  }
  const entries = [];
  if (apiStatus.local_url) {
    entries.push({ label: "Neste notebook", url: apiStatus.local_url });
  }
  const lanUrls = Array.isArray(apiStatus.lan_urls) ? apiStatus.lan_urls : [];
  lanUrls.forEach((url, index) => {
    entries.push({ label: index === 0 ? "Outro computador" : `Outro computador ${index + 1}`, url });
  });

  els.networkAddresses.innerHTML = "";
  els.networkAddresses.classList.toggle("empty-state", entries.length === 0);

  if (!entries.length) {
    const message = document.createElement("p");
    message.textContent = "Nao encontrei um IP da rede automaticamente. Confira se o notebook esta conectado ao Wi-Fi ou cabo da mesma rede.";
    els.networkAddresses.appendChild(message);
  } else {
    entries.forEach((entry) => {
      const link = document.createElement("a");
      link.className = "network-address";
      link.href = entry.url;
      link.target = "_blank";
      link.rel = "noreferrer";

      const label = document.createElement("strong");
      label.textContent = entry.label;
      const code = document.createElement("code");
      code.textContent = entry.url;
      link.append(label, code);
      els.networkAddresses.appendChild(link);
    });
  }

  const hint = document.createElement("p");
  hint.className = "network-hint";
  hint.textContent =
    apiStatus.firewall_hint || "Se o outro computador nao abrir a pagina, libere o python.exe ou a porta 8765 no Windows Firewall.";
  els.networkAddresses.appendChild(hint);
}

function clearFeed() {
  els.chatFeed.innerHTML = "";
}

function updateChatQueueState(message = "") {
  const pending = state.chatQueue.length;
  if (message) {
    els.sendState.textContent = pending > 0 ? `${message} ${pending} pergunta(s) na fila.` : message;
    return;
  }
  if (state.chatQueueRunning) {
    els.sendState.textContent = pending > 0 ? `Respondendo agora. ${pending} pergunta(s) na fila.` : "Respondendo agora...";
    return;
  }
  els.sendState.textContent = "Aguardando mensagem";
}

function formatMs(valueMs) {
  const totalSeconds = Math.max(0, Math.floor(Number(valueMs || 0) / 1000));
  const hours = Math.floor(totalSeconds / 3600);
  const minutes = Math.floor((totalSeconds % 3600) / 60);
  const seconds = totalSeconds % 60;
  if (hours > 0) {
    return `${String(hours).padStart(2, "0")}:${String(minutes).padStart(2, "0")}:${String(seconds).padStart(2, "0")}`;
  }
  return `${String(minutes).padStart(2, "0")}:${String(seconds).padStart(2, "0")}`;
}

function formatDateTime(value) {
  if (!value) {
    return "-";
  }
  const parsed = new Date(value);
  if (Number.isNaN(parsed.getTime())) {
    return String(value);
  }
  return parsed.toLocaleString("pt-BR");
}

function formatBytes(value) {
  const bytes = Number(value || 0);
  if (!Number.isFinite(bytes) || bytes <= 0) {
    return "0 B";
  }
  const units = ["B", "KB", "MB", "GB", "TB"];
  const index = Math.min(units.length - 1, Math.floor(Math.log(bytes) / Math.log(1024)));
  const scaled = bytes / (1024 ** index);
  return `${scaled >= 10 || index === 0 ? scaled.toFixed(0) : scaled.toFixed(1)} ${units[index]}`;
}

function formatRate(value) {
  return `${formatBytes(value)}/s`;
}

function formatPercent(value) {
  const number = Number(value);
  return Number.isFinite(number) ? `${number.toFixed(1)}%` : "-";
}

function describeCacheOrigin(origin) {
  if (origin === "stable_store") {
    return "Origem: memoria compartilhada";
  }
  if (origin === "memory_cache") {
    return "Origem: cache em memoria";
  }
  if (origin === "live") {
    return "Origem: resposta ao vivo";
  }
  return "";
}

function modeLabel(performance = {}) {
  const activeMode = performance.active_mode || "normal";
  const modes = Array.isArray(performance.available_modes) ? performance.available_modes : [];
  const found = modes.find((item) => item.id === activeMode);
  return found?.label || (activeMode === "light" ? "Leve" : "Normal");
}

function renderPerformanceStatus(performance = {}) {
  const activeMode = performance.active_mode || "normal";
  const label = modeLabel(performance);
  const limits = performance.limits || {};
  els.performanceModeStatus.textContent = `${label} | ${limits.n_threads || "-"} threads`;
  els.toggleLightModeBtn.dataset.activeMode = activeMode;
  els.toggleLightModeBtn.textContent = activeMode === "light" ? "Voltar ao normal" : "Ativar modo leve";
}

function describeSource(source) {
  if (source.document_title && source.page) {
    return `${source.document_title} | p. ${source.page}`;
  }
  if (source.label) {
    return source.label;
  }
  return "fonte";
}

function stopMusicProgressTimer() {
  if (state.musicProgressTimer) {
    window.clearInterval(state.musicProgressTimer);
    state.musicProgressTimer = null;
  }
}

function paintMusicProgress(positionMs, durationMs, canSeek) {
  const safeDurationMs = Math.max(0, Number(durationMs || 0));
  const safePositionMs = Math.max(0, Math.min(Number(positionMs || 0), Math.max(safeDurationMs, 0)));
  els.musicElapsed.textContent = formatMs(safePositionMs);
  els.musicDuration.textContent = formatMs(safeDurationMs);
  els.musicProgress.max = String(Math.max(safeDurationMs, 1));
  if (document.activeElement !== els.musicProgress || !canSeek) {
    els.musicProgress.value = String(Math.min(safePositionMs, Math.max(safeDurationMs, 1)));
  }
}

function startMusicProgressTimer(snapshot, progressAvailable, canSeek) {
  stopMusicProgressTimer();
  const durationMs = Number(snapshot?.duration_ms || 0);
  if (!progressAvailable || snapshot?.state !== "tocando" || durationMs <= 0) {
    return;
  }
  const anchorPositionMs = Math.max(0, Number(snapshot?.position_ms || 0));
  const startedAt = Date.now();
  state.musicProgressTimer = window.setInterval(() => {
    const nextPositionMs = Math.min(durationMs, anchorPositionMs + (Date.now() - startedAt));
    paintMusicProgress(nextPositionMs, durationMs, canSeek);
    if (nextPositionMs >= durationMs) {
      stopMusicProgressTimer();
    }
  }, 250);
}

function syncBrowserAudio(snapshot) {
  const audio = els.musicBrowserAudio;
  if (!audio || !els.musicBrowserAudioStatus) {
    return;
  }

  const available = Boolean(snapshot?.browser_audio_available && snapshot?.browser_audio_url);
  if (!available) {
    state.browserAudioId = "";
    audio.pause();
    audio.removeAttribute("src");
    audio.load();
    els.musicBrowserAudioStatus.textContent = snapshot?.has_current
      ? "A faixa atual ainda nao esta disponivel para tocar pelo navegador."
      : "Nenhuma faixa atual para tocar neste navegador.";
    return;
  }

  const nextAudioId = snapshot.browser_audio_id || `${snapshot.current_track || ""}-${snapshot.duration_ms || 0}`;
  if (state.browserAudioId !== nextAudioId) {
    state.browserAudioId = nextAudioId;
    audio.src = snapshot.browser_audio_url;
    audio.load();
    const positionSeconds = Math.max(0, Number(snapshot?.position_ms || 0) / 1000);
    if (positionSeconds > 0) {
      audio.addEventListener(
        "loadedmetadata",
        () => {
          if (Number.isFinite(audio.duration)) {
            audio.currentTime = Math.min(positionSeconds, Math.max(0, audio.duration - 1));
          }
        },
        { once: true },
      );
    }
  }

  els.musicBrowserAudioStatus.textContent = "Player pronto. Clique em play ou em \"Ouvir aqui\" para sair som neste navegador.";

  if (snapshot?.state === "pausado" && !audio.paused) {
    audio.pause();
  }
  if (state.browserAudioWanted && snapshot?.state === "tocando" && audio.paused) {
    audio.play().catch(() => {
      els.musicBrowserAudioStatus.textContent = "O navegador bloqueou o autoplay. Clique em \"Ouvir aqui\" ou no play do player.";
    });
  }
}

async function playBrowserAudioHere() {
  state.browserAudioWanted = true;
  if (!els.musicBrowserAudio) {
    return;
  }
  if (!els.musicBrowserAudio.src) {
    await refreshMusicStatus();
  }
  if (!els.musicBrowserAudio.src) {
    els.musicBrowserAudioStatus.textContent = "Ainda nao ha uma faixa atual disponivel para este navegador.";
    return;
  }
  try {
    await els.musicBrowserAudio.play();
    els.musicBrowserAudioStatus.textContent = "Audio tocando neste navegador.";
  } catch (error) {
    els.musicBrowserAudioStatus.textContent = `Nao consegui iniciar o audio automaticamente: ${error.message}`;
  }
}

function feedbackLabel(feedback = {}) {
  if (feedback.reaction === "like") {
    return "Resposta marcada como boa referencia.";
  }
  if (feedback.reaction === "dislike") {
    return "Correcao registrada para esta resposta.";
  }
  return "Avalie esta resposta para ajudar a IA nas proximas conversas.";
}

function updateFeedbackControls(root, feedback = {}) {
  const reaction = feedback.reaction || "";
  root.querySelectorAll("[data-feedback-reaction]").forEach((button) => {
    button.classList.toggle("active", button.dataset.feedbackReaction === reaction);
  });
  const status = root.querySelector(".feedback-status");
  if (status) {
    status.textContent = feedbackLabel(feedback);
  }
}

async function submitFeedback(root, turnId, reaction, noteText = "", improvedAnswerText = "") {
  if (!state.sessionId || !turnId) {
    toast("Ainda nao encontrei o ID desta resposta para salvar feedback.");
    return;
  }
  root.querySelectorAll("button, textarea").forEach((element) => {
    element.disabled = true;
  });
  try {
    const response = await api(`/session/${encodeURIComponent(state.sessionId)}/turns/${encodeURIComponent(turnId)}/feedback`, {
      method: "POST",
      body: JSON.stringify({
        reaction,
        note_text: noteText,
        improved_answer_text: improvedAnswerText,
      }),
    });
    updateFeedbackControls(root, response.item || { reaction });
    const form = root.querySelector(".feedback-form");
    if (form) {
      form.classList.add("hidden");
    }
    toast(response.message || "Feedback salvo.");
    await refreshStatus();
  } catch (error) {
    toast(`Falha ao salvar feedback: ${error.message}`);
  } finally {
    root.querySelectorAll("button, textarea").forEach((element) => {
      element.disabled = false;
    });
  }
}

function buildFeedbackControls(turnId, feedback = {}) {
  const wrapper = document.createElement("div");
  wrapper.className = "bubble-feedback";
  wrapper.dataset.turnId = turnId || "";

  const actions = document.createElement("div");
  actions.className = "feedback-actions";

  const likeButton = document.createElement("button");
  likeButton.className = "feedback-btn";
  likeButton.type = "button";
  likeButton.dataset.feedbackReaction = "like";
  likeButton.textContent = "Like";
  likeButton.addEventListener("click", () => submitFeedback(wrapper, turnId, "like"));

  const dislikeButton = document.createElement("button");
  dislikeButton.className = "feedback-btn";
  dislikeButton.type = "button";
  dislikeButton.dataset.feedbackReaction = "dislike";
  dislikeButton.textContent = "Dislike";

  const status = document.createElement("span");
  status.className = "feedback-status";
  status.textContent = feedbackLabel(feedback);
  actions.append(likeButton, dislikeButton, status);

  const form = document.createElement("form");
  form.className = "feedback-form hidden";
  const note = document.createElement("textarea");
  note.rows = 2;
  note.placeholder = "O que poderia melhorar?";
  note.value = feedback.note_text || "";

  const improved = document.createElement("textarea");
  improved.rows = 3;
  improved.placeholder = "Opcional: escreva uma versao melhor da resposta.";
  improved.value = feedback.improved_answer_text || "";

  const formActions = document.createElement("div");
  formActions.className = "feedback-form-actions";

  const saveButton = document.createElement("button");
  saveButton.className = "primary-btn compact-btn";
  saveButton.type = "submit";
  saveButton.textContent = "Salvar correcao";

  const cancelButton = document.createElement("button");
  cancelButton.className = "ghost-btn compact-btn";
  cancelButton.type = "button";
  cancelButton.textContent = "Cancelar";
  cancelButton.addEventListener("click", () => form.classList.add("hidden"));

  formActions.append(saveButton, cancelButton);
  form.append(note, improved, formActions);

  dislikeButton.addEventListener("click", () => {
    form.classList.toggle("hidden");
    if (!form.classList.contains("hidden")) {
      note.focus();
    }
  });
  form.addEventListener("submit", (event) => {
    event.preventDefault();
    submitFeedback(wrapper, turnId, "dislike", note.value.trim(), improved.value.trim());
  });

  wrapper.append(actions, form);
  updateFeedbackControls(wrapper, feedback);
  return wrapper;
}

function renderMessage(role, text, sources = [], options = {}) {
  const node = els.messageTemplate.content.firstElementChild.cloneNode(true);
  const cacheOrigin = options.cacheOrigin || "";
  const turnId = options.turnId || "";
  const feedback = options.feedback || {};
  node.classList.add(role === "user" ? "user" : "assistant");
  node.querySelector(".bubble-role").textContent = role === "user" ? "Voce" : "IA";
  const meta = node.querySelector(".bubble-meta");
  const metaLabel = role === "assistant" ? describeCacheOrigin(cacheOrigin) : "";
  if (metaLabel) {
    meta.textContent = metaLabel;
    meta.classList.remove("hidden");
  }
  node.querySelector(".bubble-text").textContent = text;
  const sourcesRoot = node.querySelector(".bubble-sources");
  sources.forEach((source) => {
    const item = document.createElement("div");
    item.className = "source";
    const label = describeSource(source);
    const url = source.url || "";
    const snippet = source.snippet || "";
    item.innerHTML = url
      ? `<a href="${url}" target="_blank" rel="noreferrer">${label}</a><div>${snippet}</div>`
      : `<strong>${label}</strong><div>${snippet}</div>`;
    sourcesRoot.appendChild(item);
  });
  if (role === "assistant" && turnId) {
    node.appendChild(buildFeedbackControls(turnId, feedback));
  }
  els.chatFeed.appendChild(node);
  els.chatFeed.scrollTop = els.chatFeed.scrollHeight;
}

function suggestQuestionForDocument(item) {
  const title = item?.title || item?.original_filename || "documento";
  setActiveTab("chat");
  els.messageInput.value = `No documento "${title}", `;
  els.messageInput.focus();
}

function renderKnowledgeEntries(payload) {
  const items = Array.isArray(payload?.items) ? payload.items : [];
  state.knowledgeEntries = items;
  els.knowledgeCount.textContent = `${payload?.total ?? items.length} entradas`;
  els.knowledgeList.innerHTML = "";
  els.knowledgeList.classList.toggle("empty-state", items.length === 0);
  if (!items.length) {
    els.knowledgeList.textContent = "Nenhuma resposta estavel salva ainda.";
    return;
  }

  items.forEach((item) => {
    const wrapper = document.createElement("article");
    wrapper.className = "knowledge-item";

    const header = document.createElement("div");
    header.className = "panel-head";
    const titleBlock = document.createElement("div");
    const title = document.createElement("strong");
    title.textContent = item.display_query || "-";
    titleBlock.appendChild(title);
    const status = document.createElement("span");
    status.className = item.status === "desatualizada" ? "status-pill stale" : "status-pill";
    status.textContent = item.status || "salva";
    header.append(titleBlock, status);

    const preview = document.createElement("p");
    preview.className = "knowledge-item-summary";
    preview.textContent = item.answer_preview || "Sem resumo disponivel.";

    const meta = document.createElement("p");
    meta.className = "knowledge-item-meta";
    meta.textContent = `Atualizada: ${formatDateTime(item.updated_at)} | Ultimo uso: ${formatDateTime(item.last_used_at)} | Usos: ${Number(item.use_count || 0)} | Fontes: ${Number(item.source_count || 0)}`;

    const actions = document.createElement("div");
    actions.className = "music-item-actions";
    actions.appendChild(buildActionButton("Atualizar", () => refreshKnowledgeEntry(item.id || "")));
    actions.appendChild(buildActionButton("Remover", () => deleteKnowledgeEntry(item.id || "")));

    wrapper.append(header, preview, meta);
    if (item.last_refresh_error) {
      const error = document.createElement("p");
      error.className = "knowledge-item-error";
      error.textContent = `Ultima falha: ${item.last_refresh_error}`;
      wrapper.appendChild(error);
    }
    wrapper.appendChild(actions);
    els.knowledgeList.appendChild(wrapper);
  });
}

function renderDocuments(payload) {
  const items = Array.isArray(payload?.items) ? payload.items : [];
  state.documents = items;
  els.documentsCount.textContent = `${payload?.total ?? items.length} PDFs`;
  els.documentsList.innerHTML = "";
  els.documentsList.classList.toggle("empty-state", items.length === 0);
  if (!items.length) {
    els.documentsList.textContent = "Nenhum PDF importado ainda.";
    return;
  }

  items.forEach((item) => {
    const wrapper = document.createElement("article");
    wrapper.className = "document-item";

    const header = document.createElement("div");
    header.className = "panel-head";
    const titleBlock = document.createElement("div");
    const title = document.createElement("strong");
    title.textContent = item.title || item.original_filename || "-";
    titleBlock.appendChild(title);
    const status = document.createElement("span");
    status.className = item.status === "erro" ? "status-pill stale" : "status-pill";
    status.textContent = item.status || "pronto";
    header.append(titleBlock, status);

    const meta = document.createElement("p");
    meta.className = "document-item-meta";
    meta.textContent = `Arquivo: ${item.original_filename || "-"} | Paginas: ${Number(item.page_count || 0)} | Atualizado: ${formatDateTime(item.updated_at)}`;

    const actions = document.createElement("div");
    actions.className = "music-item-actions";
    actions.appendChild(buildActionButton("Perguntar", () => suggestQuestionForDocument(item)));
    actions.appendChild(buildActionButton("Reindexar", () => reindexDocument(item.id || "")));
    actions.appendChild(buildActionButton("Remover", () => deleteDocument(item.id || "")));

    wrapper.append(header, meta);
    if (item.last_error) {
      const error = document.createElement("p");
      error.className = "document-item-error";
      error.textContent = `Ultimo erro: ${item.last_error}`;
      wrapper.appendChild(error);
    }
    wrapper.appendChild(actions);
    els.documentsList.appendChild(wrapper);
  });
}

function renderTrainingStatus(payload = {}) {
  state.trainingStatus = payload;
  if (!els.trainingStatus) {
    return;
  }
  const counts = payload.counts || {};
  const router = payload.router || {};
  const lines = [
    `Treinamento: ${payload.enabled ? "ativo" : "desativado"}`,
    `Exemplos curados: ${Number(counts.curated || 0)} | Rascunhos: ${Number(counts.draft || 0)} | Rejeitados: ${Number(counts.rejected || 0)}`,
    `Feedback usado no treino: ${Number(payload.feedback_training_examples || 0)} referencia(s)`,
    router.model_exists
      ? `Modelo treinado: v${router.version || "?"} com ${Number(router.example_count || 0)} exemplo(s), em ${formatDateTime(router.trained_at)}`
      : "Modelo treinado: ainda nao existe",
    `Uso automatico: ${payload.auto_use_trained_router ? "sim" : "nao"} | Confianca minima: ${router.min_confidence ?? "-"}`,
  ];
  els.trainingStatus.classList.remove("empty-state");
  els.trainingStatus.innerHTML = "";
  lines.forEach((line) => {
    const item = document.createElement("p");
    item.textContent = line;
    els.trainingStatus.appendChild(item);
  });
}

function renderTrainingExamples(payload) {
  const items = Array.isArray(payload?.items) ? payload.items : [];
  state.trainingExamples = items;
  els.trainingCount.textContent = `${payload?.total ?? items.length} exemplos`;
  els.trainingList.innerHTML = "";
  els.trainingList.classList.toggle("empty-state", items.length === 0);
  if (!items.length) {
    els.trainingList.textContent = "Nenhum exemplo curado ainda.";
    return;
  }

  items.forEach((item) => {
    const wrapper = document.createElement("article");
    wrapper.className = "training-item";

    const header = document.createElement("div");
    header.className = "panel-head";
    const titleBlock = document.createElement("div");
    const title = document.createElement("strong");
    title.textContent = item.query || "-";
    const meta = document.createElement("small");
    meta.textContent = `${item.expected_action || "direct_answer"} | plugins: ${(item.expected_plugins || []).join(", ") || "nenhum"}`;
    titleBlock.append(title, meta);
    const status = document.createElement("span");
    status.className = item.status === "curated" ? "status-pill" : "status-pill stale";
    status.textContent = item.status || "curated";
    header.append(titleBlock, status);

    const preview = document.createElement("p");
    preview.className = "knowledge-item-summary";
    preview.textContent = item.answer_preview || "Sem resposta ideal cadastrada.";

    const tags = document.createElement("p");
    tags.className = "knowledge-item-meta";
    tags.textContent = `Flags: ${(item.expected_flags || []).join(", ") || "-"} | Estilo: ${(item.style_tags || []).join(", ") || "-"} | Qualidade: ${(item.quality_tags || []).join(", ") || "-"}`;

    const actions = document.createElement("div");
    actions.className = "music-item-actions";
    actions.appendChild(buildActionButton("Remover", () => deleteTrainingExample(item.id || "")));

    wrapper.append(header, preview, tags, actions);
    els.trainingList.appendChild(wrapper);
  });
}

function renderPersonality(payload = {}) {
  state.personality = payload || {};
  const styles = Array.isArray(payload.available_styles) ? payload.available_styles : [];
  const activeStyle = payload.active_style || "companheiro";
  const activeLabel = payload.active_label || activeStyle;

  els.personalityStatus.textContent = activeLabel;
  els.personalityActiveLabel.textContent = `Ativo: ${activeLabel}`;

  const previousValue = els.personalityStyleInput.value;
  els.personalityStyleInput.innerHTML = "";
  styles.forEach((style) => {
    const option = document.createElement("option");
    option.value = style.id || "";
    option.textContent = style.label || style.id || "Estilo";
    els.personalityStyleInput.appendChild(option);
  });
  els.personalityStyleInput.value = previousValue && styles.some((style) => style.id === previousValue) ? previousValue : activeStyle;
  if (document.activeElement !== els.personalityCustomInput) {
    els.personalityCustomInput.value = payload.custom_instructions || "";
  }

  els.personalityStylesList.innerHTML = "";
  els.personalityStylesList.classList.toggle("empty-state", styles.length === 0);
  if (!styles.length) {
    els.personalityStylesList.textContent = "Nenhum estilo carregado.";
    return;
  }
  styles.forEach((style) => {
    const item = document.createElement("article");
    item.className = "personality-item";
    if (style.id === activeStyle) {
      item.classList.add("active");
    }
    const title = document.createElement("strong");
    title.textContent = style.label || style.id || "Estilo";
    const description = document.createElement("p");
    description.textContent = style.description || "Sem descricao.";
    const action = buildActionButton(style.id === activeStyle ? "Ativo" : "Usar", () => {
      els.personalityStyleInput.value = style.id || activeStyle;
      savePersonality();
    });
    action.disabled = style.id === activeStyle;
    item.append(title, description, action);
    els.personalityStylesList.appendChild(item);
  });
}

function diagnosticsErrorText(item) {
  const context = item.context && typeof item.context === "object" ? JSON.stringify(item.context, null, 2) : "{}";
  return [
    `Timestamp: ${item.timestamp || "-"}`,
    `Fonte: ${item.source || "-"}`,
    `Mensagem: ${item.message || "-"}`,
    "Contexto:",
    context,
  ].join("\n");
}

function renderDiagnosticsErrors(payload) {
  const items = Array.isArray(payload?.items) ? payload.items : [];
  state.diagnosticsErrors = items;
  const total = Number(payload?.total ?? items.length);
  els.diagnosticsErrorCount.textContent = `${total} erro${total === 1 ? "" : "s"}`;
  els.diagnosticsErrorsList.innerHTML = "";
  els.diagnosticsErrorsList.classList.toggle("empty-state", items.length === 0);
  if (!items.length) {
    els.diagnosticsErrorsList.textContent = "Nenhum erro registrado ainda.";
    return;
  }

  items.forEach((item) => {
    const wrapper = document.createElement("article");
    wrapper.className = "diagnostics-item";

    const header = document.createElement("div");
    header.className = "panel-head";
    const titleBlock = document.createElement("div");
    const title = document.createElement("strong");
    title.textContent = item.source || "erro";
    const time = document.createElement("small");
    time.textContent = formatDateTime(item.timestamp);
    titleBlock.append(title, time);
    const copyButton = buildActionButton("Copiar", () => copyText(diagnosticsErrorText(item), "Erro copiado."));
    header.append(titleBlock, copyButton);

    const message = document.createElement("p");
    message.className = "diagnostics-message";
    message.textContent = item.message || "-";

    const context = document.createElement("pre");
    context.className = "diagnostics-context";
    context.textContent =
      item.context && typeof item.context === "object" ? JSON.stringify(item.context, null, 2) : "{}";

    wrapper.append(header, message, context);
    els.diagnosticsErrorsList.appendChild(wrapper);
  });
}

function setMetric(valueEl, barEl, detailEl, { available, percent, value, detail }) {
  valueEl.textContent = available ? value : "Indisponivel";
  detailEl.textContent = detail || (available ? "" : "Sem leitura neste ambiente.");
  const safePercent = available && Number.isFinite(Number(percent)) ? Math.max(0, Math.min(100, Number(percent))) : 0;
  barEl.style.width = `${safePercent}%`;
}

function renderSystemMetrics(payload = {}) {
  const cpu = payload.cpu || {};
  setMetric(els.cpuMetricValue, els.cpuMetricBar, els.cpuMetricDetail, {
    available: Boolean(cpu.available),
    percent: cpu.percent,
    value: formatPercent(cpu.percent),
    detail: cpu.source ? `Fonte: ${cpu.source}` : "",
  });

  const memory = payload.memory || {};
  setMetric(els.ramMetricValue, els.ramMetricBar, els.ramMetricDetail, {
    available: Boolean(memory.available),
    percent: memory.percent,
    value: formatPercent(memory.percent),
    detail: `${formatBytes(memory.used_bytes)} de ${formatBytes(memory.total_bytes)} em uso`,
  });

  const disk = payload.disk || {};
  const diskRate = `Leitura ${formatRate(disk.read_bytes_per_sec)} | Escrita ${formatRate(disk.write_bytes_per_sec)}`;
  setMetric(els.diskMetricValue, els.diskMetricBar, els.diskMetricDetail, {
    available: Boolean(disk.available),
    percent: disk.percent,
    value: formatPercent(disk.percent),
    detail: `${formatBytes(disk.used_bytes)} de ${formatBytes(disk.total_bytes)} em uso | ${diskRate}`,
  });

  const gpu = payload.gpu || {};
  setMetric(els.gpuMetricValue, els.gpuMetricBar, els.gpuMetricDetail, {
    available: Boolean(gpu.available),
    percent: gpu.percent,
    value: formatPercent(gpu.percent),
    detail: gpu.name || gpu.source || "Contador de GPU indisponivel.",
  });

  const temperature = payload.temperature || {};
  const tempValue = Number(temperature.celsius);
  setMetric(els.tempMetricValue, els.tempMetricBar, els.tempMetricDetail, {
    available: Boolean(temperature.available),
    percent: Number.isFinite(tempValue) ? Math.min(100, Math.max(0, tempValue)) : 0,
    value: Number.isFinite(tempValue) ? `${tempValue.toFixed(1)} C` : "-",
    detail: temperature.max_celsius ? `Maximo lido: ${Number(temperature.max_celsius).toFixed(1)} C` : temperature.source || "",
  });

  const network = payload.network || {};
  const received = Number(network.received_bytes_per_sec || 0);
  const sent = Number(network.sent_bytes_per_sec || 0);
  setMetric(els.netMetricValue, els.netMetricBar, els.netMetricDetail, {
    available: Boolean(network.available),
    percent: Math.min(100, ((received + sent) / (10 * 1024 * 1024)) * 100),
    value: `${formatRate(received)} down`,
    detail: `${formatRate(sent)} up`,
  });

  const updated = payload.timestamp ? new Date(Number(payload.timestamp) * 1000) : new Date();
  els.systemMetricsUpdated.textContent = `Atualizado ${updated.toLocaleTimeString("pt-BR")}`;
  const notes = Array.isArray(payload.notes) ? payload.notes : [];
  els.systemMetricsNotes.innerHTML = "";
  els.systemMetricsNotes.classList.toggle("empty-state", notes.length === 0);
  if (!notes.length) {
    els.systemMetricsNotes.textContent = "Sem observacoes.";
    return;
  }
  notes.forEach((note) => {
    const item = document.createElement("p");
    item.textContent = note;
    els.systemMetricsNotes.appendChild(item);
  });
}

function renderSessions() {
  els.sessionsList.innerHTML = "";
  state.sessions.forEach((session) => {
    const wrapper = document.createElement("article");
    wrapper.className = "session-item";
    if (session.id === state.sessionId) {
      wrapper.classList.add("active");
    }
    const lastTurn = session.turns?.[session.turns.length - 1]?.text || "Sem mensagens ainda";

    const openButton = document.createElement("button");
    openButton.type = "button";
    openButton.className = "session-open";
    const title = document.createElement("strong");
    title.textContent = session.title || "Nova sessao";
    const preview = document.createElement("small");
    preview.textContent = lastTurn.slice(0, 120);
    openButton.append(title, preview);
    openButton.addEventListener("click", () => {
      loadSession(session.id);
      setActiveTab("chat");
    });

    const actions = document.createElement("div");
    actions.className = "session-actions";
    const deleteButton = buildActionButton("Deletar", () => deleteSession(session.id || ""));
    deleteButton.classList.add("danger-btn");
    actions.appendChild(deleteButton);

    wrapper.append(openButton, actions);
    els.sessionsList.appendChild(wrapper);
  });
}

function renderPlugins() {
  els.pluginsList.innerHTML = "";
  state.plugins.forEach((plugin) => {
    const wrapper = document.createElement("div");
    wrapper.className = "plugin-item";
    wrapper.innerHTML = `
      <div class="plugin-row">
        <div>
          <strong>${plugin.display_name}</strong>
          <small>${plugin.kind} | ${plugin.safety_level}</small>
          <div class="label" style="margin-top: 8px;">${plugin.capabilities.join(", ")}</div>
        </div>
      </div>
    `;

    const toggle = document.createElement("label");
    toggle.className = "toggle";
    const input = document.createElement("input");
    input.type = "checkbox";
    input.checked = Boolean(plugin.enabled);
    input.addEventListener("change", async () => {
      input.disabled = true;
      try {
        await api(`/plugins/${plugin.id}/enable`, {
          method: "POST",
          body: JSON.stringify({ enabled: input.checked }),
        });
        await Promise.all([loadPlugins(), refreshMusicStatus()]);
      } catch (error) {
        input.checked = !input.checked;
        toast(error.message);
      } finally {
        input.disabled = false;
      }
    });
    const knob = document.createElement("span");
    toggle.append(input, knob);
    wrapper.querySelector(".plugin-row").appendChild(toggle);
    els.pluginsList.appendChild(wrapper);
  });
  els.pluginCount.textContent = `${state.plugins.filter((item) => item.enabled).length}/${state.plugins.length}`;
}

function buildActionButton(label, handler) {
  const button = document.createElement("button");
  button.type = "button";
  button.className = "ghost-btn compact-btn";
  button.textContent = label;
  button.addEventListener("click", handler);
  return button;
}

function queueIds(queue = state.music?.queue || []) {
  return queue.map((item) => item.id).filter(Boolean);
}

async function reorderQueueTo(orderedIds) {
  const currentQueue = Array.isArray(state.music?.queue) ? [...state.music.queue] : [];
  const itemsById = new Map(currentQueue.map((item) => [item.id, item]));
  const seen = new Set();
  const mergedIds = [];
  orderedIds.forEach((itemId) => {
    if (itemId && itemsById.has(itemId) && !seen.has(itemId)) {
      seen.add(itemId);
      mergedIds.push(itemId);
    }
  });
  currentQueue.forEach((item) => {
    if (item.id && !seen.has(item.id)) {
      seen.add(item.id);
      mergedIds.push(item.id);
    }
  });
  if (mergedIds.length < 2) {
    return;
  }

  state.music.queue = mergedIds.map((itemId) => itemsById.get(itemId)).filter(Boolean);
  renderQueue(state.music.queue);
  try {
    const response = await api("/music/queue/reorder", {
      method: "POST",
      body: JSON.stringify({ ordered_ids: mergedIds }),
    });
    els.musicMessage.textContent = response.message || "Fila reordenada.";
    renderMusic(response.snapshot || state.music);
  } catch (error) {
    els.musicMessage.textContent = `Falha ao reordenar fila: ${error.message}`;
    await refreshMusicStatus();
  }
}

function reorderQueueByDrag(draggedId, targetId) {
  if (!draggedId || !targetId || draggedId === targetId) {
    return;
  }
  const orderedIds = queueIds();
  const fromIndex = orderedIds.indexOf(draggedId);
  const toIndex = orderedIds.indexOf(targetId);
  if (fromIndex < 0 || toIndex < 0) {
    return;
  }
  const [movedId] = orderedIds.splice(fromIndex, 1);
  orderedIds.splice(toIndex, 0, movedId);
  reorderQueueTo(orderedIds);
}

function renderQueue(queue) {
  els.musicQueue.innerHTML = "";
  els.musicQueue.classList.toggle("empty-state", queue.length === 0);
  if (!queue.length) {
    els.musicQueue.textContent = "Fila vazia.";
    return;
  }
  queue.forEach((item, index) => {
    const wrapper = document.createElement("div");
    wrapper.className = "music-item queue-item";
    wrapper.dataset.queueId = item.id || "";
    wrapper.draggable = Boolean(item.id);

    const header = document.createElement("div");
    header.className = "music-item-main";
    const dragHandle = document.createElement("span");
    dragHandle.className = "drag-handle";
    dragHandle.textContent = "Arrastar";
    const textBlock = document.createElement("div");
    const title = document.createElement("strong");
    title.textContent = `${String(index + 1).padStart(2, "0")} - ${item.titulo_original || item.titulo || "-"}`;
    const meta = document.createElement("div");
    meta.className = "music-item-meta";
    meta.textContent = [item.artista, item.origem].filter(Boolean).join(" | ") || "sem origem";
    textBlock.append(title, meta);
    header.append(dragHandle, textBlock);

    wrapper.addEventListener("dragstart", (event) => {
      state.musicQueueDragging = true;
      wrapper.classList.add("dragging");
      event.dataTransfer.effectAllowed = "move";
      event.dataTransfer.setData("text/plain", item.id || "");
    });
    wrapper.addEventListener("dragover", (event) => {
      event.preventDefault();
      event.dataTransfer.dropEffect = "move";
      wrapper.classList.add("drop-target");
    });
    wrapper.addEventListener("dragleave", () => wrapper.classList.remove("drop-target"));
    wrapper.addEventListener("drop", (event) => {
      event.preventDefault();
      wrapper.classList.remove("drop-target");
      reorderQueueByDrag(event.dataTransfer.getData("text/plain"), item.id || "");
    });
    wrapper.addEventListener("dragend", () => {
      state.musicQueueDragging = false;
      document.querySelectorAll(".queue-item.dragging, .queue-item.drop-target").forEach((node) => {
        node.classList.remove("dragging", "drop-target");
      });
    });

    const actions = document.createElement("div");
    actions.className = "music-item-actions";
    actions.appendChild(buildActionButton("Subir", () => reorderQueueItem(index, -1)));
    actions.appendChild(buildActionButton("Descer", () => reorderQueueItem(index, 1)));
    actions.appendChild(buildActionButton("Remover", () => removeQueueItem(item.id || "")));
    wrapper.append(header, actions);
    els.musicQueue.appendChild(wrapper);
  });
}

function renderHistory(history) {
  els.musicHistory.innerHTML = "";
  els.musicHistory.classList.toggle("empty-state", history.length === 0);
  if (!history.length) {
    els.musicHistory.textContent = "Historico vazio.";
    return;
  }
  history.forEach((item) => {
    const wrapper = document.createElement("div");
    wrapper.className = "music-item";
    const title = document.createElement("strong");
    const trackName = item.titulo_original || item.titulo || "-";
    title.textContent = trackName;
    const meta = document.createElement("div");
    meta.className = "music-item-meta";
    meta.textContent = `${item.motivo || "evento"} | ${item.origem || "origem desconhecida"}`;
    const actions = document.createElement("div");
    actions.className = "music-item-actions";
    if (trackName && trackName !== "-") {
      actions.appendChild(buildActionButton("Tocar de novo", () => sendMusicCommand(`tocar ${trackName}`)));
    }
    wrapper.append(title, meta, actions);
    els.musicHistory.appendChild(wrapper);
  });
}

function renderDownloads(downloads) {
  els.musicDownloads.innerHTML = "";
  els.musicDownloads.classList.toggle("empty-state", downloads.length === 0);
  if (!downloads.length) {
    els.musicDownloads.textContent = "Nenhum download pendente.";
    return;
  }
  downloads.forEach((item) => {
    const wrapper = document.createElement("div");
    wrapper.className = "music-item";
    const title = document.createElement("strong");
    title.textContent = item.source || "-";
    const meta = document.createElement("div");
    meta.className = "music-item-meta";
    meta.textContent = `${item.kind || "download"}${item.in_progress ? " | baixando agora" : ""}`;
    wrapper.append(title, meta);
    if (item.id) {
      const actions = document.createElement("div");
      actions.className = "music-item-actions";
      actions.appendChild(buildActionButton("Remover", () => removeDownloadJob(item.id)));
      wrapper.appendChild(actions);
    }
    els.musicDownloads.appendChild(wrapper);
  });
}

function renderMusicLibrary(payload) {
  state.musicLibrary = payload || {};
  const roots = Array.isArray(payload?.roots) ? payload.roots : [];
  const items = Array.isArray(payload?.items) ? payload.items : [];
  const currentPath = payload?.current_path || "";

  els.musicLibraryRoots.innerHTML = "";
  roots.forEach((root) => {
    const button = buildActionButton(root.label || root.id || "Pasta", () => openMusicLibrary(root.path || ""));
    if ((root.path || "") === currentPath) {
      button.disabled = true;
    }
    els.musicLibraryRoots.appendChild(button);
  });

  if (document.activeElement !== els.musicLibraryPath) {
    els.musicLibraryPath.value = currentPath;
  }
  els.musicLibraryCurrent.textContent = currentPath || "Sem pasta aberta";
  els.musicLibraryUpBtn.disabled = !payload?.parent_path;

  els.musicLibraryList.innerHTML = "";
  els.musicLibraryList.classList.toggle("empty-state", items.length === 0);
  if (!items.length) {
    els.musicLibraryList.textContent = payload?.message || "Nenhum arquivo de audio ou playlist encontrado nesta pasta.";
    return;
  }

  items.forEach((item) => {
    const wrapper = document.createElement("div");
    wrapper.className = "music-item";
    const kindLabel =
      item.kind === "directory"
        ? "Pasta"
        : item.kind === "playlist"
          ? "Playlist"
          : item.extension || "audio";
    const title = document.createElement("strong");
    title.textContent = item.name || "-";
    const meta = document.createElement("div");
    meta.className = "music-item-meta";
    meta.textContent = kindLabel;
    const path = document.createElement("div");
    path.className = "music-item-path";
    path.textContent = item.path || "";
    const actions = document.createElement("div");
    actions.className = "music-item-actions";
    if (item.kind === "directory") {
      actions.appendChild(buildActionButton("Abrir", () => openMusicLibrary(item.path || "")));
      actions.appendChild(buildActionButton("Fila", () => enqueueMusicLibraryPath(item.path || "", false)));
      actions.appendChild(buildActionButton("Tocar", () => enqueueMusicLibraryPath(item.path || "", true)));
    } else if (item.kind === "playlist") {
      actions.appendChild(buildActionButton("Carregar", () => enqueueMusicLibraryPath(item.path || "", false)));
    } else {
      actions.appendChild(buildActionButton("Fila", () => enqueueMusicLibraryPath(item.path || "", false)));
      actions.appendChild(buildActionButton("Tocar", () => enqueueMusicLibraryPath(item.path || "", true)));
    }
    wrapper.append(title, meta);
    if (item.path) {
      wrapper.appendChild(path);
    }
    wrapper.appendChild(actions);
    els.musicLibraryList.appendChild(wrapper);
  });
}

function renderMusic(snapshot) {
  state.music = snapshot || {};
  const pluginEnabled = Boolean(snapshot?.plugin_enabled);
  const bridgeAvailable = Boolean(snapshot?.bridge_available);
  const currentTrack = snapshot?.current_track || "-";
  const artist = snapshot?.artist || "";
  const queue = Array.isArray(snapshot?.queue) ? snapshot.queue : [];
  const history = Array.isArray(snapshot?.history) ? snapshot.history : [];
  const pendingDownloads = Array.isArray(snapshot?.pending_downloads) ? [...snapshot.pending_downloads] : [];
  if (snapshot?.download_in_progress && Object.keys(snapshot.download_in_progress).length) {
    pendingDownloads.unshift({ ...snapshot.download_in_progress, in_progress: true });
  }

  const durationMs = Number(snapshot?.duration_ms || 0);
  const positionMs = Number(snapshot?.position_ms || 0);
  const volumePercent = Number(snapshot?.volume_percent || 0);
  const progressAvailable = Boolean(snapshot?.progress_available) && durationMs > 0;
  const canSeek = Boolean(snapshot?.can_seek) && progressAvailable;

  els.musicPluginBadge.textContent = pluginEnabled ? "Plugin ativo" : "Plugin desligado";
  els.musicState.textContent = snapshot?.state || "-";
  els.musicTrack.textContent = artist ? `${currentTrack} | ${artist}` : currentTrack;
  els.musicVolume.textContent = `${volumePercent}%`;
  els.musicBackend.textContent = snapshot?.playback_backend || "-";
  els.musicOutput.textContent = snapshot?.output_device_label || "Padrao do sistema";
  els.musicVolumeValue.textContent = `${volumePercent}%`;
  els.musicQueueCount.textContent = `${queue.length} itens`;
  els.musicHistoryCount.textContent = `${history.length} itens`;
  els.musicDownloadsCount.textContent = `${pendingDownloads.length} itens`;

  if (document.activeElement !== els.musicVolumeSlider) {
    els.musicVolumeSlider.value = String(volumePercent);
  }
  paintMusicProgress(positionMs, durationMs, canSeek);
  els.musicProgressStatus.textContent = canSeek
    ? "Seek disponivel"
    : progressAvailable
      ? "Progresso ativo"
      : snapshot?.has_current
        ? "Sem progresso disponivel"
        : "Sem faixa ativa";
  els.musicProgress.disabled = !canSeek;
  els.musicSeekBtn.disabled = !canSeek;
  startMusicProgressTimer(snapshot, progressAvailable, canSeek);
  syncBrowserAudio(snapshot);

  if (!bridgeAvailable) {
    els.musicMessage.innerHTML = "O motor legado de musica nao foi encontrado neste runtime. Verifique a pasta <code>legacy_snapshot</code>.";
  } else if (!pluginEnabled) {
    els.musicMessage.innerHTML = "Ative o plugin <code>music_media</code> na lista de plugins para usar os comandos de musica.";
  } else if (snapshot?.awaiting_auto_mode) {
    els.musicMessage.textContent = 'A fila terminou. Use "Sim" para ativar o modo automatico ou "Nao" para recusar.';
  } else {
    els.musicMessage.textContent = "Comandos de musica prontos.";
  }

  renderQueue(queue);
  renderHistory(history);
  renderDownloads(pendingDownloads);
}

async function refreshStatus() {
  try {
    const payload = await api("/status");
    els.apiStatus.textContent = "Online";
    renderNetworkAccess(payload.api || {});
    els.modelStatus.textContent = payload.provider.loaded
      ? `${payload.provider.model_name} ligado`
      : `${payload.provider.model_name} desligado`;
    els.sessionStatus.textContent = state.sessionId || payload.sessions.last_session_id || "Sem sessao";
    renderPerformanceStatus(payload.performance || {});
    if (payload.personality) {
      renderPersonality(payload.personality);
    }
    if (payload.training) {
      renderTrainingStatus(payload.training);
    }
    if (payload.music) {
      renderMusic(payload.music);
    }
  } catch (error) {
    els.apiStatus.textContent = "Offline";
    renderNetworkAccess({
      firewall_hint: "A API nao respondeu. Verifique se o servidor esta rodando e se o Firewall do Windows nao bloqueou a porta 8765.",
    });
    toast(`Falha ao atualizar status: ${error.message}`);
  }
}

async function loadSessions() {
  state.sessions = await api("/session/list");
  if (!state.sessions.length) {
    const created = await api("/session/start", {
      method: "POST",
      body: JSON.stringify({ title: "Nova sessao" }),
    });
    state.sessionId = created.session_id;
    state.sessions = await api("/session/list");
  } else if (!state.sessionId) {
    state.sessionId = state.sessions[0].id;
  }
  renderSessions();
  await loadSession(state.sessionId);
}

async function loadSession(sessionId) {
  const payload = await api(`/session/${sessionId}`);
  state.sessionId = payload.id;
  els.sessionStatus.textContent = state.sessionId;
  els.chatTitle.textContent = payload.title || "Sessao";
  clearFeed();
  (payload.turns || []).forEach((turn) =>
    renderMessage(turn.role, turn.text, turn.sources || [], {
      turnId: turn.id || "",
      feedback: turn.feedback || {},
    }),
  );
  renderSessions();
}

async function deleteSession(sessionId) {
  if (!sessionId) {
    return;
  }
  const session = state.sessions.find((item) => item.id === sessionId);
  const title = session?.title || "esta conversa";
  if (!window.confirm(`Deletar "${title}"? Esta acao nao pode ser desfeita.`)) {
    return;
  }
  const deletingCurrent = sessionId === state.sessionId;
  try {
    const response = await api(`/session/${encodeURIComponent(sessionId)}`, { method: "DELETE" });
    if (deletingCurrent) {
      state.sessionId = response.next_session_id || "";
      clearFeed();
    }
    toast(response.message || "Conversa removida.");
    await loadSessions();
  } catch (error) {
    toast(`Falha ao deletar conversa: ${error.message}`);
  }
}

async function loadPlugins() {
  state.plugins = await api("/plugins");
  renderPlugins();
}

async function loadKnowledgeEntries(query = els.knowledgeSearchInput.value.trim()) {
  const suffix = query ? `?query=${encodeURIComponent(query)}` : "";
  try {
    const payload = await api(`/knowledge/entries${suffix}`);
    renderKnowledgeEntries(payload);
  } catch (error) {
    els.knowledgeList.textContent = `Falha ao carregar memoria: ${error.message}`;
    els.knowledgeList.classList.add("empty-state");
  }
}

async function loadDocuments() {
  try {
    const payload = await api("/documents");
    renderDocuments(payload);
  } catch (error) {
    els.documentsList.textContent = `Falha ao carregar PDFs: ${error.message}`;
    els.documentsList.classList.add("empty-state");
  }
}

async function loadTrainingStatus() {
  try {
    const payload = await api("/training/model/status");
    renderTrainingStatus(payload);
  } catch (error) {
    els.trainingStatus.textContent = `Falha ao carregar status do treino: ${error.message}`;
    els.trainingStatus.classList.add("empty-state");
  }
}

async function loadTrainingExamples(query = els.trainingSearchInput.value.trim()) {
  const suffix = query ? `?query=${encodeURIComponent(query)}` : "";
  try {
    const payload = await api(`/training/examples${suffix}`);
    renderTrainingExamples(payload);
    renderTrainingStatus({ ...state.trainingStatus, counts: payload.counts || state.trainingStatus.counts || {} });
  } catch (error) {
    els.trainingList.textContent = `Falha ao carregar treino: ${error.message}`;
    els.trainingList.classList.add("empty-state");
  }
}

async function loadPersonality() {
  try {
    const payload = await api("/personality");
    renderPersonality(payload);
  } catch (error) {
    recordClientError("personality_load", error);
    els.personalityStylesList.textContent = `Falha ao carregar estilos: ${error.message}`;
    els.personalityStylesList.classList.add("empty-state");
  }
}

async function savePersonality(event) {
  if (event) {
    event.preventDefault();
  }
  const activeStyle = els.personalityStyleInput.value || state.personality.active_style || "companheiro";
  els.personalitySaveBtn.disabled = true;
  try {
    const response = await api("/personality", {
      method: "POST",
      body: JSON.stringify({
        active_style: activeStyle,
        custom_instructions: els.personalityCustomInput.value.trim(),
      }),
    });
    toast(response.message || "Estilo atualizado.");
    renderPersonality(response.personality || state.personality);
    await refreshStatus();
  } catch (error) {
    recordClientError("personality_save", error, { active_style: activeStyle });
    toast(`Falha ao salvar estilo: ${error.message}`);
  } finally {
    els.personalitySaveBtn.disabled = false;
  }
}

async function copyText(text, successMessage = "Copiado.") {
  try {
    await navigator.clipboard.writeText(text);
    toast(successMessage);
  } catch (error) {
    recordClientError("clipboard", error, { text_preview: String(text || "").slice(0, 200) });
    toast("Nao consegui copiar automaticamente. Selecione o texto manualmente.");
  }
}

async function loadDiagnosticsErrors() {
  try {
    const payload = await api("/diagnostics/errors?limit=100");
    renderDiagnosticsErrors(payload);
  } catch (error) {
    els.diagnosticsErrorsList.textContent = `Falha ao carregar erros: ${error.message}`;
    els.diagnosticsErrorsList.classList.add("empty-state");
  }
}

async function copyVisibleErrors() {
  if (!state.diagnosticsErrors.length) {
    toast("Nao ha erros visiveis para copiar.");
    return;
  }
  await copyText(state.diagnosticsErrors.map(diagnosticsErrorText).join("\n\n---\n\n"), "Pacote de erros copiado.");
}

async function clearDiagnosticsErrors(olderThanDays = null) {
  const message =
    olderThanDays === null
      ? "Limpar todo o historico de erros?"
      : `Apagar erros com mais de ${olderThanDays} dia(s)?`;
  if (!window.confirm(message)) {
    return;
  }
  const suffix = olderThanDays === null ? "" : `?older_than_days=${encodeURIComponent(olderThanDays)}`;
  try {
    const payload = await api(`/diagnostics/errors${suffix}`, { method: "DELETE" });
    toast(payload.message || "Historico de erros atualizado.");
    await loadDiagnosticsErrors();
  } catch (error) {
    toast(`Falha ao limpar erros: ${error.message}`);
  }
}

async function loadSystemMetrics() {
  try {
    const payload = await api("/diagnostics/system");
    renderSystemMetrics(payload);
  } catch (error) {
    recordClientError("system_metrics", error);
    els.systemMetricsUpdated.textContent = "Falha na leitura";
    els.systemMetricsNotes.textContent = `Falha ao carregar monitor: ${error.message}`;
    els.systemMetricsNotes.classList.add("empty-state");
  }
}

async function refreshMusicStatus() {
  if (state.musicQueueDragging) {
    return;
  }
  try {
    const snapshot = await api("/music/status");
    renderMusic(snapshot);
  } catch (error) {
    els.musicMessage.textContent = `Falha ao atualizar musica: ${error.message}`;
  }
}

async function openMusicLibrary(path = "") {
  const query = path ? `?path=${encodeURIComponent(path)}` : "";
  try {
    const payload = await api(`/music/library${query}`);
    renderMusicLibrary(payload);
  } catch (error) {
    els.musicLibraryList.textContent = `Falha ao abrir pasta: ${error.message}`;
    els.musicLibraryList.classList.add("empty-state");
  }
}

async function refreshMusicLibraryCurrent() {
  await openMusicLibrary(state.musicLibrary?.current_path || "");
}

async function enqueueMusicLibraryPath(path, playNow) {
  if (!path) {
    return;
  }
  try {
    const response = await api("/music/library/enqueue", {
      method: "POST",
      body: JSON.stringify({ path, play_now: Boolean(playNow) }),
    });
    els.musicMessage.textContent = response.message || "Caminho local enviado para a fila.";
    renderMusic(response.snapshot || state.music);
    if (state.musicLibrary?.current_path) {
      await refreshMusicLibraryCurrent();
    }
  } catch (error) {
    els.musicMessage.textContent = `Falha ao adicionar caminho local: ${error.message}`;
  }
}

async function refreshKnowledgeEntry(entryId) {
  if (!entryId) {
    return;
  }
  try {
    const response = await api(`/knowledge/entries/${encodeURIComponent(entryId)}/refresh`, {
      method: "POST",
    });
    toast(response.message || "Entrada atualizada.");
    await loadKnowledgeEntries(els.knowledgeSearchInput.value.trim());
  } catch (error) {
    toast(`Falha ao atualizar memoria: ${error.message}`);
  }
}

async function deleteKnowledgeEntry(entryId) {
  if (!entryId) {
    return;
  }
  try {
    const response = await api(`/knowledge/entries/${encodeURIComponent(entryId)}`, {
      method: "DELETE",
    });
    toast(response.message || "Entrada removida.");
    await loadKnowledgeEntries(els.knowledgeSearchInput.value.trim());
  } catch (error) {
    toast(`Falha ao remover memoria: ${error.message}`);
  }
}

async function uploadDocument(event) {
  event.preventDefault();
  const file = els.documentsUploadInput.files?.[0];
  if (!file) {
    toast("Escolha um PDF para importar.");
    return;
  }
  const formData = new FormData();
  formData.append("file", file);
  els.documentsUploadBtn.disabled = true;
  try {
    const response = await api("/documents/upload", {
      method: "POST",
      body: formData,
    });
    toast(response.message || "PDF importado.");
    els.documentsUploadInput.value = "";
    await loadDocuments();
  } catch (error) {
    toast(`Falha ao importar PDF: ${error.message}`);
  } finally {
    els.documentsUploadBtn.disabled = false;
  }
}

async function reindexDocument(documentId) {
  if (!documentId) {
    return;
  }
  try {
    const response = await api(`/documents/${encodeURIComponent(documentId)}/reindex`, {
      method: "POST",
    });
    toast(response.message || "PDF reindexado.");
    await loadDocuments();
  } catch (error) {
    toast(`Falha ao reindexar PDF: ${error.message}`);
  }
}

async function deleteDocument(documentId) {
  if (!documentId) {
    return;
  }
  try {
    const response = await api(`/documents/${encodeURIComponent(documentId)}`, {
      method: "DELETE",
    });
    toast(response.message || "PDF removido.");
    await loadDocuments();
  } catch (error) {
    toast(`Falha ao remover PDF: ${error.message}`);
  }
}

function parseCsvInput(value) {
  return String(value || "")
    .split(",")
    .map((item) => item.trim())
    .filter(Boolean);
}

async function createTrainingExample(event) {
  event.preventDefault();
  const query = els.trainingQueryInput.value.trim();
  if (!query) {
    toast("Escreva a pergunta exemplo antes de salvar.");
    return;
  }
  const payload = {
    query,
    ideal_answer: els.trainingAnswerInput.value.trim(),
    expected_action: els.trainingActionInput.value,
    expected_plugins: parseCsvInput(els.trainingPluginsInput.value),
    expected_flags: parseCsvInput(els.trainingFlagsInput.value),
    style_tags: parseCsvInput(els.trainingStyleTagsInput.value),
    risk_tags: [],
    quality_tags: parseCsvInput(els.trainingQualityTagsInput.value),
    status: els.trainingStatusInput.value,
  };
  els.trainingSaveBtn.disabled = true;
  try {
    const response = await api("/training/examples", {
      method: "POST",
      body: JSON.stringify(payload),
    });
    toast(response.message || "Exemplo de treino salvo.");
    els.trainingExampleForm.reset();
    await Promise.all([loadTrainingStatus(), loadTrainingExamples(els.trainingSearchInput.value.trim())]);
  } catch (error) {
    toast(`Falha ao salvar exemplo: ${error.message}`);
  } finally {
    els.trainingSaveBtn.disabled = false;
  }
}

async function deleteTrainingExample(exampleId) {
  if (!exampleId) {
    return;
  }
  try {
    const response = await api(`/training/examples/${encodeURIComponent(exampleId)}`, {
      method: "DELETE",
    });
    toast(response.message || "Exemplo removido.");
    await Promise.all([loadTrainingStatus(), loadTrainingExamples(els.trainingSearchInput.value.trim())]);
  } catch (error) {
    toast(`Falha ao remover exemplo: ${error.message}`);
  }
}

async function trainAuxiliaryRouter() {
  els.trainingTrainBtn.disabled = true;
  toast("Treinando roteador auxiliar...");
  try {
    const response = await api("/training/model/train", {
      method: "POST",
      body: JSON.stringify({}),
    });
    toast(response.message || "Roteador auxiliar treinado.");
    renderTrainingStatus(response.status || state.trainingStatus);
    await loadTrainingExamples(els.trainingSearchInput.value.trim());
  } catch (error) {
    toast(`Falha ao treinar roteador: ${error.message}`);
  } finally {
    els.trainingTrainBtn.disabled = false;
  }
}

async function sendMessage(event) {
  event.preventDefault();
  const message = els.messageInput.value.trim();
  if (!message) {
    return;
  }
  state.chatQueue.push({ message });
  updateChatQueueState(state.chatQueueRunning ? "Pergunta adicionada a fila." : "Pergunta recebida.");
  renderMessage("user", message);
  els.messageInput.value = "";
  processChatQueue();
}

async function refreshChatAfterResponse() {
  try {
    await refreshStatus();
    await loadKnowledgeEntries(els.knowledgeSearchInput.value.trim());
    state.sessions = await api("/session/list");
    renderSessions();
  } catch (error) {
    toast(`Resposta concluida, mas falhei ao atualizar paineis: ${error.message}`);
  }
}

async function processChatQueue() {
  if (state.chatQueueRunning) {
    return;
  }
  state.chatQueueRunning = true;
  els.sendBtn.disabled = false;
  try {
    while (state.chatQueue.length) {
      const item = state.chatQueue.shift();
      updateChatQueueState("Orquestrando resposta...");
      try {
        const payload = await api("/chat/message", {
          method: "POST",
          body: JSON.stringify({ session_id: state.sessionId || null, message: item.message }),
        });
        state.sessionId = payload.session_id;
        renderMessage("assistant", payload.answer, payload.sources || [], {
          cacheOrigin: payload.cache_origin || "",
          turnId: payload.assistant_turn_id || "",
          feedback: {},
        });
        if (payload.cache_origin === "stable_store") {
          updateChatQueueState("Resposta servida da memoria compartilhada.");
        } else if (payload.cache_origin === "memory_cache") {
          updateChatQueueState("Resposta servida do cache em memoria.");
        } else {
          updateChatQueueState("Resposta concluida ao vivo.");
        }
        await refreshChatAfterResponse();
      } catch (error) {
        renderMessage("assistant", `Nao consegui responder esta pergunta: ${error.message}`);
        updateChatQueueState("Falha ao responder uma pergunta.");
        toast(error.message);
      }
    }
  } finally {
    state.chatQueueRunning = false;
    updateChatQueueState();
  }
}

async function sendMusicCommand(command) {
  const payload = (command || els.musicCommandInput.value || "").trim();
  if (!payload) {
    return;
  }
  els.musicSendBtn.disabled = true;
  els.musicMessage.textContent = "Executando comando de musica...";
  try {
    const response = await api("/music/command", {
      method: "POST",
      body: JSON.stringify({ command: payload }),
    });
    els.musicMessage.textContent = response.message || "Comando executado.";
    if (response.snapshot) {
      renderMusic(response.snapshot);
    } else {
      await refreshMusicStatus();
    }
    if (state.musicLibrary?.current_path) {
      await refreshMusicLibraryCurrent();
    }
    if (!command) {
      els.musicCommandInput.value = "";
    }
  } catch (error) {
    els.musicMessage.textContent = `Falha ao executar comando: ${error.message}`;
  } finally {
    els.musicSendBtn.disabled = false;
  }
}

async function removeQueueItem(itemId) {
  if (!itemId) {
    return;
  }
  try {
    const response = await api("/music/queue/remove", {
      method: "POST",
      body: JSON.stringify({ item_id: itemId }),
    });
    els.musicMessage.textContent = response.message || "Item removido da fila.";
    renderMusic(response.snapshot || state.music);
  } catch (error) {
    els.musicMessage.textContent = `Falha ao remover item da fila: ${error.message}`;
  }
}

async function reorderQueueItem(index, delta) {
  const queue = Array.isArray(state.music?.queue) ? [...state.music.queue] : [];
  const targetIndex = index + delta;
  if (index < 0 || targetIndex < 0 || targetIndex >= queue.length) {
    return;
  }
  [queue[index], queue[targetIndex]] = [queue[targetIndex], queue[index]];
  const orderedIds = queue.map((item) => item.id).filter(Boolean);
  await reorderQueueTo(orderedIds);
}

async function removeDownloadJob(jobId) {
  if (!jobId) {
    return;
  }
  try {
    const response = await api("/music/downloads/remove", {
      method: "POST",
      body: JSON.stringify({ job_id: jobId }),
    });
    els.musicMessage.textContent = response.message || "Download removido.";
    renderMusic(response.snapshot || state.music);
  } catch (error) {
    els.musicMessage.textContent = `Falha ao remover download: ${error.message}`;
  }
}

async function clearDownloads() {
  try {
    const response = await api("/music/downloads/clear", { method: "POST" });
    els.musicMessage.textContent = response.message || "Downloads pendentes limpos.";
    renderMusic(response.snapshot || state.music);
  } catch (error) {
    els.musicMessage.textContent = `Falha ao limpar downloads: ${error.message}`;
  }
}

async function setMusicVolume() {
  try {
    const response = await api("/music/volume", {
      method: "POST",
      body: JSON.stringify({ percent: Number(els.musicVolumeSlider.value) }),
    });
    els.musicMessage.textContent = response.message || "Volume atualizado.";
    renderMusic(response.snapshot || state.music);
  } catch (error) {
    els.musicMessage.textContent = `Falha ao ajustar volume: ${error.message}`;
  }
}

async function seekMusic() {
  if (els.musicProgress.disabled) {
    return;
  }
  try {
    const response = await api("/music/seek", {
      method: "POST",
      body: JSON.stringify({ position_ms: Number(els.musicProgress.value) }),
    });
    els.musicMessage.textContent = response.message || "Posicao atualizada.";
    renderMusic(response.snapshot || state.music);
  } catch (error) {
    els.musicMessage.textContent = `Falha ao ajustar posicao: ${error.message}`;
  }
}

async function toggleModel(enabled) {
  const path = enabled ? "/model/enable" : "/model/disable";
  try {
    const payload = await api(path, { method: "POST" });
    toast(payload.message || "Estado do modelo atualizado.");
    await refreshStatus();
  } catch (error) {
    toast(error.message);
  }
}

async function togglePerformanceMode() {
  const currentMode = els.toggleLightModeBtn.dataset.activeMode || "normal";
  const targetMode = currentMode === "light" ? "normal" : "light";
  els.toggleLightModeBtn.disabled = true;
  toast(targetMode === "light" ? "Ativando modo leve..." : "Voltando ao modo normal...");
  try {
    const payload = await api("/performance/mode", {
      method: "POST",
      body: JSON.stringify({ mode: targetMode }),
    });
    toast(payload.message || "Modo de desempenho atualizado.");
    renderPerformanceStatus(payload.performance || {});
    await refreshStatus();
  } catch (error) {
    toast(`Falha ao trocar modo: ${error.message}`);
  } finally {
    els.toggleLightModeBtn.disabled = false;
  }
}

function wireEvents() {
  document.addEventListener("click", (event) => {
    const target = event.target instanceof Element ? event.target : null;
    const button = target?.closest("button");
    if (!button) {
      return;
    }
    state.lastUiAction = {
      id: button.id || "",
      text: button.textContent.trim().slice(0, 120),
      tab: state.activeTab,
    };
  });
  window.addEventListener("error", (event) => {
    recordClientError("browser_error", event.error || event.message, {
      filename: event.filename,
      lineno: event.lineno,
      colno: event.colno,
    });
  });
  window.addEventListener("unhandledrejection", (event) => {
    recordClientError("unhandled_rejection", event.reason || "Promise rejeitada sem tratamento.");
  });
  els.tabButtons.forEach((button) => {
    button.addEventListener("click", () => setActiveTab(button.dataset.tabTarget || FALLBACK_TAB));
  });
  setActiveTab(state.activeTab);
  document.getElementById("refreshStatusBtn").addEventListener("click", refreshStatus);
  document.getElementById("refreshSessionsBtn").addEventListener("click", loadSessions);
  document.getElementById("refreshPluginsBtn").addEventListener("click", loadPlugins);
  document.getElementById("newSessionBtn").addEventListener("click", async () => {
    const created = await api("/session/start", {
      method: "POST",
      body: JSON.stringify({ title: "Nova sessao" }),
    });
    state.sessionId = created.session_id;
    await loadSessions();
    toast("Nova sessao criada.");
  });
  document.getElementById("enableModelBtn").addEventListener("click", () => toggleModel(true));
  document.getElementById("disableModelBtn").addEventListener("click", () => toggleModel(false));
  els.toggleLightModeBtn.addEventListener("click", togglePerformanceMode);
  document.getElementById("composer").addEventListener("submit", sendMessage);
  els.messageInput.addEventListener("keydown", (event) => {
    if (event.key === "Enter" && !event.shiftKey) {
      event.preventDefault();
      document.getElementById("composer").requestSubmit();
    }
  });
  els.musicForm.addEventListener("submit", (event) => {
    event.preventDefault();
    sendMusicCommand();
  });
  document.querySelectorAll("[data-music-command]").forEach((button) => {
    button.addEventListener("click", () => sendMusicCommand(button.dataset.musicCommand || ""));
  });
  els.musicVolumeSlider.addEventListener("input", () => {
    els.musicVolumeValue.textContent = `${els.musicVolumeSlider.value}%`;
  });
  els.musicVolumeSlider.addEventListener("change", setMusicVolume);
  els.musicProgress.addEventListener("input", () => {
    els.musicElapsed.textContent = formatMs(Number(els.musicProgress.value));
  });
  els.musicProgress.addEventListener("change", seekMusic);
  els.musicSeekBtn.addEventListener("click", seekMusic);
  els.musicDownloadsClearBtn.addEventListener("click", clearDownloads);
  els.musicBrowserAudioPlayBtn.addEventListener("click", playBrowserAudioHere);
  els.musicBrowserAudio.addEventListener("play", () => {
    state.browserAudioWanted = true;
  });
  els.musicBrowserAudio.addEventListener("pause", () => {
    if (els.musicBrowserAudio.ended) {
      state.browserAudioWanted = false;
    }
  });
  els.musicLibraryForm.addEventListener("submit", (event) => {
    event.preventDefault();
    openMusicLibrary(els.musicLibraryPath.value.trim());
  });
  els.musicLibraryUpBtn.addEventListener("click", () => {
    if (state.musicLibrary?.parent_path) {
      openMusicLibrary(state.musicLibrary.parent_path);
    }
  });
  els.knowledgeSearchForm.addEventListener("submit", (event) => {
    event.preventDefault();
    loadKnowledgeEntries(els.knowledgeSearchInput.value.trim());
  });
  els.knowledgeRefreshBtn.addEventListener("click", () => loadKnowledgeEntries(els.knowledgeSearchInput.value.trim()));
  els.documentsUploadForm.addEventListener("submit", uploadDocument);
  els.documentsRefreshBtn.addEventListener("click", loadDocuments);
  els.trainingExampleForm.addEventListener("submit", createTrainingExample);
  els.trainingSearchForm.addEventListener("submit", (event) => {
    event.preventDefault();
    loadTrainingExamples(els.trainingSearchInput.value.trim());
  });
  els.trainingRefreshBtn.addEventListener("click", () => {
    loadTrainingStatus();
    loadTrainingExamples(els.trainingSearchInput.value.trim());
  });
  els.trainingTrainBtn.addEventListener("click", trainAuxiliaryRouter);
  els.personalityForm.addEventListener("submit", savePersonality);
  els.personalityRefreshBtn.addEventListener("click", loadPersonality);
  els.refreshErrorsBtn.addEventListener("click", loadDiagnosticsErrors);
  els.copyErrorsBtn.addEventListener("click", copyVisibleErrors);
  els.clearOldErrorsBtn.addEventListener("click", () => clearDiagnosticsErrors(7));
  els.clearErrorsBtn.addEventListener("click", () => clearDiagnosticsErrors(null));
  els.refreshSystemMetricsBtn.addEventListener("click", loadSystemMetrics);
  window.addEventListener("beforeinstallprompt", (event) => {
    event.preventDefault();
    state.installPrompt = event;
    els.installBtn.classList.remove("hidden");
  });
  els.installBtn.addEventListener("click", async () => {
    if (!state.installPrompt) {
      return;
    }
    state.installPrompt.prompt();
    await state.installPrompt.userChoice;
    state.installPrompt = null;
    els.installBtn.classList.add("hidden");
  });
}

async function bootstrap() {
  wireEvents();
  if ("serviceWorker" in navigator) {
    navigator.serviceWorker.register("/sw.js").catch(() => {});
  }
  await refreshStatus();
  await Promise.all([
    loadSessions(),
    loadPlugins(),
    refreshMusicStatus(),
    openMusicLibrary(),
    loadKnowledgeEntries(""),
    loadDocuments(),
    loadTrainingStatus(),
    loadTrainingExamples(""),
    loadPersonality(),
    loadDiagnosticsErrors(),
    loadSystemMetrics(),
  ]);
  window.setInterval(refreshStatus, 8000);
  window.setInterval(refreshMusicStatus, 2500);
  window.setInterval(() => {
    if (state.activeTab === "monitor") {
      loadSystemMetrics();
    }
  }, 3000);
}

bootstrap().catch((error) => {
  recordClientError("bootstrap", error);
  toast(`Falha ao iniciar o cliente: ${error.message}`);
});
