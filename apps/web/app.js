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
    // Visual preference only.
  }
}

const GENERATION_STATES = {
  IDLE: "IDLE",
  PROCESSING: "PROCESSING",
  SEARCHING: "SEARCHING",
  GENERATING: "GENERATING",
  VALIDATING: "VALIDATING",
  COMPLETED: "COMPLETED",
  ERROR: "ERROR",
  CANCELLED: "CANCELLED",
};

const state = {
  sessionId: "",
  sessions: [],
  plugins: [],
  installPrompt: null,
  activeTab: readActiveTabPreference(),
  chatQueue: [],
  chatQueueRunning: false,
  generationState: GENERATION_STATES.IDLE,
  activeAbortController: null,
  currentThinkingHandle: null,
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
  miniPlayerDismissed: false,
};

const els = {
  apiStatus: document.getElementById("apiStatus"),
  modelStatus: document.getElementById("modelStatus"),
  sessionStatus: document.getElementById("sessionStatus"),
  performanceModeStatus: document.getElementById("performanceModeStatus"),
  personalityStatus: document.getElementById("personalityStatus"),
  toggleLightModeBtn: document.getElementById("toggleLightModeBtn"),
  pluginCount: document.getElementById("pluginCount"),
  sidebarPluginCount: document.getElementById("sidebarPluginCount"),
  modelIndicatorBadge: document.getElementById("modelIndicatorBadge"),
  userStatusDot: document.getElementById("userStatusDot"),
  sidebarMusicPlayingBadge: document.getElementById("sidebarMusicPlayingBadge"),
  sessionsList: document.getElementById("sessionsList"),
  pluginsList: document.getElementById("pluginsList"),
  chatFeed: document.getElementById("chatFeed"),
  chatHeroWelcome: document.getElementById("chatHeroWelcome"),
  chatTitle: document.getElementById("chatTitle"),
  chatHint: document.getElementById("chatHint"),
  sendState: document.getElementById("sendState"),
  messageInput: document.getElementById("messageInput"),
  sendBtn: document.getElementById("sendBtn"),
  installBtn: document.getElementById("installBtn"),
  messageTemplate: document.getElementById("messageTemplate"),
  topbarChannelTitle: document.getElementById("topbarChannelTitle"),
  appSidebar: document.getElementById("appSidebar"),
  sidebarBackdrop: document.getElementById("sidebarBackdrop"),
  sidebarOpenBtn: document.getElementById("sidebarOpenBtn"),
  sidebarCloseBtn: document.getElementById("sidebarCloseBtn"),
  quickNewChatBtn: document.getElementById("quickNewChatBtn"),
  topbarNewSessionBtn: document.getElementById("topbarNewSessionBtn"),
  topbarHardwareBtn: document.getElementById("topbarHardwareBtn"),
  topbarMusicBtn: document.getElementById("topbarMusicBtn"),
  composerAttachPdfBtn: document.getElementById("composerAttachPdfBtn"),
  composerMusicShortcutBtn: document.getElementById("composerMusicShortcutBtn"),
  composerHardwareShortcutBtn: document.getElementById("composerHardwareShortcutBtn"),
  floatingMiniPlayer: document.getElementById("floatingMiniPlayer"),
  miniPlayerTitle: document.getElementById("miniPlayerTitle"),
  miniPlayerArtist: document.getElementById("miniPlayerArtist"),
  miniPlayerPlayPauseBtn: document.getElementById("miniPlayerPlayPauseBtn"),
  miniPlayerOpenTabBtn: document.getElementById("miniPlayerOpenTabBtn"),
  miniPlayerAudioHereBtn: document.getElementById("miniPlayerAudioHereBtn"),
  miniPlayerCloseBtn: document.getElementById("miniPlayerCloseBtn"),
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

const TAB_TITLES = {
  chat: "chat-principal",
  sessions: "historico-sessoes",
  music: "player-de-musica",
  memory: "memoria-e-fatos",
  documents: "biblioteca-pdfs",
  personality: "personalidade-e-tom",
  training: "treinamento-do-router",
  plugins: "plugins-e-ferramentas",
  monitor: "monitor-de-hardware",
  errors: "diagnosticos-e-erros",
  network: "acesso-rede-local",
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
    // Logging fallback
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
  if (els.chatHint) {
    els.chatHint.textContent = message;
  }
}

function closeMobileSidebar() {
  if (els.appSidebar) {
    els.appSidebar.classList.remove("open");
  }
  if (els.sidebarBackdrop) {
    els.sidebarBackdrop.classList.remove("open");
  }
}

function openMobileSidebar() {
  if (els.appSidebar) {
    els.appSidebar.classList.add("open");
  }
  if (els.sidebarBackdrop) {
    els.sidebarBackdrop.classList.add("open");
  }
}

function setActiveTab(tabId) {
  const hasTarget = els.tabPanels.some((panel) => panel.dataset.tabPanel === tabId);
  const nextTab = hasTarget ? tabId : FALLBACK_TAB;
  state.activeTab = nextTab;
  saveActiveTabPreference(nextTab);

  if (els.topbarChannelTitle) {
    els.topbarChannelTitle.textContent = TAB_TITLES[nextTab] || nextTab;
  }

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

  closeMobileSidebar();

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
    entries.push({ label: "Neste notebook (Localhost)", url: apiStatus.local_url });
  }
  const lanUrls = Array.isArray(apiStatus.lan_urls) ? apiStatus.lan_urls : [];
  lanUrls.forEach((url, index) => {
    entries.push({ label: index === 0 ? "Celular ou outro PC (Wi-Fi)" : `Dispositivo secundário ${index + 1}`, url });
  });

  els.networkAddresses.innerHTML = "";
  els.networkAddresses.classList.toggle("empty-state", entries.length === 0);

  if (!entries.length) {
    const message = document.createElement("p");
    message.textContent = "Não encontrei um IP da rede automaticamente. Confira se o notebook está conectado ao Wi-Fi ou cabo da mesma rede.";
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
    apiStatus.firewall_hint || "Se o outro computador não abrir a página, libere o python.exe ou a porta 8765 no Windows Firewall.";
  els.networkAddresses.appendChild(hint);
}

function updateHeroWelcomeVisibility() {
  if (!els.chatHeroWelcome || !els.chatFeed) {
    return;
  }
  const hasMessages = els.chatFeed.children.length > 0;
  els.chatHeroWelcome.classList.toggle("hidden", hasMessages);
}

function clearFeed() {
  if (els.chatFeed) {
    els.chatFeed.innerHTML = "";
  }
  updateHeroWelcomeVisibility();
}

function shouldAutoScroll() {
  if (!els.chatFeed) return true;
  const threshold = 140;
  return (els.chatFeed.scrollHeight - els.chatFeed.scrollTop - els.chatFeed.clientHeight) <= threshold;
}

function smoothScrollToBottom(force = false) {
  if (!els.chatFeed) return;
  if (force || shouldAutoScroll()) {
    els.chatFeed.scrollTop = els.chatFeed.scrollHeight;
  }
}

function stripThinkTags(text = "") {
  return String(text || "")
    .replace(/<think>[\s\S]*?<\/think>/gi, "")
    .replace(/<think>[\s\S]*/gi, "")
    .trim();
}

function setGenerationState(newState, label = "") {
  state.generationState = newState;
  const isGenerating = [
    GENERATION_STATES.PROCESSING,
    GENERATION_STATES.SEARCHING,
    GENERATION_STATES.GENERATING,
    GENERATION_STATES.VALIDATING,
  ].includes(newState);

  if (els.sendBtn) {
    if (isGenerating) {
      els.sendBtn.classList.add("composer-stop-btn");
      els.sendBtn.innerHTML = '<span class="stop-icon">⏹</span>';
      els.sendBtn.title = "Parar geração (Esc)";
      els.sendBtn.setAttribute("aria-label", "Parar geração");
    } else {
      els.sendBtn.classList.remove("composer-stop-btn");
      els.sendBtn.innerHTML = '<span class="send-icon">➤</span>';
      els.sendBtn.title = "Enviar (Enter)";
      els.sendBtn.setAttribute("aria-label", "Enviar mensagem");
    }
  }

  if (els.sendState) {
    const pending = state.chatQueue.length;
    const suffix = pending > 0 ? ` (${pending} na fila)` : "";
    if (label) {
      els.sendState.textContent = `${label}${suffix}`;
    } else if (newState === GENERATION_STATES.PROCESSING) {
      els.sendState.textContent = `Processando...${suffix}`;
    } else if (newState === GENERATION_STATES.SEARCHING) {
      els.sendState.textContent = `Buscando informações...${suffix}`;
    } else if (newState === GENERATION_STATES.GENERATING) {
      els.sendState.textContent = `Gerando resposta...${suffix}`;
    } else if (newState === GENERATION_STATES.VALIDATING) {
      els.sendState.textContent = `Validando resposta...${suffix}`;
    } else if (newState === GENERATION_STATES.CANCELLED) {
      els.sendState.textContent = "Interrompido";
    } else if (newState === GENERATION_STATES.ERROR) {
      els.sendState.textContent = "Erro";
    } else {
      els.sendState.textContent = "Pronto";
    }
  }
}

function cancelCurrentGeneration() {
  if (state.activeAbortController) {
    state.activeAbortController.abort();
    state.activeAbortController = null;
  }
  if (state.currentThinkingHandle && typeof state.currentThinkingHandle.cancel === "function") {
    state.currentThinkingHandle.cancel();
    state.currentThinkingHandle = null;
  }
  setGenerationState(GENERATION_STATES.CANCELLED, "Resposta interrompida");
  state.chatQueueRunning = false;
  state.chatQueue = [];
  toast("Geração interrompida pelo usuário.");
}

function updateChatQueueState(message = "") {
  setGenerationState(state.generationState, message);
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
    return "🧠 Memória Salva";
  }
  if (origin === "memory_cache") {
    return "⚡ Cache em Memória";
  }
  if (origin === "live") {
    return "🌐 Resposta ao Vivo";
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
  if (els.performanceModeStatus) {
    els.performanceModeStatus.textContent = `${label} (${limits.n_threads || "-"}T)`;
  }
  if (els.toggleLightModeBtn) {
    els.toggleLightModeBtn.dataset.activeMode = activeMode;
    els.toggleLightModeBtn.title = activeMode === "light" ? "Voltar ao Modo Normal" : "Ativar Modo Leve";
  }
}

function describeSource(source) {
  if (source.document_title && source.page) {
    return `📄 ${source.document_title} • Página ${source.page}`;
  }
  if (source.label) {
    return `🔗 ${source.label}`;
  }
  return "📌 Fonte Consultada";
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
  if (els.musicElapsed) {
    els.musicElapsed.textContent = formatMs(safePositionMs);
  }
  if (els.musicDuration) {
    els.musicDuration.textContent = formatMs(safeDurationMs);
  }
  if (els.musicProgress) {
    els.musicProgress.max = String(Math.max(safeDurationMs, 1));
    if (document.activeElement !== els.musicProgress || !canSeek) {
      els.musicProgress.value = String(Math.min(safePositionMs, Math.max(safeDurationMs, 1)));
    }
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
      ? "A faixa atual ainda não está disponível para tocar pelo navegador."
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

  els.musicBrowserAudioStatus.textContent = 'Player pronto. Clique em play ou em "Ouvir aqui" para tocar som neste dispositivo.';

  if (snapshot?.state === "pausado" && !audio.paused) {
    audio.pause();
  }
  if (state.browserAudioWanted && snapshot?.state === "tocando" && audio.paused) {
    audio.play().catch(() => {
      els.musicBrowserAudioStatus.textContent = 'Autoplay bloqueado pelo navegador. Clique em "Ouvir aqui" para reproduzir.';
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
    els.musicBrowserAudioStatus.textContent = "Ainda não há uma faixa atual disponível para este navegador.";
    return;
  }
  try {
    await els.musicBrowserAudio.play();
    els.musicBrowserAudioStatus.textContent = "Áudio tocando neste dispositivo.";
  } catch (error) {
    els.musicBrowserAudioStatus.textContent = `Não consegui iniciar o áudio: ${error.message}`;
  }
}

function feedbackLabel(feedback = {}) {
  if (feedback.reaction === "like") {
    return "✓ Marcada como boa resposta.";
  }
  if (feedback.reaction === "dislike") {
    return "✓ Correção registrada.";
  }
  return "Avalie esta resposta:";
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
    toast("Ainda não encontrei o ID desta resposta para salvar feedback.");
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
  likeButton.innerHTML = "👍 Gostei";
  likeButton.addEventListener("click", () => submitFeedback(wrapper, turnId, "like"));

  const dislikeButton = document.createElement("button");
  dislikeButton.className = "feedback-btn";
  dislikeButton.type = "button";
  dislikeButton.dataset.feedbackReaction = "dislike";
  dislikeButton.innerHTML = "👎 Melhorar";

  const status = document.createElement("span");
  status.className = "feedback-status";
  status.textContent = feedbackLabel(feedback);
  actions.append(likeButton, dislikeButton, status);

  const form = document.createElement("form");
  form.className = "feedback-form hidden";
  const note = document.createElement("textarea");
  note.rows = 2;
  note.placeholder = "O que poderia ser corrigido ou melhorado?";
  note.value = feedback.note_text || "";

  const improved = document.createElement("textarea");
  improved.rows = 3;
  improved.placeholder = "Opcional: digite a resposta ideal que você esperava.";
  improved.value = feedback.improved_answer_text || "";

  const formActions = document.createElement("div");
  formActions.className = "feedback-form-actions";

  const saveButton = document.createElement("button");
  saveButton.className = "primary-btn compact-btn";
  saveButton.type = "submit";
  saveButton.textContent = "Salvar Correção";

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

/**
 * Lightweight safe markdown renderer supporting headers, bold, italics,
 * inline code, code blocks with copy buttons, blockquotes, lists, and tables.
 */
function renderMarkdown(rawText = "") {
  const container = document.createElement("div");
  if (!rawText) {
    return container;
  }

  // Pre-process code blocks with placeholders
  const codeBlocks = [];
  let processed = String(rawText).replace(/```(\w*)\n?([\s\S]*?)```/g, (_, lang, code) => {
    const index = codeBlocks.length;
    codeBlocks.push({ lang: lang.trim() || "code", code: code.replace(/\n$/, "") });
    return `@@CODE_BLOCK_${index}@@`;
  });

  // Escape HTML characters
  processed = processed
    .replace(/&/g, "&amp;")
    .replace(/</g, "&lt;")
    .replace(/>/g, "&gt;");

  // Inline styling
  processed = processed
    .replace(/\*\*(.+?)\*\*/g, "<strong>$1</strong>")
    .replace(/\*([^\*]+?)\*/g, "<em>$1</em>")
    .replace(/~~(.+?)~~/g, "<del>$1</del>")
    .replace(/`([^`]+)`/g, '<code class="inline-code">$1</code>');

  // Split lines into blocks
  const lines = processed.split("\n");
  let currentList = null;
  let currentListType = null;
  let currentTable = null;

  function closeOpenBlocks() {
    if (currentList) {
      container.appendChild(currentList);
      currentList = null;
      currentListType = null;
    }
    if (currentTable) {
      container.appendChild(currentTable);
      currentTable = null;
    }
  }

  for (let i = 0; i < lines.length; i++) {
    const line = lines[i];
    const trimmed = line.trim();

    // Check code block placeholder
    const codeMatch = trimmed.match(/^@@CODE_BLOCK_(\d+)@@$/);
    if (codeMatch) {
      closeOpenBlocks();
      const blockData = codeBlocks[Number(codeMatch[1])];
      if (blockData) {
        const wrapper = document.createElement("div");
        wrapper.className = "code-block-wrapper";

        const header = document.createElement("div");
        header.className = "code-block-header";

        const langSpan = document.createElement("span");
        langSpan.className = "code-language";
        langSpan.textContent = blockData.lang;

        const copyBtn = document.createElement("button");
        copyBtn.className = "code-copy-btn";
        copyBtn.type = "button";
        copyBtn.innerHTML = "📋 Copiar";
        copyBtn.addEventListener("click", async () => {
          await copyText(blockData.code, "Código copiado.");
          copyBtn.innerHTML = "✓ Copiado!";
          setTimeout(() => { copyBtn.innerHTML = "📋 Copiar"; }, 2000);
        });

        header.append(langSpan, copyBtn);

        const pre = document.createElement("pre");
        const codeEl = document.createElement("code");
        codeEl.textContent = blockData.code;
        pre.appendChild(codeEl);

        wrapper.append(header, pre);
        container.appendChild(wrapper);
      }
      continue;
    }

    // Headings
    if (/^###\s+(.+)$/.test(trimmed)) {
      closeOpenBlocks();
      const h3 = document.createElement("h3");
      h3.innerHTML = trimmed.replace(/^###\s+/, "");
      container.appendChild(h3);
      continue;
    }
    if (/^##\s+(.+)$/.test(trimmed)) {
      closeOpenBlocks();
      const h2 = document.createElement("h2");
      h2.innerHTML = trimmed.replace(/^##\s+/, "");
      container.appendChild(h2);
      continue;
    }
    if (/^#\s+(.+)$/.test(trimmed)) {
      closeOpenBlocks();
      const h1 = document.createElement("h1");
      h1.innerHTML = trimmed.replace(/^#\s+/, "");
      container.appendChild(h1);
      continue;
    }

    // Blockquote
    if (/^&gt;\s*(.+)$/.test(trimmed)) {
      closeOpenBlocks();
      const bq = document.createElement("blockquote");
      bq.innerHTML = trimmed.replace(/^&gt;\s*/, "");
      container.appendChild(bq);
      continue;
    }

    // Unordered List
    if (/^[-*]\s+(.+)$/.test(trimmed)) {
      if (currentListType !== "ul") {
        closeOpenBlocks();
        currentList = document.createElement("ul");
        currentListType = "ul";
      }
      const li = document.createElement("li");
      li.innerHTML = trimmed.replace(/^[-*]\s+/, "");
      currentList.appendChild(li);
      continue;
    }

    // Ordered List
    if (/^\d+\.\s+(.+)$/.test(trimmed)) {
      if (currentListType !== "ol") {
        closeOpenBlocks();
        currentList = document.createElement("ol");
        currentListType = "ol";
      }
      const li = document.createElement("li");
      li.innerHTML = trimmed.replace(/^\d+\.\s+/, "");
      currentList.appendChild(li);
      continue;
    }

    // Table Row
    if (trimmed.startsWith("|") && trimmed.endsWith("|")) {
      if (trimmed.includes("---")) {
        continue; // separator
      }
      if (!currentTable) {
        closeOpenBlocks();
        currentTable = document.createElement("table");
      }
      const tr = document.createElement("tr");
      const cols = trimmed.slice(1, -1).split("|");
      const isHeader = !currentTable.children.length;
      cols.forEach((col) => {
        const cell = document.createElement(isHeader ? "th" : "td");
        cell.innerHTML = col.trim();
        tr.appendChild(cell);
      });
      currentTable.appendChild(tr);
      continue;
    }

    // Plain Paragraph
    closeOpenBlocks();
    if (trimmed) {
      const p = document.createElement("p");
      p.innerHTML = trimmed;
      container.appendChild(p);
    }
  }
  closeOpenBlocks();
  return container;
}

function renderMessage(role, text, sources = [], options = {}) {
  const node = els.messageTemplate.content.firstElementChild.cloneNode(true);
  const cacheOrigin = options.cacheOrigin || "";
  const turnId = options.turnId || "";
  const feedback = options.feedback || {};
  const isUser = role === "user";

  node.classList.add(isUser ? "user" : "assistant");

  const avatar = node.querySelector(".bubble-avatar");
  if (avatar) {
    avatar.textContent = isUser ? "👤" : "✦";
  }

  const roleLabel = node.querySelector(".bubble-role");
  if (roleLabel) {
    roleLabel.textContent = isUser ? "Você" : "Assistente Virtual";
  }

  const timeLabel = node.querySelector(".bubble-time");
  if (timeLabel) {
    timeLabel.textContent = new Date().toLocaleTimeString("pt-BR", { hour: "2-digit", minute: "2-digit" });
  }

  const meta = node.querySelector(".bubble-meta");
  const metaLabel = !isUser ? describeCacheOrigin(cacheOrigin) : "";
  if (metaLabel && meta) {
    meta.textContent = metaLabel;
    meta.classList.remove("hidden");
  }

  const textContainer = node.querySelector(".bubble-text");
  if (textContainer) {
    if (isUser) {
      textContainer.textContent = text;
    } else {
      textContainer.appendChild(renderMarkdown(text));
    }
  }

  const sourcesRoot = node.querySelector(".bubble-sources");
  if (sourcesRoot && sources.length) {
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
  }

  if (!isUser && turnId) {
    node.querySelector(".bubble-body-col").appendChild(buildFeedbackControls(turnId, feedback));
  }

  els.chatFeed.appendChild(node);
  updateHeroWelcomeVisibility();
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
  if (els.knowledgeCount) {
    els.knowledgeCount.textContent = `${payload?.total ?? items.length} entradas`;
  }
  if (!els.knowledgeList) {
    return;
  }
  els.knowledgeList.innerHTML = "";
  els.knowledgeList.classList.toggle("empty-state", items.length === 0);
  if (!items.length) {
    els.knowledgeList.textContent = "Nenhuma resposta estável salva ainda.";
    return;
  }

  items.forEach((item) => {
    const wrapper = document.createElement("article");
    wrapper.className = "knowledge-item";

    const header = document.createElement("div");
    header.className = "deck-head";
    const titleBlock = document.createElement("div");
    const title = document.createElement("strong");
    title.textContent = item.display_query || "-";
    titleBlock.appendChild(title);
    const status = document.createElement("span");
    status.className = item.status === "desatualizada" ? "mode-pill" : "api-pill";
    status.textContent = item.status || "salva";
    header.append(titleBlock, status);

    const preview = document.createElement("p");
    preview.className = "player-track-sub";
    preview.textContent = item.answer_preview || "Sem resumo disponível.";

    const meta = document.createElement("small");
    meta.textContent = `Atualizada: ${formatDateTime(item.updated_at)} | Usos: ${Number(item.use_count || 0)} | Fontes: ${Number(item.source_count || 0)}`;

    const actions = document.createElement("div");
    actions.className = "music-item-actions";
    actions.appendChild(buildActionButton("Atualizar", () => refreshKnowledgeEntry(item.id || "")));
    actions.appendChild(buildActionButton("Remover", () => deleteKnowledgeEntry(item.id || "")));

    wrapper.append(header, preview, meta);
    if (item.last_refresh_error) {
      const error = document.createElement("p");
      error.className = "diagnostics-message";
      error.textContent = `Última falha: ${item.last_refresh_error}`;
      wrapper.appendChild(error);
    }
    wrapper.appendChild(actions);
    els.knowledgeList.appendChild(wrapper);
  });
}

function renderDocuments(payload) {
  const items = Array.isArray(payload?.items) ? payload.items : [];
  state.documents = items;
  if (els.documentsCount) {
    els.documentsCount.textContent = `${payload?.total ?? items.length} PDFs`;
  }
  if (!els.documentsList) {
    return;
  }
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
    header.className = "deck-head";
    const titleBlock = document.createElement("div");
    const title = document.createElement("strong");
    title.textContent = item.title || item.original_filename || "-";
    titleBlock.appendChild(title);
    const status = document.createElement("span");
    status.className = item.status === "erro" ? "mode-pill" : "api-pill";
    status.textContent = item.status || "pronto";
    header.append(titleBlock, status);

    const meta = document.createElement("small");
    meta.textContent = `Arquivo: ${item.original_filename || "-"} • Páginas: ${Number(item.page_count || 0)} • Atualizado: ${formatDateTime(item.updated_at)}`;

    const actions = document.createElement("div");
    actions.className = "music-item-actions";
    actions.appendChild(buildActionButton("💬 Perguntar", () => suggestQuestionForDocument(item)));
    actions.appendChild(buildActionButton("Reindexar", () => reindexDocument(item.id || "")));
    actions.appendChild(buildActionButton("Remover", () => deleteDocument(item.id || "")));

    wrapper.append(header, meta);
    if (item.last_error) {
      const error = document.createElement("p");
      error.className = "diagnostics-message";
      error.textContent = `Último erro: ${item.last_error}`;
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
    `⚡ Treinamento: ${payload.enabled ? "Ativo" : "Desativado"}`,
    `📚 Exemplos: ${Number(counts.curated || 0)} curados • ${Number(counts.draft || 0)} rascunhos • ${Number(counts.rejected || 0)} rejeitados`,
    `👍 Feedbacks usados: ${Number(payload.feedback_training_examples || 0)} referências`,
    router.model_exists
      ? `🧠 Modelo Atual: v${router.version || "?"} (${Number(router.example_count || 0)} exemplos, treinado em ${formatDateTime(router.trained_at)})`
      : "🧠 Modelo Atual: Ainda não treinado",
    `🎯 Uso Automático: ${payload.auto_use_trained_router ? "Sim" : "Não"} • Confiança Mínima: ${router.min_confidence ?? "-"}`,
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
  if (els.trainingCount) {
    els.trainingCount.textContent = `${payload?.total ?? items.length} exemplos`;
  }
  if (!els.trainingList) {
    return;
  }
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
    header.className = "deck-head";
    const titleBlock = document.createElement("div");
    const title = document.createElement("strong");
    title.textContent = item.query || "-";
    const meta = document.createElement("small");
    meta.textContent = `${item.expected_action || "direct_answer"} • plugins: ${(item.expected_plugins || []).join(", ") || "nenhum"}`;
    titleBlock.append(title, meta);
    const status = document.createElement("span");
    status.className = item.status === "curated" ? "api-pill" : "mode-pill";
    status.textContent = item.status || "curated";
    header.append(titleBlock, status);

    const preview = document.createElement("p");
    preview.className = "player-track-sub";
    preview.textContent = item.answer_preview || "Sem resposta ideal cadastrada.";

    const tags = document.createElement("small");
    tags.textContent = `Flags: ${(item.expected_flags || []).join(", ") || "-"} • Estilo: ${(item.style_tags || []).join(", ") || "-"}`;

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

  if (els.personalityStatus) {
    els.personalityStatus.textContent = activeLabel;
  }
  if (els.personalityActiveLabel) {
    els.personalityActiveLabel.textContent = `Ativo: ${activeLabel}`;
  }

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

  if (!els.personalityStylesList) {
    return;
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
    description.textContent = style.description || "Sem descrição.";
    const action = buildActionButton(style.id === activeStyle ? "✓ Ativo" : "Usar este estilo", () => {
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
  if (els.diagnosticsErrorCount) {
    els.diagnosticsErrorCount.textContent = `${total} erro${total === 1 ? "" : "s"}`;
  }
  if (!els.diagnosticsErrorsList) {
    return;
  }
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
    header.className = "deck-head";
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
  if (valueEl) {
    valueEl.textContent = available ? value : "-";
  }
  if (detailEl) {
    detailEl.textContent = detail || (available ? "" : "Sem leitura.");
  }
  if (barEl) {
    const safePercent = available && Number.isFinite(Number(percent)) ? Math.max(0, Math.min(100, Number(percent))) : 0;
    barEl.style.width = `${safePercent}%`;
  }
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
    detail: `${formatBytes(memory.used_bytes)} de ${formatBytes(memory.total_bytes)}`,
  });

  const disk = payload.disk || {};
  const diskRate = `L: ${formatRate(disk.read_bytes_per_sec)} • E: ${formatRate(disk.write_bytes_per_sec)}`;
  setMetric(els.diskMetricValue, els.diskMetricBar, els.diskMetricDetail, {
    available: Boolean(disk.available),
    percent: disk.percent,
    value: formatPercent(disk.percent),
    detail: `${formatBytes(disk.used_bytes)} de ${formatBytes(disk.total_bytes)} • ${diskRate}`,
  });

  const gpu = payload.gpu || {};
  setMetric(els.gpuMetricValue, els.gpuMetricBar, els.gpuMetricDetail, {
    available: Boolean(gpu.available),
    percent: gpu.percent,
    value: formatPercent(gpu.percent),
    detail: gpu.name || gpu.source || "Disponível",
  });

  const temperature = payload.temperature || {};
  const tempValue = Number(temperature.celsius);
  setMetric(els.tempMetricValue, els.tempMetricBar, els.tempMetricDetail, {
    available: Boolean(temperature.available),
    percent: Number.isFinite(tempValue) ? Math.min(100, Math.max(0, tempValue)) : 0,
    value: Number.isFinite(tempValue) ? `${tempValue.toFixed(1)}°C` : "-",
    detail: temperature.max_celsius ? `Pico: ${Number(temperature.max_celsius).toFixed(1)}°C` : temperature.source || "",
  });

  const network = payload.network || {};
  const received = Number(network.received_bytes_per_sec || 0);
  const sent = Number(network.sent_bytes_per_sec || 0);
  setMetric(els.netMetricValue, els.netMetricBar, els.netMetricDetail, {
    available: Boolean(network.available),
    percent: Math.min(100, ((received + sent) / (10 * 1024 * 1024)) * 100),
    value: `${formatRate(received)}`,
    detail: `↓ ${formatRate(received)} • ↑ ${formatRate(sent)}`,
  });

  const updated = payload.timestamp ? new Date(Number(payload.timestamp) * 1000) : new Date();
  if (els.systemMetricsUpdated) {
    els.systemMetricsUpdated.textContent = `Atualizado às ${updated.toLocaleTimeString("pt-BR")}`;
  }
  const notes = Array.isArray(payload.notes) ? payload.notes : [];
  if (els.systemMetricsNotes) {
    els.systemMetricsNotes.innerHTML = "";
    els.systemMetricsNotes.classList.toggle("empty-state", notes.length === 0);
    if (!notes.length) {
      els.systemMetricsNotes.textContent = "Sem observações no momento.";
      return;
    }
    notes.forEach((note) => {
      const item = document.createElement("p");
      item.textContent = note;
      els.systemMetricsNotes.appendChild(item);
    });
  }
}

function renderSessions() {
  if (!els.sessionsList) {
    return;
  }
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
    title.textContent = session.title || "Nova Conversa";
    const preview = document.createElement("small");
    preview.textContent = lastTurn.slice(0, 120);
    openButton.append(title, preview);
    openButton.addEventListener("click", () => {
      loadSession(session.id);
      setActiveTab("chat");
    });

    const actions = document.createElement("div");
    actions.className = "session-actions";
    const deleteButton = buildActionButton("Excluir", () => deleteSession(session.id || ""));
    deleteButton.classList.add("danger-btn");
    actions.appendChild(deleteButton);

    wrapper.append(openButton, actions);
    els.sessionsList.appendChild(wrapper);
  });
}

function renderPlugins() {
  if (!els.pluginsList) {
    return;
  }
  els.pluginsList.innerHTML = "";
  state.plugins.forEach((plugin) => {
    const wrapper = document.createElement("div");
    wrapper.className = "plugin-item";
    wrapper.innerHTML = `
      <div class="plugin-row">
        <div>
          <strong>${plugin.display_name}</strong>
          <small>${plugin.kind} • ${plugin.safety_level}</small>
          <div class="composer-shortcuts" style="margin-top: 8px;">
            ${plugin.capabilities.map((c) => `<span class="badge-tag">${c}</span>`).join(" ")}
          </div>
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

  const activeCount = state.plugins.filter((item) => item.enabled).length;
  const countStr = `${activeCount}/${state.plugins.length}`;
  if (els.pluginCount) {
    els.pluginCount.textContent = countStr;
  }
  if (els.sidebarPluginCount) {
    els.sidebarPluginCount.textContent = countStr;
  }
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
    if (els.musicMessage) {
      els.musicMessage.textContent = response.message || "Fila reordenada.";
    }
    renderMusic(response.snapshot || state.music);
  } catch (error) {
    if (els.musicMessage) {
      els.musicMessage.textContent = `Falha ao reordenar fila: ${error.message}`;
    }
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
  if (!els.musicQueue) {
    return;
  }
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
    title.textContent = `${String(index + 1).padStart(2, "0")} • ${item.titulo_original || item.titulo || "-"}`;
    const meta = document.createElement("small");
    meta.textContent = [item.artista, item.origem].filter(Boolean).join(" • ") || "sem origem";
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
  if (!els.musicHistory) {
    return;
  }
  els.musicHistory.innerHTML = "";
  els.musicHistory.classList.toggle("empty-state", history.length === 0);
  if (!history.length) {
    els.musicHistory.textContent = "Histórico vazio.";
    return;
  }
  history.forEach((item) => {
    const wrapper = document.createElement("div");
    wrapper.className = "music-item";
    const title = document.createElement("strong");
    const trackName = item.titulo_original || item.titulo || "-";
    title.textContent = trackName;
    const meta = document.createElement("small");
    meta.textContent = `${item.motivo || "evento"} • ${item.origem || "desconhecida"}`;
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
  if (!els.musicDownloads) {
    return;
  }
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
    const meta = document.createElement("small");
    meta.textContent = `${item.kind || "download"}${item.in_progress ? " • baixando..." : ""}`;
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

  if (els.musicLibraryRoots) {
    els.musicLibraryRoots.innerHTML = "";
    roots.forEach((root) => {
      const button = buildActionButton(root.label || root.id || "Pasta", () => openMusicLibrary(root.path || ""));
      if ((root.path || "") === currentPath) {
        button.disabled = true;
      }
      els.musicLibraryRoots.appendChild(button);
    });
  }

  if (els.musicLibraryPath && document.activeElement !== els.musicLibraryPath) {
    els.musicLibraryPath.value = currentPath;
  }
  if (els.musicLibraryCurrent) {
    els.musicLibraryCurrent.textContent = currentPath || "Sem pasta aberta";
  }
  if (els.musicLibraryUpBtn) {
    els.musicLibraryUpBtn.disabled = !payload?.parent_path;
  }

  if (!els.musicLibraryList) {
    return;
  }
  els.musicLibraryList.innerHTML = "";
  els.musicLibraryList.classList.toggle("empty-state", items.length === 0);
  if (!items.length) {
    els.musicLibraryList.textContent = payload?.message || "Nenhum arquivo de áudio ou playlist encontrado nesta pasta.";
    return;
  }

  items.forEach((item) => {
    const wrapper = document.createElement("div");
    wrapper.className = "music-item";
    const kindLabel =
      item.kind === "directory"
        ? "📁 Pasta"
        : item.kind === "playlist"
          ? "📜 Playlist"
          : "🎵 Áudio";
    const title = document.createElement("strong");
    title.textContent = item.name || "-";
    const meta = document.createElement("small");
    meta.textContent = kindLabel;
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
    wrapper.append(title, meta, actions);
    els.musicLibraryList.appendChild(wrapper);
  });
}

function updateMiniPlayer(snapshot) {
  if (!els.floatingMiniPlayer) {
    return;
  }
  const hasTrack = Boolean(snapshot?.has_current && snapshot?.current_track);
  const isPlaying = snapshot?.state === "tocando";
  const trackName = snapshot?.current_track || "Nenhuma faixa";
  const artistName = snapshot?.artist || (hasTrack ? "Mídia Local" : "Assistente Virtual");

  if (els.miniPlayerTitle) {
    els.miniPlayerTitle.textContent = trackName;
  }
  if (els.miniPlayerArtist) {
    els.miniPlayerArtist.textContent = artistName;
  }
  if (els.miniPlayerPlayPauseBtn) {
    els.miniPlayerPlayPauseBtn.textContent = isPlaying ? "⏸️" : "▶️";
    els.miniPlayerPlayPauseBtn.dataset.musicCommand = isPlaying ? "pausar" : "continuar";
    els.miniPlayerPlayPauseBtn.title = isPlaying ? "Pausar" : "Continuar";
  }

  // Sidebar badge sync
  if (els.sidebarMusicPlayingBadge) {
    els.sidebarMusicPlayingBadge.classList.toggle("hidden", !isPlaying);
  }

  // Vinyl disc spin animation sync
  const vinylRecord = document.querySelector(".vinyl-record");
  const waveBars = document.querySelector(".sound-wave-bars");
  if (vinylRecord) {
    vinylRecord.classList.toggle("playing", isPlaying);
  }
  if (waveBars) {
    waveBars.classList.toggle("active", isPlaying);
  }

  // Show floating bar if has track and user didn't dismiss it, and we are not in music tab
  const shouldShow = hasTrack && !state.miniPlayerDismissed && state.activeTab !== "music";
  els.floatingMiniPlayer.classList.toggle("hidden", !shouldShow);
}

function renderMusic(snapshot) {
  state.music = snapshot || {};
  const pluginEnabled = Boolean(snapshot?.plugin_enabled);
  const bridgeAvailable = Boolean(snapshot?.bridge_available);
  const currentTrack = snapshot?.current_track || "Nenhuma faixa ativa";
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

  if (els.musicPluginBadge) {
    els.musicPluginBadge.textContent = pluginEnabled ? "Plugin Ativo" : "Plugin Desligado";
  }
  if (els.musicState) {
    els.musicState.textContent = snapshot?.state || "Parado";
  }
  if (els.musicTrack) {
    els.musicTrack.textContent = artist ? `${currentTrack} - ${artist}` : currentTrack;
  }
  if (els.musicVolume) {
    els.musicVolume.textContent = `${volumePercent}%`;
  }
  if (els.musicBackend) {
    els.musicBackend.textContent = snapshot?.playback_backend || "-";
  }
  if (els.musicOutput) {
    els.musicOutput.textContent = snapshot?.output_device_label || "Padrão";
  }
  if (els.musicVolumeValue) {
    els.musicVolumeValue.textContent = `${volumePercent}%`;
  }
  if (els.musicQueueCount) {
    els.musicQueueCount.textContent = `${queue.length} itens`;
  }
  if (els.musicHistoryCount) {
    els.musicHistoryCount.textContent = `${history.length} itens`;
  }
  if (els.musicDownloadsCount) {
    els.musicDownloadsCount.textContent = `${pendingDownloads.length} itens`;
  }

  if (els.musicVolumeSlider && document.activeElement !== els.musicVolumeSlider) {
    els.musicVolumeSlider.value = String(volumePercent);
  }
  paintMusicProgress(positionMs, durationMs, canSeek);
  if (els.musicProgressStatus) {
    els.musicProgressStatus.textContent = canSeek
      ? "Reproduzindo com seek habilitado"
      : progressAvailable
        ? "Progresso contínuo"
        : snapshot?.has_current
          ? "Áudio ativo"
          : "Aguardando comando de música";
  }
  if (els.musicProgress) {
    els.musicProgress.disabled = !canSeek;
  }
  if (els.musicSeekBtn) {
    els.musicSeekBtn.disabled = !canSeek;
  }
  startMusicProgressTimer(snapshot, progressAvailable, canSeek);
  syncBrowserAudio(snapshot);
  updateMiniPlayer(snapshot);

  if (els.musicMessage) {
    if (!bridgeAvailable) {
      els.musicMessage.innerHTML = "O motor legado de música não foi encontrado neste runtime. Verifique a pasta <code>legacy_snapshot</code>.";
    } else if (!pluginEnabled) {
      els.musicMessage.innerHTML = "Ative o plugin <code>music_media</code> na lista de plugins para usar os comandos de música.";
    } else if (snapshot?.awaiting_auto_mode) {
      els.musicMessage.textContent = 'A fila terminou. Use "Sim" para ativar o modo automático ou "Não" para recusar.';
    } else {
      els.musicMessage.textContent = "Comandos de música prontos para execução.";
    }
  }

  renderQueue(queue);
  renderHistory(history);
  renderDownloads(pendingDownloads);
}

async function refreshStatus() {
  try {
    const payload = await api("/status");
    if (els.apiStatus) {
      els.apiStatus.textContent = "Online";
      els.apiStatus.className = "api-pill";
    }
    renderNetworkAccess(payload.api || {});

    const isLoaded = Boolean(payload.provider.loaded);
    if (els.modelStatus) {
      els.modelStatus.textContent = isLoaded
        ? `${payload.provider.model_name} (Ativo)`
        : `${payload.provider.model_name} (Desligado)`;
    }
    if (els.modelIndicatorBadge) {
      els.modelIndicatorBadge.className = isLoaded ? "status-indicator-dot online" : "status-indicator-dot offline";
    }
    if (els.userStatusDot) {
      els.userStatusDot.className = isLoaded ? "status-indicator-dot online" : "status-indicator-dot offline";
    }

    if (els.sessionStatus) {
      els.sessionStatus.textContent = state.sessionId || payload.sessions.last_session_id || "Sem sessão";
    }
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
    if (els.apiStatus) {
      els.apiStatus.textContent = "Offline";
      els.apiStatus.className = "mode-pill";
    }
    if (els.modelIndicatorBadge) {
      els.modelIndicatorBadge.className = "status-indicator-dot offline";
    }
    renderNetworkAccess({
      firewall_hint: "A API não respondeu. Verifique se o servidor está rodando e se a porta 8765 está liberada.",
    });
    toast(`Falha ao atualizar status: ${error.message}`);
  }
}

async function startNewSession() {
  try {
    const created = await api("/session/start", {
      method: "POST",
      body: JSON.stringify({ title: "Nova Conversa" }),
    });
    state.sessionId = created.session_id;
    await loadSessions();
    setActiveTab("chat");
    toast("Nova conversa iniciada.");
  } catch (error) {
    toast(`Falha ao criar nova sessão: ${error.message}`);
  }
}

async function loadSessions() {
  state.sessions = await api("/session/list");
  if (!state.sessions.length) {
    const created = await api("/session/start", {
      method: "POST",
      body: JSON.stringify({ title: "Nova Conversa" }),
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
  if (els.sessionStatus) {
    els.sessionStatus.textContent = state.sessionId;
  }
  if (els.chatTitle) {
    els.chatTitle.textContent = payload.title || "Conversa Ativa";
  }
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
  if (!window.confirm(`Excluir "${title}"? Esta ação não pode ser desfeita.`)) {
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
    toast(`Falha ao remover conversa: ${error.message}`);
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
    if (els.knowledgeList) {
      els.knowledgeList.textContent = `Falha ao carregar memória: ${error.message}`;
      els.knowledgeList.classList.add("empty-state");
    }
  }
}

async function loadDocuments() {
  try {
    const payload = await api("/documents");
    renderDocuments(payload);
  } catch (error) {
    if (els.documentsList) {
      els.documentsList.textContent = `Falha ao carregar PDFs: ${error.message}`;
      els.documentsList.classList.add("empty-state");
    }
  }
}

async function loadTrainingStatus() {
  try {
    const payload = await api("/training/model/status");
    renderTrainingStatus(payload);
  } catch (error) {
    if (els.trainingStatus) {
      els.trainingStatus.textContent = `Falha ao carregar status do treino: ${error.message}`;
      els.trainingStatus.classList.add("empty-state");
    }
  }
}

async function loadTrainingExamples(query = els.trainingSearchInput.value.trim()) {
  const suffix = query ? `?query=${encodeURIComponent(query)}` : "";
  try {
    const payload = await api(`/training/examples${suffix}`);
    renderTrainingExamples(payload);
    renderTrainingStatus({ ...state.trainingStatus, counts: payload.counts || state.trainingStatus.counts || {} });
  } catch (error) {
    if (els.trainingList) {
      els.trainingList.textContent = `Falha ao carregar treino: ${error.message}`;
      els.trainingList.classList.add("empty-state");
    }
  }
}

async function loadPersonality() {
  try {
    const payload = await api("/personality");
    renderPersonality(payload);
  } catch (error) {
    recordClientError("personality_load", error);
    if (els.personalityStylesList) {
      els.personalityStylesList.textContent = `Falha ao carregar estilos: ${error.message}`;
      els.personalityStylesList.classList.add("empty-state");
    }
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
    toast(response.message || "Estilo atualizado com sucesso.");
    renderPersonality(response.personality || state.personality);
    await refreshStatus();
  } catch (error) {
    recordClientError("personality_save", error, { active_style: activeStyle });
    toast(`Falha ao salvar estilo: ${error.message}`);
  } finally {
    els.personalitySaveBtn.disabled = false;
  }
}

async function copyText(text, successMessage = "Copiado para a área de transferência.") {
  try {
    await navigator.clipboard.writeText(text);
    toast(successMessage);
  } catch (error) {
    recordClientError("clipboard", error, { text_preview: String(text || "").slice(0, 200) });
    toast("Não consegui copiar automaticamente. Selecione o texto manualmente.");
  }
}

async function loadDiagnosticsErrors() {
  try {
    const payload = await api("/diagnostics/errors?limit=100");
    renderDiagnosticsErrors(payload);
  } catch (error) {
    if (els.diagnosticsErrorsList) {
      els.diagnosticsErrorsList.textContent = `Falha ao carregar erros: ${error.message}`;
      els.diagnosticsErrorsList.classList.add("empty-state");
    }
  }
}

async function copyVisibleErrors() {
  if (!state.diagnosticsErrors.length) {
    toast("Não há erros registrados para copiar.");
    return;
  }
  await copyText(state.diagnosticsErrors.map(diagnosticsErrorText).join("\n\n---\n\n"), "Logs de erros copiados.");
}

async function clearDiagnosticsErrors(olderThanDays = null) {
  const message =
    olderThanDays === null
      ? "Limpar todo o histórico de diagnósticos?"
      : `Apagar erros com mais de ${olderThanDays} dia(s)?`;
  if (!window.confirm(message)) {
    return;
  }
  const suffix = olderThanDays === null ? "" : `?older_than_days=${encodeURIComponent(olderThanDays)}`;
  try {
    const payload = await api(`/diagnostics/errors${suffix}`, { method: "DELETE" });
    toast(payload.message || "Histórico atualizado.");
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
    if (els.systemMetricsUpdated) {
      els.systemMetricsUpdated.textContent = "Falha na leitura";
    }
    if (els.systemMetricsNotes) {
      els.systemMetricsNotes.textContent = `Falha ao carregar telemetria: ${error.message}`;
      els.systemMetricsNotes.classList.add("empty-state");
    }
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
    if (els.musicMessage) {
      els.musicMessage.textContent = `Falha ao atualizar música: ${error.message}`;
    }
  }
}

async function openMusicLibrary(path = "") {
  const query = path ? `?path=${encodeURIComponent(path)}` : "";
  try {
    const payload = await api(`/music/library${query}`);
    renderMusicLibrary(payload);
  } catch (error) {
    if (els.musicLibraryList) {
      els.musicLibraryList.textContent = `Falha ao abrir pasta: ${error.message}`;
      els.musicLibraryList.classList.add("empty-state");
    }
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
    if (els.musicMessage) {
      els.musicMessage.textContent = response.message || "Faixa local enviada para a fila.";
    }
    renderMusic(response.snapshot || state.music);
    if (state.musicLibrary?.current_path) {
      await refreshMusicLibraryCurrent();
    }
  } catch (error) {
    if (els.musicMessage) {
      els.musicMessage.textContent = `Falha ao adicionar caminho local: ${error.message}`;
    }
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
    toast(`Falha ao atualizar memória: ${error.message}`);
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
    toast(`Falha ao remover memória: ${error.message}`);
  }
}

async function uploadDocument(event) {
  event.preventDefault();
  const file = els.documentsUploadInput.files?.[0];
  if (!file) {
    toast("Escolha um arquivo PDF para importar.");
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
    toast(response.message || "PDF importado e indexado.");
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
    toast(response.message || "PDF removido da biblioteca.");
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
    toast("Digite a pergunta exemplo antes de salvar.");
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
    toast(response.message || "Exemplo de treino salvo com sucesso.");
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
    toast(response.message || "Roteador auxiliar treinado com sucesso!");
    renderTrainingStatus(response.status || state.trainingStatus);
    await loadTrainingExamples(els.trainingSearchInput.value.trim());
  } catch (error) {
    toast(`Falha ao treinar roteador: ${error.message}`);
  } finally {
    els.trainingTrainBtn.disabled = false;
  }
}

async function sendMessage(event) {
  if (event) {
    event.preventDefault();
  }
  const isGenerating = [
    GENERATION_STATES.PROCESSING,
    GENERATION_STATES.SEARCHING,
    GENERATION_STATES.GENERATING,
    GENERATION_STATES.VALIDATING,
  ].includes(state.generationState);

  if (isGenerating) {
    cancelCurrentGeneration();
    return;
  }

  const message = els.messageInput.value.trim();
  if (!message) {
    return;
  }
  state.chatQueue.push({ message });
  renderMessage("user", message);
  els.messageInput.value = "";
  els.messageInput.style.height = "auto";
  processChatQueue();
}

async function refreshChatAfterResponse() {
  try {
    await refreshStatus();
    await loadKnowledgeEntries(els.knowledgeSearchInput?.value?.trim() || "");
    state.sessions = await api("/session/list");
    renderSessions();
  } catch (error) {
    toast(`Resposta concluída, mas falhei ao atualizar painéis: ${error.message}`);
  }
}

function createThinkingMessageElement() {
  const node = els.messageTemplate.content.firstElementChild.cloneNode(true);
  node.classList.add("assistant", "thinking-active");

  const avatar = node.querySelector(".bubble-avatar");
  if (avatar) {
    avatar.textContent = "✦";
    avatar.classList.add("sparkle-icon");
  }

  const roleLabel = node.querySelector(".bubble-role");
  if (roleLabel) {
    roleLabel.textContent = "Assistente Virtual";
  }

  const timeLabel = node.querySelector(".bubble-time");
  if (timeLabel) {
    timeLabel.textContent = new Date().toLocaleTimeString("pt-BR", { hour: "2-digit", minute: "2-digit" });
  }

  const textContainer = node.querySelector(".bubble-text");
  textContainer.innerHTML = "";

  const thinkingCard = document.createElement("div");
  thinkingCard.className = "ai-thinking-card";

  const pill = document.createElement("div");
  pill.className = "ai-working-pill";
  pill.setAttribute("tabindex", "0");
  pill.setAttribute("role", "button");
  pill.setAttribute("aria-label", "Ver etapas em andamento da IA");

  const loaderIcon = document.createElement("div");
  loaderIcon.className = "ai-loader-icon";
  loaderIcon.innerHTML = `
    <div class="ai-pulse-dots">
      <span></span><span></span><span></span>
    </div>
  `;

  const statusLabel = document.createElement("span");
  statusLabel.className = "ai-status-label";
  statusLabel.textContent = "IA analisando a solicitação...";

  const chevron = document.createElement("span");
  chevron.className = "ai-pill-chevron";
  chevron.textContent = "▾";

  pill.append(loaderIcon, statusLabel, chevron);

  const popover = document.createElement("div");
  popover.className = "ai-steps-popover hidden";

  const popoverHeader = document.createElement("div");
  popoverHeader.className = "ai-popover-header";
  popoverHeader.innerHTML = `
    <div class="ai-popover-title">
      <span>✦</span>
      <span>Etapas da IA</span>
    </div>
    <span class="ai-popover-count">1 etapa</span>
  `;

  const timeline = document.createElement("div");
  timeline.className = "ai-steps-timeline";

  popover.append(popoverHeader, timeline);
  thinkingCard.append(pill, popover);
  textContainer.appendChild(thinkingCard);

  const streamingBox = document.createElement("div");
  streamingBox.className = "ai-streaming-body hidden";
  textContainer.appendChild(streamingBox);

  let isHovered = false;
  let isPinned = false;

  function updatePopoverVisibility() {
    popover.classList.toggle("hidden", !(isHovered || isPinned));
    pill.classList.toggle("open", isHovered || isPinned);
  }

  pill.addEventListener("mouseenter", () => {
    isHovered = true;
    updatePopoverVisibility();
  });
  pill.addEventListener("mouseleave", () => {
    isHovered = false;
    updatePopoverVisibility();
  });
  pill.addEventListener("click", (e) => {
    e.stopPropagation();
    isPinned = !isPinned;
    updatePopoverVisibility();
  });
  document.addEventListener("click", (e) => {
    if (!thinkingCard.contains(e.target) && isPinned) {
      isPinned = false;
      updatePopoverVisibility();
    }
  });

  els.chatFeed.appendChild(node);
  updateHeroWelcomeVisibility();
  smoothScrollToBottom(true);

  const recordedSteps = [];
  let accumulatedTokens = "";

  function addStep(step) {
    recordedSteps.push(step);
    const stage = String(step.stage || "").toLowerCase();
    const label = step.label || "Processando...";
    statusLabel.textContent = label;

    if (stage === "generating") {
      setGenerationState(GENERATION_STATES.GENERATING, label);
    } else if (stage === "validating") {
      setGenerationState(GENERATION_STATES.VALIDATING, label);
    } else if (stage.includes("evidence") || stage.includes("search") || stage.includes("doc") || stage.includes("web") || stage.includes("plugin")) {
      setGenerationState(GENERATION_STATES.SEARCHING, label);
    } else {
      setGenerationState(GENERATION_STATES.PROCESSING, label);
    }

    const countEl = popoverHeader.querySelector(".ai-popover-count");
    if (countEl) {
      countEl.textContent = `${recordedSteps.length} etapa${recordedSteps.length === 1 ? "" : "s"}`;
    }

    timeline.querySelectorAll(".ai-step-item").forEach((item) => {
      item.classList.remove("active");
      item.classList.add("completed");
      const icon = item.querySelector(".ai-step-icon");
      if (icon) icon.textContent = "✓";
    });

    const item = document.createElement("div");
    item.className = "ai-step-item active";

    const icon = document.createElement("div");
    icon.className = "ai-step-icon";
    icon.textContent = "⏳";

    const body = document.createElement("div");
    body.className = "ai-step-body";

    const labelEl = document.createElement("span");
    labelEl.className = "ai-step-label";
    labelEl.textContent = label;

    const detailEl = document.createElement("span");
    detailEl.className = "ai-step-detail";
    detailEl.textContent = step.detail || "";

    body.append(labelEl, detailEl);
    item.append(icon, body);
    timeline.appendChild(item);

    timeline.scrollTop = timeline.scrollHeight;
    smoothScrollToBottom();
  }

  function onToken(tokenText) {
    if (!tokenText) {
      return;
    }
    accumulatedTokens += tokenText;
    setGenerationState(GENERATION_STATES.GENERATING, "Gerando resposta...");
    statusLabel.textContent = "Gerando resposta...";

    const cleanText = stripThinkTags(accumulatedTokens);
    streamingBox.classList.remove("hidden");
    streamingBox.classList.add("active-cursor");
    streamingBox.textContent = cleanText;

    smoothScrollToBottom();
  }

  function finish(finalResult) {
    setGenerationState(GENERATION_STATES.COMPLETED);
    node.classList.remove("thinking-active");
    textContainer.innerHTML = "";

    if (recordedSteps.length > 1) {
      const toolsBadge = document.createElement("button");
      toolsBadge.type = "button";
      toolsBadge.className = "ai-tools-used-badge";
      toolsBadge.innerHTML = `<span class="badge-icon">✦</span> ${recordedSteps.length} etapas executadas <span class="ai-pill-chevron">▾</span>`;

      const staticPopover = document.createElement("div");
      staticPopover.className = "ai-steps-popover hidden";
      staticPopover.innerHTML = `
        <div class="ai-popover-header">
          <div class="ai-popover-title"><span>✓</span><span>Histórico de Execução</span></div>
          <span class="ai-popover-count">${recordedSteps.length} etapas</span>
        </div>
      `;
      const staticTimeline = document.createElement("div");
      staticTimeline.className = "ai-steps-timeline";
      recordedSteps.forEach((s) => {
        const row = document.createElement("div");
        row.className = "ai-step-item completed";
        const iconWrap = document.createElement("div");
        iconWrap.className = "ai-step-icon";
        iconWrap.textContent = "✓";
        const bodyWrap = document.createElement("div");
        bodyWrap.className = "ai-step-body";
        const labelWrap = document.createElement("span");
        labelWrap.className = "ai-step-label";
        labelWrap.textContent = s.label || "Etapa";
        const detailWrap = document.createElement("span");
        detailWrap.className = "ai-step-detail";
        detailWrap.textContent = s.detail || "";
        bodyWrap.append(labelWrap, detailWrap);
        row.append(iconWrap, bodyWrap);
        staticTimeline.appendChild(row);
      });
      staticPopover.appendChild(staticTimeline);

      let badgeOpen = false;
      toolsBadge.addEventListener("click", (e) => {
        e.stopPropagation();
        badgeOpen = !badgeOpen;
        staticPopover.classList.toggle("hidden", !badgeOpen);
      });
      document.addEventListener("click", (e) => {
        if (!toolsBadge.contains(e.target) && !staticPopover.contains(e.target) && badgeOpen) {
          badgeOpen = false;
          staticPopover.classList.add("hidden");
        }
      });

      const badgeWrap = document.createElement("div");
      badgeWrap.style.position = "relative";
      badgeWrap.style.display = "inline-block";
      badgeWrap.style.width = "100%";
      badgeWrap.append(toolsBadge, staticPopover);
      textContainer.appendChild(badgeWrap);
    }

    const rawAnswer = finalResult.answer || "";
    const cleanAnswer = stripThinkTags(rawAnswer) || "Não foi possível gerar uma resposta desta vez. Tente novamente.";
    textContainer.appendChild(renderMarkdown(cleanAnswer));

    const meta = node.querySelector(".bubble-meta");
    const metaLabel = describeCacheOrigin(finalResult.cache_origin || "");
    if (metaLabel && meta) {
      meta.textContent = metaLabel;
      meta.classList.remove("hidden");
    }

    const sourcesRoot = node.querySelector(".bubble-sources");
    if (sourcesRoot && Array.isArray(finalResult.sources) && finalResult.sources.length) {
      finalResult.sources.forEach((source) => {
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
    }

    if (finalResult.assistant_turn_id) {
      node.querySelector(".bubble-body-col").appendChild(buildFeedbackControls(finalResult.assistant_turn_id, {}));
    }

    smoothScrollToBottom(true);
  }

  function fail(errorMessage) {
    setGenerationState(GENERATION_STATES.ERROR);
    node.classList.remove("thinking-active");
    textContainer.innerHTML = "";

    const cleanTokens = stripThinkTags(accumulatedTokens);
    if (cleanTokens) {
      const partialP = document.createElement("div");
      partialP.className = "ai-streaming-body";
      partialP.textContent = cleanTokens;
      textContainer.appendChild(partialP);
    }

    const errorP = document.createElement("p");
    errorP.className = "diagnostics-message";
    errorP.textContent = `Não foi possível concluir a resposta: ${errorMessage || "Erro durante o processamento."}`;
    textContainer.appendChild(errorP);

    smoothScrollToBottom(true);
  }

  function cancel() {
    setGenerationState(GENERATION_STATES.CANCELLED);
    node.classList.remove("thinking-active");
    textContainer.innerHTML = "";

    const cleanTokens = stripThinkTags(accumulatedTokens);
    if (cleanTokens) {
      const partialP = document.createElement("div");
      partialP.className = "ai-streaming-body";
      partialP.textContent = cleanTokens;
      textContainer.appendChild(partialP);
    }

    const cancelNotice = document.createElement("div");
    cancelNotice.className = "ai-interrupted-notice";
    cancelNotice.textContent = "⏹ Resposta interrompida pelo usuário.";
    textContainer.appendChild(cancelNotice);

    smoothScrollToBottom(true);
  }

  return { addStep, onToken, finish, fail, cancel };
}

async function executeChatStream(userMessage, onStep, onToken, signal) {
  try {
    const response = await fetch("/chat/stream", {
      method: "POST",
      headers: { "Content-Type": "application/json" },
      body: JSON.stringify({ session_id: state.sessionId || null, message: userMessage }),
      signal,
    });

    if (!response.ok || !response.body) {
      throw new Error(`Falha no stream: HTTP ${response.status}`);
    }

    const reader = response.body.getReader();
    const decoder = new TextDecoder("utf-8");
    let buffer = "";
    let finalResult = null;

    while (true) {
      if (signal && signal.aborted) {
        throw new DOMException("Aborted", "AbortError");
      }
      const { done, value } = await reader.read();
      if (done) {
        break;
      }
      buffer += decoder.decode(value, { stream: true });

      const blocks = buffer.split("\n\n");
      buffer = blocks.pop() || "";

      for (const block of blocks) {
        if (!block.trim()) {
          continue;
        }
        let eventType = "message";
        let dataStr = "";
        const lines = block.split("\n");
        for (const line of lines) {
          if (line.startsWith("event: ")) {
            eventType = line.slice(7).trim();
          } else if (line.startsWith("data: ")) {
            dataStr = line.slice(6).trim();
          }
        }
        if (dataStr) {
          try {
            const data = JSON.parse(dataStr);
            if (eventType === "step") {
              if (onStep) {
                onStep(data);
              }
            } else if (eventType === "token") {
              if (onToken && data.text) {
                onToken(data.text);
              }
            } else if (eventType === "result") {
              finalResult = data;
            } else if (eventType === "error") {
              throw new Error(data.message || "Erro durante o processamento.");
            }
          } catch (jsonErr) {
            if (eventType === "error") {
              throw jsonErr;
            }
          }
        }
      }
    }

    if (finalResult) {
      return finalResult;
    }
    throw new Error("Stream encerrado sem resposta.");
  } catch (streamError) {
    if (streamError.name === "AbortError") {
      throw streamError;
    }
    if (onStep) {
      onStep({ stage: "fallback", label: "Consultando assistente...", detail: "Executando requisição direta" });
    }
    const fallbackPayload = await api("/chat/message", {
      method: "POST",
      body: JSON.stringify({ session_id: state.sessionId || null, message: userMessage }),
      signal,
    });
    return fallbackPayload;
  }
}

async function processChatQueue() {
  if (state.chatQueueRunning) {
    return;
  }
  state.chatQueueRunning = true;
  try {
    while (state.chatQueue.length) {
      const item = state.chatQueue.shift();
      const abortController = new AbortController();
      state.activeAbortController = abortController;

      setGenerationState(GENERATION_STATES.PROCESSING, "Iniciando processamento...");
      const thinking = createThinkingMessageElement();
      state.currentThinkingHandle = thinking;
      thinking.addStep({
        stage: "start",
        label: "Analisando a solicitação...",
        detail: "Iniciando processamento da IA",
      });

      try {
        const payload = await executeChatStream(
          item.message,
          (step) => {
            thinking.addStep(step);
          },
          (token) => {
            thinking.onToken(token);
          },
          abortController.signal,
        );

        state.sessionId = payload.session_id;
        thinking.finish(payload);

        if (payload.cache_origin === "stable_store") {
          setGenerationState(GENERATION_STATES.IDLE, "Resposta da memória estável.");
        } else if (payload.cache_origin === "memory_cache") {
          setGenerationState(GENERATION_STATES.IDLE, "Resposta do cache de memória.");
        } else {
          setGenerationState(GENERATION_STATES.IDLE, "Resposta concluída ao vivo.");
        }
        await refreshChatAfterResponse();
      } catch (error) {
        if (error.name === "AbortError") {
          thinking.cancel();
          setGenerationState(GENERATION_STATES.CANCELLED, "Interrompido");
        } else {
          thinking.fail(error.message);
          setGenerationState(GENERATION_STATES.ERROR, "Falha ao responder.");
          toast(error.message);
        }
      } finally {
        state.activeAbortController = null;
        state.currentThinkingHandle = null;
      }
    }
  } finally {
    state.chatQueueRunning = false;
    setGenerationState(GENERATION_STATES.IDLE);
  }
}

async function sendMusicCommand(command) {
  const payload = (command || els.musicCommandInput.value || "").trim();
  if (!payload) {
    return;
  }
  if (els.musicSendBtn) {
    els.musicSendBtn.disabled = true;
  }
  if (els.musicMessage) {
    els.musicMessage.textContent = "Executando comando de música...";
  }
  try {
    const response = await api("/music/command", {
      method: "POST",
      body: JSON.stringify({ command: payload }),
    });
    if (els.musicMessage) {
      els.musicMessage.textContent = response.message || "Comando executado.";
    }
    if (response.snapshot) {
      renderMusic(response.snapshot);
    } else {
      await refreshMusicStatus();
    }
    if (state.musicLibrary?.current_path) {
      await refreshMusicLibraryCurrent();
    }
    if (!command && els.musicCommandInput) {
      els.musicCommandInput.value = "";
    }
  } catch (error) {
    if (els.musicMessage) {
      els.musicMessage.textContent = `Falha ao executar comando: ${error.message}`;
    }
  } finally {
    if (els.musicSendBtn) {
      els.musicSendBtn.disabled = false;
    }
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
    if (els.musicMessage) {
      els.musicMessage.textContent = response.message || "Item removido da fila.";
    }
    renderMusic(response.snapshot || state.music);
  } catch (error) {
    if (els.musicMessage) {
      els.musicMessage.textContent = `Falha ao remover item da fila: ${error.message}`;
    }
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
    if (els.musicMessage) {
      els.musicMessage.textContent = response.message || "Download removido.";
    }
    renderMusic(response.snapshot || state.music);
  } catch (error) {
    if (els.musicMessage) {
      els.musicMessage.textContent = `Falha ao remover download: ${error.message}`;
    }
  }
}

async function clearDownloads() {
  try {
    const response = await api("/music/downloads/clear", { method: "POST" });
    if (els.musicMessage) {
      els.musicMessage.textContent = response.message || "Downloads pendentes limpos.";
    }
    renderMusic(response.snapshot || state.music);
  } catch (error) {
    if (els.musicMessage) {
      els.musicMessage.textContent = `Falha ao limpar downloads: ${error.message}`;
    }
  }
}

async function setMusicVolume() {
  try {
    const response = await api("/music/volume", {
      method: "POST",
      body: JSON.stringify({ percent: Number(els.musicVolumeSlider.value) }),
    });
    if (els.musicMessage) {
      els.musicMessage.textContent = response.message || "Volume atualizado.";
    }
    renderMusic(response.snapshot || state.music);
  } catch (error) {
    if (els.musicMessage) {
      els.musicMessage.textContent = `Falha ao ajustar volume: ${error.message}`;
    }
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
    if (els.musicMessage) {
      els.musicMessage.textContent = response.message || "Posição atualizada.";
    }
    renderMusic(response.snapshot || state.music);
  } catch (error) {
    if (els.musicMessage) {
      els.musicMessage.textContent = `Falha ao ajustar posição: ${error.message}`;
    }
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
  toast(targetMode === "light" ? "Ativando Modo Leve..." : "Voltando ao Modo Normal...");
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
    recordClientError("unhandled_rejection", event.reason || "Promise rejeitada.");
  });

  // Tab navigation
  els.tabButtons.forEach((button) => {
    button.addEventListener("click", () => setActiveTab(button.dataset.tabTarget || FALLBACK_TAB));
  });

  // Mobile sidebar drawer
  if (els.sidebarOpenBtn) {
    els.sidebarOpenBtn.addEventListener("click", openMobileSidebar);
  }
  if (els.sidebarCloseBtn) {
    els.sidebarCloseBtn.addEventListener("click", closeMobileSidebar);
  }
  if (els.sidebarBackdrop) {
    els.sidebarBackdrop.addEventListener("click", closeMobileSidebar);
  }

  // Quick action buttons
  if (els.quickNewChatBtn) {
    els.quickNewChatBtn.addEventListener("click", startNewSession);
  }
  if (els.topbarNewSessionBtn) {
    els.topbarNewSessionBtn.addEventListener("click", startNewSession);
  }
  if (els.topbarHardwareBtn) {
    els.topbarHardwareBtn.addEventListener("click", () => setActiveTab("monitor"));
  }
  if (els.topbarMusicBtn) {
    els.topbarMusicBtn.addEventListener("click", () => setActiveTab("music"));
  }

  // Floating Mini Player Events
  if (els.miniPlayerOpenTabBtn) {
    els.miniPlayerOpenTabBtn.addEventListener("click", () => setActiveTab("music"));
  }
  if (els.miniPlayerAudioHereBtn) {
    els.miniPlayerAudioHereBtn.addEventListener("click", playBrowserAudioHere);
  }
  if (els.miniPlayerCloseBtn) {
    els.miniPlayerCloseBtn.addEventListener("click", () => {
      state.miniPlayerDismissed = true;
      if (els.floatingMiniPlayer) {
        els.floatingMiniPlayer.classList.add("hidden");
      }
    });
  }

  // Composer Quick Tool Buttons
  if (els.composerAttachPdfBtn) {
    els.composerAttachPdfBtn.addEventListener("click", () => {
      setActiveTab("documents");
      if (els.documentsUploadInput) {
        els.documentsUploadInput.click();
      }
    });
  }
  if (els.composerMusicShortcutBtn) {
    els.composerMusicShortcutBtn.addEventListener("click", () => {
      els.messageInput.value = "Tocar ";
      els.messageInput.focus();
    });
  }
  if (els.composerHardwareShortcutBtn) {
    els.composerHardwareShortcutBtn.addEventListener("click", () => {
      els.messageInput.value = "Como está o uso de hardware, CPU, RAM e temperatura do notebook?";
      els.messageInput.focus();
    });
  }

  // Auto-expanding textarea in composer
  if (els.messageInput) {
    els.messageInput.addEventListener("input", () => {
      els.messageInput.style.height = "auto";
      els.messageInput.style.height = `${Math.min(els.messageInput.scrollHeight, 180)}px`;
    });
  }

  // Keyboard shortcuts: Esc to stop generation, Ctrl+N for new chat
  window.addEventListener("keydown", (event) => {
    if (event.key === "Escape") {
      const isGenerating = [
        GENERATION_STATES.PROCESSING,
        GENERATION_STATES.SEARCHING,
        GENERATION_STATES.GENERATING,
        GENERATION_STATES.VALIDATING,
      ].includes(state.generationState);
      if (isGenerating) {
        event.preventDefault();
        cancelCurrentGeneration();
      }
    } else if ((event.ctrlKey || event.metaKey) && event.key.toLowerCase() === "n") {
      event.preventDefault();
      startNewSession();
    }
  });

  // Buttons & Form binds
  const refreshStatusEl = document.getElementById("refreshStatusBtn");
  if (refreshStatusEl) refreshStatusEl.addEventListener("click", refreshStatus);

  const refreshSessionsEl = document.getElementById("refreshSessionsBtn");
  if (refreshSessionsEl) refreshSessionsEl.addEventListener("click", loadSessions);

  const refreshPluginsEl = document.getElementById("refreshPluginsBtn");
  if (refreshPluginsEl) refreshPluginsEl.addEventListener("click", loadPlugins);

  const newSessionEl = document.getElementById("newSessionBtn");
  if (newSessionEl) newSessionEl.addEventListener("click", startNewSession);

  if (els.enableModelBtn) els.enableModelBtn.addEventListener("click", () => toggleModel(true));
  if (els.disableModelBtn) els.disableModelBtn.addEventListener("click", () => toggleModel(false));
  if (els.toggleLightModeBtn) els.toggleLightModeBtn.addEventListener("click", togglePerformanceMode);

  const composerEl = document.getElementById("composer");
  if (composerEl) composerEl.addEventListener("submit", sendMessage);

  if (els.messageInput) {
    els.messageInput.addEventListener("keydown", (event) => {
      if (event.key === "Enter" && !event.shiftKey) {
        event.preventDefault();
        composerEl.requestSubmit();
      }
    });
  }

  if (els.musicForm) {
    els.musicForm.addEventListener("submit", (event) => {
      event.preventDefault();
      sendMusicCommand();
    });
  }

  document.querySelectorAll("[data-music-command]").forEach((button) => {
    button.addEventListener("click", () => sendMusicCommand(button.dataset.musicCommand || ""));
  });

  if (els.musicVolumeSlider) {
    els.musicVolumeSlider.addEventListener("input", () => {
      if (els.musicVolumeValue) els.musicVolumeValue.textContent = `${els.musicVolumeSlider.value}%`;
    });
    els.musicVolumeSlider.addEventListener("change", setMusicVolume);
  }

  if (els.musicProgress) {
    els.musicProgress.addEventListener("input", () => {
      if (els.musicElapsed) els.musicElapsed.textContent = formatMs(Number(els.musicProgress.value));
    });
    els.musicProgress.addEventListener("change", seekMusic);
  }

  if (els.musicSeekBtn) els.musicSeekBtn.addEventListener("click", seekMusic);
  if (els.musicDownloadsClearBtn) els.musicDownloadsClearBtn.addEventListener("click", clearDownloads);
  if (els.musicBrowserAudioPlayBtn) els.musicBrowserAudioPlayBtn.addEventListener("click", playBrowserAudioHere);

  if (els.musicBrowserAudio) {
    els.musicBrowserAudio.addEventListener("play", () => {
      state.browserAudioWanted = true;
    });
    els.musicBrowserAudio.addEventListener("pause", () => {
      if (els.musicBrowserAudio.ended) {
        state.browserAudioWanted = false;
      }
    });
  }

  if (els.musicLibraryForm) {
    els.musicLibraryForm.addEventListener("submit", (event) => {
      event.preventDefault();
      openMusicLibrary(els.musicLibraryPath.value.trim());
    });
  }

  if (els.musicLibraryUpBtn) {
    els.musicLibraryUpBtn.addEventListener("click", () => {
      if (state.musicLibrary?.parent_path) {
        openMusicLibrary(state.musicLibrary.parent_path);
      }
    });
  }

  if (els.knowledgeSearchForm) {
    els.knowledgeSearchForm.addEventListener("submit", (event) => {
      event.preventDefault();
      loadKnowledgeEntries(els.knowledgeSearchInput.value.trim());
    });
  }

  if (els.knowledgeRefreshBtn) {
    els.knowledgeRefreshBtn.addEventListener("click", () => loadKnowledgeEntries(els.knowledgeSearchInput.value.trim()));
  }

  if (els.documentsUploadForm) {
    els.documentsUploadForm.addEventListener("submit", uploadDocument);
  }

  if (els.documentsRefreshBtn) {
    els.documentsRefreshBtn.addEventListener("click", loadDocuments);
  }

  if (els.trainingExampleForm) {
    els.trainingExampleForm.addEventListener("submit", createTrainingExample);
  }

  if (els.trainingSearchForm) {
    els.trainingSearchForm.addEventListener("submit", (event) => {
      event.preventDefault();
      loadTrainingExamples(els.trainingSearchInput.value.trim());
    });
  }

  if (els.trainingRefreshBtn) {
    els.trainingRefreshBtn.addEventListener("click", () => {
      loadTrainingStatus();
      loadTrainingExamples(els.trainingSearchInput.value.trim());
    });
  }

  if (els.trainingTrainBtn) {
    els.trainingTrainBtn.addEventListener("click", trainAuxiliaryRouter);
  }

  if (els.personalityForm) {
    els.personalityForm.addEventListener("submit", savePersonality);
  }

  if (els.personalityRefreshBtn) {
    els.personalityRefreshBtn.addEventListener("click", loadPersonality);
  }

  if (els.refreshErrorsBtn) els.refreshErrorsBtn.addEventListener("click", loadDiagnosticsErrors);
  if (els.copyErrorsBtn) els.copyErrorsBtn.addEventListener("click", copyVisibleErrors);
  if (els.clearOldErrorsBtn) els.clearOldErrorsBtn.addEventListener("click", () => clearDiagnosticsErrors(7));
  if (els.clearErrorsBtn) els.clearErrorsBtn.addEventListener("click", () => clearDiagnosticsErrors(null));
  if (els.refreshSystemMetricsBtn) els.refreshSystemMetricsBtn.addEventListener("click", loadSystemMetrics);

  document.querySelectorAll(".gemini-card-starter").forEach((card) => {
    card.addEventListener("click", () => {
      const promptText = card.dataset.prompt || "";
      if (promptText) {
        els.messageInput.value = promptText;
        els.messageInput.focus();
        els.messageInput.style.height = "auto";
        els.messageInput.style.height = `${Math.min(els.messageInput.scrollHeight, 180)}px`;
      }
    });
  });

  window.addEventListener("beforeinstallprompt", (event) => {
    event.preventDefault();
    state.installPrompt = event;
    if (els.installBtn) {
      els.installBtn.classList.remove("hidden");
    }
  });

  if (els.installBtn) {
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
}

async function bootstrap() {
  wireEvents();
  setActiveTab(state.activeTab);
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
