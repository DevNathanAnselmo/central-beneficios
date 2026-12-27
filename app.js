(function () {
  "use strict";

  const STORAGE_KEY = "central-beneficios:user-state:v1";
  const THEME_KEY = "central-beneficios:theme:v1";
  const PATROL_HOURS_BR = [8, 14, 20];
  const TIER_RANK = { S: 0, A: 1, B: 2, C: 3 };
  const CATEGORY_LABELS = {
    "apis-ia": "APIs e tokens de IA",
    "assinaturas-ia": "Assinaturas de IA",
    "gpu-nuvem": "GPU e nuvem",
    "hospedagem-dominio": "Domínio e hospedagem",
    "software-licenca": "Software e licenças",
    "cupons-outros": "Cupons e outros"
  };

  const state = {
    meta: null,
    benefits: [],
    activeTab: "hoje",
    search: "",
    category: "todas",
    sort: "prioridade",
    filters: {
      noCard: false,
      noAutoRenew: false,
      brazilOk: false,
      onlySA: false
    },
    userState: loadUserState(),
    pendingRedeemId: null
  };

  const els = {
    lastPatrol: document.getElementById("last-patrol-label"),
    kpiActive: document.getElementById("kpi-active"),
    kpiTierS: document.getElementById("kpi-tier-s"),
    kpiExpiring: document.getElementById("kpi-expiring"),
    kpiNextPatrol: document.getElementById("kpi-next-patrol"),
    tabsContainer: document.getElementById("tabs-container"),
    searchInput: document.getElementById("search-input"),
    categorySelect: document.getElementById("category-select"),
    sortSelect: document.getElementById("sort-select"),
    clearFiltersBtn: document.getElementById("btn-clear-filters"),
    stateBanner: document.getElementById("state-banner"),
    cardsGrid: document.getElementById("cards-grid"),
    btnTheme: document.getElementById("btn-theme"),
    sunIcon: document.getElementById("theme-icon-sun"),
    moonIcon: document.getElementById("theme-icon-moon"),
    renewDialog: document.getElementById("renew-dialog"),
    renewForm: document.getElementById("renew-form"),
    renewName: document.getElementById("renew-dialog-name"),
    renewDateInput: document.getElementById("renew-date-input"),
    renewCancelBtn: document.getElementById("btn-renew-cancel"),
    btnHistory: document.getElementById("btn-history"),
    historyDialog: document.getElementById("history-dialog"),
    historyList: document.getElementById("history-list"),
    btnHistoryClose: document.getElementById("btn-history-close"),
    btnBackup: document.getElementById("btn-backup"),
    backupDialog: document.getElementById("backup-dialog"),
    btnExportState: document.getElementById("btn-export-state"),
    inputImportState: document.getElementById("input-import-state"),
    backupStatus: document.getElementById("backup-status"),
    btnBackupClose: document.getElementById("btn-backup-close")
  };

  function defaultUserState() {
    return {
      savedIds: [],
      redeemed: {}
    };
  }

  function loadUserState() {
    try {
      const raw = localStorage.getItem(STORAGE_KEY);
      if (!raw) return defaultUserState();
      const parsed = JSON.parse(raw);
      return {
        savedIds: Array.isArray(parsed.savedIds) ? parsed.savedIds : [],
        redeemed: parsed.redeemed && typeof parsed.redeemed === "object" ? parsed.redeemed : {}
      };
    } catch (_) {
      return defaultUserState();
    }
  }

  function saveUserState() {
    try {
      localStorage.setItem(STORAGE_KEY, JSON.stringify(state.userState));
    } catch (_) {
      // Ignora erro de cota em modo privado
    }
  }

  function escapeHtml(value) {
    return String(value == null ? "" : value)
      .replace(/&/g, "&amp;")
      .replace(/</g, "&lt;")
      .replace(/>/g, "&gt;")
      .replace(/"/g, "&quot;")
      .replace(/'/g, "&#39;");
  }

  function isSaved(item) {
    return state.userState.savedIds.includes(item.id);
  }

  function isRedeemed(item) {
    if (Object.prototype.hasOwnProperty.call(state.userState.redeemed, item.id)) {
      return Boolean(state.userState.redeemed[item.id]);
    }
    return item.status === "resgatado";
  }

  function getReminderDate(item) {
    const localRec = state.userState.redeemed[item.id];
    if (localRec && localRec.reminderDate) return localRec.reminderDate;
    if (item.renewal_alert_at) return String(item.renewal_alert_at).slice(0, 10);
    return "";
  }

  function parseDate(iso) {
    if (!iso) return null;
    const ms = Date.parse(iso);
    return Number.isNaN(ms) ? null : new Date(ms);
  }

  function isExpired(item, nowMs) {
    if (item.status === "arquivado") return true;
    const exp = parseDate(item.expires_at);
    return Boolean(exp && exp.getTime() <= nowMs);
  }

  function isExpiringSoon(item, nowMs) {
    if (isExpired(item, nowMs)) return false;
    const exp = parseDate(item.expires_at);
    if (exp) {
      const diffMs = exp.getTime() - nowMs;
      return diffMs > 0 && diffMs <= 7 * 24 * 60 * 60 * 1000;
    }
    return item.status === "expirando";
  }

  function formatDateBR(iso) {
    const dt = parseDate(iso);
    if (!dt) return "não verificado";
    try {
      return new Intl.DateTimeFormat("pt-BR", {
        timeZone: "America/Sao_Paulo",
        day: "2-digit",
        month: "2-digit",
        year: "numeric",
        hour: "2-digit",
        minute: "2-digit"
      }).format(dt);
    } catch (_) {
      return dt.toLocaleString("pt-BR");
    }
  }

  function formatShortDateBR(ymd) {
    if (!ymd || !/^\d{4}-\d{2}-\d{2}$/.test(ymd)) return ymd;
    const parts = ymd.split("-");
    return `${parts[2]}/${parts[1]}/${parts[0]}`;
  }

  function formatCountdown(item, nowMs) {
    const exp = parseDate(item.expires_at);
    if (!exp) {
      return {
        text: item.expires_label || "não verificado",
        urgent: false
      };
    }
    const diffMs = exp.getTime() - nowMs;
    if (diffMs <= 0) {
      return { text: "Expirado", urgent: true };
    }
    const totalMinutes = Math.floor(diffMs / 60000);
    const days = Math.floor(totalMinutes / (60 * 24));
    const hours = Math.floor((totalMinutes % (60 * 24)) / 60);
    const minutes = totalMinutes % 60;
    const urgent = diffMs <= 24 * 60 * 60 * 1000;
    if (days > 0) {
      return { text: `${days}d ${String(hours).padStart(2, "0")}h ${String(minutes).padStart(2, "0")}m`, urgent };
    }
    return { text: `${String(hours).padStart(2, "0")}h ${String(minutes).padStart(2, "0")}m`, urgent };
  }

  function computeNextPatrolLabel() {
    const now = new Date();
    const parts = new Intl.DateTimeFormat("en-GB", {
      timeZone: "America/Sao_Paulo",
      hour: "2-digit",
      minute: "2-digit",
      hour12: false
    }).formatToParts(now);
    const hour = Number((parts.find((p) => p.type === "hour") || {}).value || 0);
    const minute = Number((parts.find((p) => p.type === "minute") || {}).value || 0);
    const currentMinutes = hour * 60 + minute;

    for (const h of PATROL_HOURS_BR) {
      if (h * 60 > currentMinutes) {
        return `${String(h).padStart(2, "0")}:00`;
      }
    }
    return "08:00 (amanhã)";
  }

  function getStatusMeta(item, nowMs) {
    if (isExpired(item, nowMs)) {
      return { label: "Arquivado", cls: "" };
    }
    if (isRedeemed(item)) {
      return { label: "Resgatado", cls: "status-resgatado" };
    }
    if (isExpiringSoon(item, nowMs)) {
      return { label: "Expirando", cls: "status-expirando" };
    }
    if (item.status === "permanente") {
      return { label: "Permanente", cls: "status-permanente" };
    }
    return { label: "Ativo", cls: "" };
  }

  function belongsToTab(item, tab, nowMs) {
    const expired = isExpired(item, nowMs);
    switch (tab) {
      case "hoje":
        return !expired;
      case "destaques-s":
        return !expired && item.tier === "S";
      case "expirando":
        return isExpiringSoon(item, nowMs);
      case "permanente":
        return !expired && item.status === "permanente";
      case "resgatados":
        return isRedeemed(item);
      case "colecao":
        return isSaved(item);
      case "arquivados":
        return expired;
      default:
        return !expired;
    }
  }

  function passesFilters(item) {
    if (state.category !== "todas" && item.category !== state.category) {
      return false;
    }
    const alerts = item.alerts || {};
    if (state.filters.noCard && alerts.requires_card !== "nao") return false;
    if (state.filters.noAutoRenew && alerts.auto_renew !== "nao") return false;
    if (state.filters.brazilOk && alerts.works_in_brazil !== "sim") return false;
    if (state.filters.onlySA && item.tier !== "S" && item.tier !== "A") return false;

    const query = state.search.trim().toLowerCase();
    if (query) {
      const haystack = [
        item.name,
        item.provider,
        item.benefit_summary,
        item.verified_value,
        item.conditions,
        CATEGORY_LABELS[item.category] || ""
      ]
        .join(" ")
        .toLowerCase();
      if (!haystack.includes(query)) return false;
    }
    return true;
  }

  function sortItems(items) {
    const list = items.slice();
    list.sort((a, b) => {
      if (state.sort === "prazo") {
        const aDt = parseDate(a.expires_at);
        const bDt = parseDate(b.expires_at);
        const aMs = aDt ? aDt.getTime() : Number.MAX_SAFE_INTEGER;
        const bMs = bDt ? bDt.getTime() : Number.MAX_SAFE_INTEGER;
        if (aMs !== bMs) return aMs - bMs;
      } else if (state.sort === "recente") {
        const aMs = (parseDate(a.last_verified_at) || new Date(0)).getTime();
        const bMs = (parseDate(b.last_verified_at) || new Date(0)).getTime();
        if (aMs !== bMs) return bMs - aMs;
      }
      const rankDiff = (TIER_RANK[a.tier] ?? 9) - (TIER_RANK[b.tier] ?? 9);
      if (rankDiff !== 0) return rankDiff;
      const aExp = parseDate(a.expires_at);
      const bExp = parseDate(b.expires_at);
      const aExpMs = aExp ? aExp.getTime() : Number.MAX_SAFE_INTEGER;
      const bExpMs = bExp ? bExp.getTime() : Number.MAX_SAFE_INTEGER;
      if (aExpMs !== bExpMs) return aExpMs - bExpMs;
      return a.name.localeCompare(b.name, "pt-BR");
    });
    return list;
  }

  function trapChip(label, val, goodValue) {
    const textMap = {
      sim: "sim",
      nao: "não",
      nao_verificado: "não verificado"
    };
    const displayVal = textMap[val] || "não verificado";
    let cls = "trap-item trap-caution";
    if (val === goodValue) {
      cls = "trap-item trap-safe";
    } else if (val !== "nao_verificado") {
      cls = "trap-item trap-danger";
    }
    return `<span class="${cls}">${escapeHtml(label)}: ${escapeHtml(displayVal)}</span>`;
  }

  function renderCard(item, nowMs) {
    const status = getStatusMeta(item, nowMs);
    const countdown = formatCountdown(item, nowMs);
    const alerts = item.alerts || {};
    const saved = isSaved(item);
    const redeemed = isRedeemed(item);
    const reminderDate = getReminderDate(item);
    const categoryText = CATEGORY_LABELS[item.category] || item.category;

    const privacyHtml = alerts.privacy_note
      ? `<p class="privacy-box"><strong>Privacidade:</strong> ${escapeHtml(alerts.privacy_note)}</p>`
      : "";

    const reminderHtml =
      redeemed && reminderDate
        ? `<p class="reminder-box">Lembrete de vencimento/cobrança: ${escapeHtml(formatShortDateBR(reminderDate))}</p>`
        : "";

    return `
      <article class="benefit-card" data-id="${escapeHtml(item.id)}">
        <div class="card-top">
          <div class="card-title-group">
            <span class="tier-badge tier-${escapeHtml(item.tier)}" title="Classificação ${escapeHtml(item.tier)}">${escapeHtml(item.tier)}</span>
            <div class="card-heading">
              <h2 class="card-name">${escapeHtml(item.name)}</h2>
              <p class="card-provider">${escapeHtml(item.provider)} · ${escapeHtml(categoryText)}</p>
            </div>
          </div>
          <span class="status-tag ${escapeHtml(status.cls)}">${escapeHtml(status.label)}</span>
        </div>

        <p class="card-summary">${escapeHtml(item.benefit_summary)}</p>

        <dl class="card-facts">
          <div class="fact-block">
            <dt class="fact-label">Valor verificado</dt>
            <dd class="fact-value">${escapeHtml(item.verified_value)}</dd>
          </div>
          <div class="fact-block">
            <dt class="fact-label">Prazo</dt>
            <dd class="fact-value ${countdown.urgent ? "countdown-urgent" : ""}" data-countdown-for="${escapeHtml(item.id)}">${escapeHtml(countdown.text)}</dd>
          </div>
        </dl>

        <div class="trap-matrix" aria-label="Alertas de condições">
          ${trapChip("Cartão", alerts.requires_card, "nao")}
          ${trapChip("Renovação auto", alerts.auto_renew, "nao")}
          ${trapChip("Identidade", alerts.requires_id_kyc, "nao")}
          ${trapChip("Brasil", alerts.works_in_brazil, "sim")}
          ${trapChip("Só usuário novo", alerts.new_user_only, "nao")}
        </div>

        <div class="card-details">
          <p class="detail-line"><strong>Condições:</strong> ${escapeHtml(item.conditions)}</p>
          <p class="detail-line"><strong>Nível ${escapeHtml(item.tier)}:</strong> ${escapeHtml(item.tier_reason)}</p>
        </div>

        ${privacyHtml}
        ${reminderHtml}

        <div class="card-footer">
          <div class="verified-line">
            <span>Verificado: ${escapeHtml(formatDateBR(item.last_verified_at))}</span>
            <span>Confiança ${escapeHtml(item.confidence)}</span>
          </div>
          <div class="card-actions">
            <a class="btn btn-primary" href="${escapeHtml(item.official_url)}" target="_blank" rel="noopener noreferrer">Fonte oficial</a>
            <button type="button" class="btn ${saved ? "btn-active-save" : "btn-secondary"}" data-action="save" data-id="${escapeHtml(item.id)}">
              ${saved ? "Salvo" : "Salvar"}
            </button>
            <button type="button" class="btn ${redeemed ? "btn-active-redeem" : "btn-secondary"}" data-action="redeem" data-id="${escapeHtml(item.id)}">
              ${redeemed ? "Resgatado" : "Resgatei"}
            </button>
          </div>
        </div>
      </article>
    `;
  }

  function updateKPIsAndTabs(nowMs) {
    const activeItems = state.benefits.filter((i) => !isExpired(i, nowMs));
    els.kpiActive.textContent = String(activeItems.length);
    els.kpiTierS.textContent = String(activeItems.filter((i) => i.tier === "S").length);
    els.kpiExpiring.textContent = String(state.benefits.filter((i) => isExpiringSoon(i, nowMs)).length);
    els.kpiNextPatrol.textContent = computeNextPatrolLabel();

    if (state.meta && state.meta.last_patrol_at) {
      els.lastPatrol.textContent = `Última patrulha: ${formatDateBR(state.meta.last_patrol_at)} · ${state.meta.schedule_label || "08:00, 14:00 e 20:00 (Brasília)"}`;
    } else {
      els.lastPatrol.textContent = "Patrulha 3x ao dia (08:00, 14:00 e 20:00 — Brasília)";
    }

    const tabs = ["hoje", "destaques-s", "expirando", "permanente", "resgatados", "colecao", "arquivados"];
    for (const tab of tabs) {
      const countEl = document.querySelector(`[data-count="${tab}"]`);
      if (countEl) {
        countEl.textContent = String(state.benefits.filter((i) => belongsToTab(i, tab, nowMs)).length);
      }
    }
  }

  function hasActiveFilters() {
    return (
      state.search.trim().length > 0 ||
      state.category !== "todas" ||
      state.filters.noCard ||
      state.filters.noAutoRenew ||
      state.filters.brazilOk ||
      state.filters.onlySA
    );
  }

  function render() {
    const nowMs = Date.now();
    updateKPIsAndTabs(nowMs);
    els.clearFiltersBtn.hidden = !hasActiveFilters();

    const filtered = sortItems(
      state.benefits.filter((item) => belongsToTab(item, state.activeTab, nowMs) && passesFilters(item))
    );

    if (filtered.length === 0) {
      const emptyMsg =
        state.activeTab === "colecao"
          ? "Salve benefícios nos cards para montar sua lista rápida."
          : state.activeTab === "resgatados"
          ? "Quando resgatar um benefício, clique em Resgatei para acompanhar aqui."
          : state.activeTab === "expirando"
          ? "Nenhum benefício verificado vence nos próximos 7 dias."
          : state.activeTab === "arquivados"
          ? "Nenhum benefício expirado arquivado ainda."
          : "Tente limpar a busca ou trocar os filtros ativos.";

      els.cardsGrid.innerHTML = `
        <div class="empty-state">
          <h2 class="empty-title">Nenhum benefício nesta visualização</h2>
          <p class="empty-desc">${escapeHtml(emptyMsg)}</p>
        </div>
      `;
      return;
    }

    if (state.activeTab === "hoje") {
      const todayItems = filtered.filter((item) => Boolean(item.is_new_today));
      const olderItems = filtered.filter((item) => !item.is_new_today);
      if (todayItems.length > 0 && olderItems.length > 0) {
        els.cardsGrid.innerHTML = [
          `<h2 class="grid-section-heading">Novos hoje (${todayItems.length})</h2>`,
          ...todayItems.map((item) => renderCard(item, nowMs)),
          `<h2 class="grid-section-heading">Ativos anteriores (${olderItems.length})</h2>`,
          ...olderItems.map((item) => renderCard(item, nowMs))
        ].join("");
        return;
      }
    }

    els.cardsGrid.innerHTML = filtered.map((item) => renderCard(item, nowMs)).join("");
  }

  function tickCountdowns() {
    const nowMs = Date.now();
    els.kpiNextPatrol.textContent = computeNextPatrolLabel();
    const nodes = document.querySelectorAll("[data-countdown-for]");
    for (const node of nodes) {
      const id = node.getAttribute("data-countdown-for");
      const item = state.benefits.find((b) => b.id === id);
      if (!item) continue;
      const cd = formatCountdown(item, nowMs);
      node.textContent = cd.text;
      node.classList.toggle("countdown-urgent", cd.urgent);
    }
  }

  function toggleSaved(id) {
    const list = state.userState.savedIds;
    const idx = list.indexOf(id);
    if (idx >= 0) {
      list.splice(idx, 1);
    } else {
      list.push(id);
    }
    saveUserState();
    render();
  }

  function handleRedeemClick(id) {
    const item = state.benefits.find((b) => b.id === id);
    if (!item) return;

    if (isRedeemed(item)) {
      delete state.userState.redeemed[id];
      saveUserState();
      render();
      return;
    }

    state.pendingRedeemId = id;
    els.renewName.textContent = `${item.name} (${item.provider})`;
    els.renewDateInput.value = item.expires_at ? String(item.expires_at).slice(0, 10) : "";
    if (typeof els.renewDialog.showModal === "function") {
      els.renewDialog.showModal();
    } else {
      state.userState.redeemed[id] = { redeemedAt: new Date().toISOString(), reminderDate: "" };
      saveUserState();
      render();
    }
  }

  function applyTheme(theme) {
    const next = theme === "light" ? "light" : "dark";
    document.documentElement.setAttribute("data-theme", next);
    const metaTheme = document.querySelector('meta[name="theme-color"]');
    if (metaTheme) {
      metaTheme.setAttribute("content", next === "light" ? "#F7F8FA" : "#0B0D10");
    }
    els.sunIcon.hidden = next === "light";
    els.moonIcon.hidden = next !== "light";
    try {
      localStorage.setItem(THEME_KEY, next);
    } catch (_) {
      // Ignora erro de armazenamento
    }
  }

  function initTheme() {
    let saved = "dark";
    try {
      const stored = localStorage.getItem(THEME_KEY);
      if (stored === "light" || stored === "dark") saved = stored;
    } catch (_) {
      saved = "dark";
    }
    applyTheme(saved);
  }

  function bindEvents() {
    els.tabsContainer.addEventListener("click", (event) => {
      const btn = event.target.closest(".tab-btn");
      if (!btn) return;
      const tab = btn.getAttribute("data-tab");
      if (!tab || tab === state.activeTab) return;
      state.activeTab = tab;
      document.querySelectorAll(".tab-btn").forEach((el) => {
        const active = el === btn;
        el.classList.toggle("active", active);
        el.setAttribute("aria-selected", active ? "true" : "false");
      });
      render();
    });

    els.searchInput.addEventListener("input", (event) => {
      state.search = event.target.value;
      render();
    });

    els.categorySelect.addEventListener("change", (event) => {
      state.category = event.target.value;
      render();
    });

    els.sortSelect.addEventListener("change", (event) => {
      state.sort = event.target.value;
      render();
    });

    document.querySelectorAll(".filter-toggle").forEach((btn) => {
      btn.addEventListener("click", () => {
        const key = btn.getAttribute("data-filter");
        state.filters[key] = !state.filters[key];
        btn.setAttribute("aria-pressed", state.filters[key] ? "true" : "false");
        render();
      });
    });

    els.clearFiltersBtn.addEventListener("click", () => {
      state.search = "";
      state.category = "todas";
      state.filters = { noCard: false, noAutoRenew: false, brazilOk: false, onlySA: false };
      els.searchInput.value = "";
      els.categorySelect.value = "todas";
      document.querySelectorAll(".filter-toggle").forEach((btn) => btn.setAttribute("aria-pressed", "false"));
      render();
    });

    els.cardsGrid.addEventListener("click", (event) => {
      const btn = event.target.closest("button[data-action]");
      if (!btn) return;
      const action = btn.getAttribute("data-action");
      const id = btn.getAttribute("data-id");
      if (action === "save") toggleSaved(id);
      if (action === "redeem") handleRedeemClick(id);
    });

    els.btnTheme.addEventListener("click", () => {
      const current = document.documentElement.getAttribute("data-theme") || "dark";
      applyTheme(current === "dark" ? "light" : "dark");
    });

    els.renewForm.addEventListener("submit", (event) => {
      event.preventDefault();
      if (!state.pendingRedeemId) return;
      state.userState.redeemed[state.pendingRedeemId] = {
        redeemedAt: new Date().toISOString(),
        reminderDate: els.renewDateInput.value || ""
      };
      state.pendingRedeemId = null;
      saveUserState();
      els.renewDialog.close();
      render();
    });

    els.renewCancelBtn.addEventListener("click", () => {
      state.pendingRedeemId = null;
      els.renewDialog.close();
    });

    els.btnHistory.addEventListener("click", () => {
      openHistoryModal();
    });

    els.btnHistoryClose.addEventListener("click", () => {
      els.historyDialog.close();
    });

    els.btnBackup.addEventListener("click", () => {
      els.backupStatus.textContent = "";
      if (typeof els.backupDialog.showModal === "function") {
        els.backupDialog.showModal();
      }
    });

    els.btnBackupClose.addEventListener("click", () => {
      els.backupDialog.close();
    });

    els.btnExportState.addEventListener("click", () => {
      const blob = new Blob([JSON.stringify(state.userState, null, 2)], { type: "application/json" });
      const url = URL.createObjectURL(blob);
      const a = document.createElement("a");
      a.href = url;
      a.download = "central-beneficios-backup.json";
      document.body.appendChild(a);
      a.click();
      a.remove();
      URL.revokeObjectURL(url);
      els.backupStatus.textContent = "Backup exportado com sucesso.";
    });

    els.inputImportState.addEventListener("change", (event) => {
      const file = event.target.files && event.target.files[0];
      if (!file) return;
      const reader = new FileReader();
      reader.onload = () => {
        try {
          const parsed = JSON.parse(String(reader.result || "{}"));
          if (!Array.isArray(parsed.savedIds) || typeof parsed.redeemed !== "object") {
            throw new Error("Formato inválido");
          }
          state.userState = {
            savedIds: parsed.savedIds.filter((x) => typeof x === "string"),
            redeemed: parsed.redeemed || {}
          };
          saveUserState();
          render();
          els.backupStatus.textContent = "Backup importado com sucesso.";
        } catch (_) {
          els.backupStatus.textContent = "Arquivo inválido. Use um JSON exportado por este painel.";
        }
      };
      reader.readAsText(file);
      event.target.value = "";
    });
  }

  async function openHistoryModal() {
    els.historyList.innerHTML = `<li class="history-item"><p class="history-summary">Carregando histórico…</p></li>`;
    if (typeof els.historyDialog.showModal === "function") {
      els.historyDialog.showModal();
    }
    try {
      const resp = await fetch(`./data/patrol_log.json?t=${Date.now()}`, { cache: "no-store" });
      if (!resp.ok) throw new Error(`HTTP ${resp.status}`);
      const payload = await resp.json();
      const runs = Array.isArray(payload.runs) ? payload.runs : [];
      if (runs.length === 0) {
        els.historyList.innerHTML = `<li class="history-item"><p class="history-summary">Nenhuma execução registrada ainda.</p></li>`;
        return;
      }
      els.historyList.innerHTML = runs
        .slice(0, 12)
        .map((run) => {
          const sourceLabel = run.source === "github-actions" ? "GitHub Actions" : run.source === "antigravity" ? "Antigravity" : String(run.source || "manual");
          return `<li class="history-item">
            <div class="history-top">
              <span>${escapeHtml(formatDateBR(run.at))}</span>
              <span>${escapeHtml(sourceLabel)}</span>
            </div>
            <p class="history-summary">${escapeHtml(run.summary || "")}</p>
          </li>`;
        })
        .join("");
    } catch (_) {
      els.historyList.innerHTML = `<li class="history-item"><p class="history-summary">Histórico ainda indisponível.</p></li>`;
    }
  }

  async function loadCatalog() {
    try {
      const response = await fetch(`./data/benefits.json?t=${Date.now()}`, { cache: "no-store" });
      if (!response.ok) {
        throw new Error(`HTTP ${response.status}`);
      }
      const data = await response.json();
      state.meta = data.meta || null;
      state.benefits = Array.isArray(data.benefits) ? data.benefits : [];
      els.stateBanner.hidden = true;
      render();
    } catch (err) {
      els.stateBanner.hidden = false;
      els.stateBanner.textContent = "Não foi possível carregar o catálogo de benefícios agora. Tente recarregar a página.";
      els.lastPatrol.textContent = "Erro ao carregar dados";
      console.error("Erro ao carregar data/benefits.json:", err);
    }
  }

  initTheme();
  bindEvents();
  loadCatalog();
  setInterval(tickCountdowns, 60000);
})();
