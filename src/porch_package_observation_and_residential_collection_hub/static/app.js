(() => {
  "use strict";

  const $ = (id) => document.getElementById(id);
  const PAGE_SIZE = 50;
  const STATUS_ORDER = ["arrived", "notified", "collected", "returned", "lost"];
  const STATUS_COLORS = {
    arrived: "var(--amber)",
    notified: "var(--blue)",
    collected: "var(--green)",
    returned: "var(--muted-2)",
    lost: "var(--red)"
  };

  const state = {
    apiKey: "",
    role: "",
    page: 0,
    pagePackages: [],
    filteredPackages: [],
    currentView: "overview",
    isRefreshing: false,
    failedAccess: "unknown",
    pollHandle: null,
    searchHandle: null,
    installPrompt: null
  };

  function setMessage(element, message, isError = false) {
    if (!element) return;
    element.textContent = message;
    element.classList.toggle("error", isError);
  }

  function toast(message, isError = false) {
    const region = $("toast-region");
    const element = document.createElement("div");
    element.className = "toast" + (isError ? " error" : "");
    element.textContent = message;
    region.append(element);
    window.setTimeout(() => element.remove(), 4200);
  }

  function setButtonBusy(button, busy, label) {
    if (!button) return;
    if (busy) {
      button.dataset.originalText = button.textContent;
      button.disabled = true;
      if (label) button.textContent = label;
    } else {
      button.disabled = false;
      if (button.dataset.originalText) {
        button.textContent = button.dataset.originalText;
        delete button.dataset.originalText;
      }
    }
  }

  async function api(path, options = {}) {
    if (!state.apiKey) throw new Error("Connect with an operator API key first.");
    const headers = new Headers(options.headers || {});
    headers.set("Authorization", "Bearer " + state.apiKey);
    if (options.body) headers.set("Content-Type", "application/json");
    const controller = new AbortController();
    const timeout = window.setTimeout(() => controller.abort(), 12000);
    let response;
    try {
      response = await fetch(path, { ...options, headers, signal: controller.signal, cache: "no-store" });
    } catch (error) {
      if (error.name === "AbortError") throw new Error("The request timed out. Check the server and try again.");
      throw new Error("Unable to reach PORCH. Check your connection and try again.");
    } finally {
      window.clearTimeout(timeout);
    }
    const body = await response.json().catch(() => ({}));
    if (!response.ok) {
      const message = typeof body.detail === "string" ? body.detail : "Request failed (" + response.status + ")";
      const error = new Error(message);
      error.status = response.status;
      throw error;
    }
    return body;
  }

  function makeElement(tag, className, text) {
    const element = document.createElement(tag);
    if (className) element.className = className;
    if (text !== undefined && text !== null) element.textContent = String(text);
    return element;
  }

  function formatDate(value, options = {}) {
    if (!value) return "—";
    const date = new Date(value);
    if (Number.isNaN(date.getTime())) return "—";
    return new Intl.DateTimeFormat(undefined, options).format(date);
  }

  function relativeTime(value) {
    if (!value) return "—";
    const date = new Date(value);
    if (Number.isNaN(date.getTime())) return "—";
    const seconds = Math.round((date.getTime() - Date.now()) / 1000);
    const absolute = Math.abs(seconds);
    if (absolute < 60) return "Just now";
    const units = [
      ["day", 86400],
      ["hour", 3600],
      ["minute", 60]
    ];
    for (const [name, size] of units) {
      if (absolute >= size) {
        const amount = Math.round(absolute / size);
        return seconds < 0 ? amount + " " + name + (amount === 1 ? "" : "s") + " ago"
          : "in " + amount + " " + name + (amount === 1 ? "" : "s");
      }
    }
    return "Just now";
  }

  function statusBadge(status) {
    return makeElement("span", "status-pill status-" + status, status);
  }

  function updateConnection(connected, role = "") {
    const chip = $("connection-state");
    chip.classList.toggle("connected", connected);
    chip.classList.toggle("disconnected", !connected);
    $("connection-label").textContent = connected ? "Secure session" : "Offline session";
    $("disconnect-button").hidden = !connected;
    $("refresh-button").disabled = !connected;
    $("session-role").hidden = !connected || !role;
    $("session-role").textContent = role || "";
    $("tab-overview").disabled = connected && role === "COLLECTOR";
    $("tab-notifications").disabled = connected && role === "COLLECTOR";
    $("intake-card").hidden = connected && role === "COLLECTOR";
    $("toggle-intake").hidden = connected && role === "COLLECTOR";
    if (!connected) {
      $("tab-overview").disabled = false;
      $("tab-notifications").disabled = false;
      $("intake-card").hidden = false;
      $("toggle-intake").hidden = false;
      $("refresh-label").textContent = "Connect to load live operations";
      $("last-updated").textContent = "Not synced";
    }
  }

  function showView(name) {
    const valid = ["overview", "packages", "notifications"];
    if (!valid.includes(name)) return;
    state.currentView = name;
    for (const view of valid) {
      const panel = $(view + "-view");
      const tab = $("tab-" + view);
      panel.hidden = view !== name;
      tab.classList.toggle("active", view === name);
      tab.setAttribute("aria-selected", view === name ? "true" : "false");
      tab.tabIndex = view === name ? 0 : -1;
    }
    if (state.apiKey) {
      if (name === "packages" && state.pagePackages.length === 0) loadPackages();
      if (name === "notifications") loadNotifications();
      if (name === "overview") loadOverview();
    }
  }

  function setEmptyTable(message) {
    const row = document.createElement("tr");
    const cell = makeElement("td", "empty-state", message);
    cell.colSpan = 6;
    row.append(cell);
    $("package-rows").replaceChildren(row);
  }

  function renderPackages(packages) {
    const target = $("package-rows");
    target.replaceChildren();
    if (!packages.length) {
      setEmptyTable("No packages match this search. Try another filter or register a new arrival.");
      $("package-count").textContent = "0 RESULTS";
      return;
    }
    $("package-count").textContent = packages.length + " ON THIS PAGE";
    for (const item of packages) {
      const row = document.createElement("tr");

      const packageCell = document.createElement("td");
      const ref = makeElement("div", "package-ref");
      ref.append(makeElement("span", "package-ref-icon", "▤"));
      const refCopy = makeElement("div", "ref-copy");
      refCopy.append(
        makeElement("strong", "", item.tracking_code),
        makeElement("small", "", item.id.slice(0, 8))
      );
      ref.append(refCopy);
      packageCell.append(ref);
      row.append(packageCell);

      const recipient = document.createElement("td");
      recipient.append(
        makeElement("strong", "", item.recipient_name),
        makeElement("small", "", item.unit_number)
      );
      row.append(recipient);
      row.append(makeElement("td", "", item.carrier));
      const statusCell = document.createElement("td");
      statusCell.append(statusBadge(item.status));
      row.append(statusCell);
      row.append(makeElement("td", "", formatDate(item.received_at, { month: "short", day: "numeric", hour: "2-digit", minute: "2-digit" })));

      const actions = makeElement("td", "table-actions");
      const detailButton = makeElement("button", "row-action", "Details");
      detailButton.type = "button";
      detailButton.addEventListener("click", () => openPackageDetails(item.id));
      actions.append(detailButton);
      if (item.status === "arrived" && state.role !== "collector") {
        const notifyButton = makeElement("button", "row-action primary-action", "Notify");
        notifyButton.type = "button";
        notifyButton.addEventListener("click", () => acknowledge(item.id, notifyButton));
        actions.append(notifyButton);
      } else if (item.status === "notified") {
        const collectButton = makeElement("button", "row-action primary-action", "Collect");
        collectButton.type = "button";
        collectButton.addEventListener("click", () => openCollection(item));
        actions.append(collectButton);
      }
      row.append(actions);
      target.append(row);
    }
  }

  function applyLocalSearch() {
    const query = $("package-search").value.trim().toLocaleLowerCase();
    const filtered = !query ? state.pagePackages : state.pagePackages.filter((item) => {
      const fields = [item.tracking_code, item.recipient_name, item.unit_number, item.carrier, item.sender, item.description];
      return fields.some((value) => String(value || "").toLocaleLowerCase().includes(query));
    });
    state.filteredPackages = filtered;
    renderPackages(filtered);
    $("table-message").textContent = filtered.length + " of " + state.pagePackages.length
      + " loaded records match this search. Change filters to search other pages.";
  }


  function exportCurrentPage() {
    const packages = state.filteredPackages;
    if (!packages.length) {
      toast("There are no package rows on this page to export.", true);
      return;
    }
    const columns = [
      ["Tracking code", "tracking_code"],
      ["Carrier", "carrier"],
      ["Unit", "unit_number"],
      ["Recipient", "recipient_name"],
      ["Sender", "sender"],
      ["Description", "description"],
      ["Status", "status"],
      ["Received at", "received_at"],
      ["Notified at", "notified_at"],
      ["Collected at", "collected_at"]
    ];
    const csvCell = (value) => {
      let text = String(value ?? "");
      if (/^[\s]*[=+\-@]/.test(text)) text = "'" + text;
      return '"' + text.replaceAll('"', '""') + '"';
    };
    const lines = [
      columns.map(([label]) => csvCell(label)).join(","),
      ...packages.map((item) => columns.map(([, key]) => csvCell(item[key])).join(","))
    ];
    const blob = new Blob(["\uFEFF" + lines.join("\r\n")], { type: "text/csv;charset=utf-8" });
    const url = URL.createObjectURL(blob);
    const link = document.createElement("a");
    link.href = url;
    link.download = "porch-packages-page-" + (state.page + 1) + "-" + new Date().toISOString().slice(0, 10) + ".csv";
    document.body.append(link);
    link.click();
    link.remove();
    window.setTimeout(() => URL.revokeObjectURL(url), 1000);
    toast("Exported " + packages.length + " package rows. Contact details were excluded.");
  }

  async function loadPackages() {
    if (!state.apiKey) return;
    const params = new URLSearchParams({ offset: String(state.page * PAGE_SIZE), limit: String(PAGE_SIZE) });
    const unit = $("unit-filter").value.trim();
    const status = $("status-filter").value;
    if (unit) params.set("unit_number", unit);
    if (status) params.set("status", status);
    $("table-message").textContent = "Loading package records…";
    try {
      const packages = await api("/api/v1/packages?" + params.toString());
      state.pagePackages = packages;
      applyLocalSearch();
      $("previous-page").disabled = state.page === 0;
      $("next-page").disabled = packages.length < PAGE_SIZE;
      $("page-indicator").textContent = "Page " + (state.page + 1);
    } catch (error) {
      setMessage($("table-message"), error.message, true);
      setEmptyTable(error.message);
    }
  }

  function renderStatusBreakdown(summary) {
    const total = summary.total_packages || 0;
    const values = summary.by_status || {};
    const collected = values.collected || 0;
    const percent = total ? Math.round((collected / total) * 100) : 0;
    $("completion-rate").textContent = total ? percent + "%" : "—";
    $("completion-caption").textContent = total ? collected + " of " + total + " packages completed" : "No package records yet";
    $("completion-donut").style.background = "conic-gradient(var(--green) 0 " + percent + "%, var(--surface-3) " + percent + "% 100%)";

    const target = $("status-breakdown");
    target.replaceChildren();
    for (const status of STATUS_ORDER) {
      const count = values[status] || 0;
      const row = makeElement("div", "status-row");
      row.append(makeElement("span", "status-name", status));
      const track = makeElement("div", "status-track");
      const fill = makeElement("div", "status-fill");
      fill.style.width = (total ? Math.round((count / total) * 100) : 0) + "%";
      fill.style.background = STATUS_COLORS[status];
      track.append(fill);
      row.append(track, makeElement("strong", "status-number", count));
      target.append(row);
    }
  }

  async function loadActivity() {
    try {
      const events = await api("/api/v1/audit?limit=7");
      const target = $("activity-list");
      target.replaceChildren();
      if (!events.length) {
        target.append(makeEmptyCard("No recorded activity", "The audit trail will appear here as operators work."));
        return;
      }
      for (const event of events) {
        const row = makeElement("div", "activity-item");
        const action = String(event.action || "");
        const type = action.includes("collected") ? "success" : action.includes("lost") || action.includes("returned") ? "warning" : "";
        row.append(makeElement("span", "activity-mark " + type, action.includes("collected") ? "✓" : action.includes("retry") ? "↻" : "•"));
        const copy = makeElement("div", "activity-main");
        copy.append(
          makeElement("strong", "", action.replaceAll(".", " ").replaceAll("_", " ")),
          makeElement("small", "", event.resource_type + " · " + String(event.resource_id).slice(0, 8))
        );
        row.append(copy, makeElement("span", "activity-time", relativeTime(event.created_at)));
        target.append(row);
      }
      $("activity-note").textContent = "Latest audit events. Visible to administrator sessions.";
    } catch (error) {
      $("activity-list").replaceChildren(makeEmptyCard(
        error.status === 403 ? "Administrator view" : "Activity unavailable",
        error.status === 403 ? "The audit trail is restricted to administrator sessions." : error.message
      ));
      $("activity-note").textContent = "Audit visibility depends on your operator role.";
    }
  }

  function makeEmptyCard(title, description) {
    const card = makeElement("div", "empty-state-card");
    card.append(makeElement("span", "empty-icon", "◷"), makeElement("strong", "", title), makeElement("p", "", description));
    return card;
  }

  async function loadOverview() {
    if (!state.apiKey) return;
    try {
      const summary = await api("/api/v1/analytics/summary");
      const values = summary.by_status || {};
      $("metric-total").textContent = summary.total_packages;
      $("metric-arrived").textContent = values.arrived || 0;
      $("metric-notified").textContent = values.notified || 0;
      $("metric-collected").textContent = values.collected || 0;
      $("metric-pending").textContent = summary.pending_notifications;
      $("notification-pending-count").textContent = summary.pending_notifications;
      renderStatusBreakdown(summary);
    } catch (error) {
      toast(error.message, true);
    }
    await loadActivity();
  }

  function renderNoticeList(element, items, isFailed) {
    element.replaceChildren();
    if (!items.length) {
      element.append(makeEmptyCard(isFailed ? "No failed deliveries" : "No pending events", isFailed
        ? "There are no failed messages requiring attention."
        : "The notification outbox is clear."));
      return;
    }
    for (const item of items) {
      const row = makeElement("div", "notice-item");
      const primary = makeElement("div", "notice-primary");
      primary.append(makeElement("span", "notice-channel", item.channel === "email" ? "@" : item.channel === "sms" ? "✆" : "⌁"));
      const copy = makeElement("div", "notice-copy");
      copy.append(
        makeElement("strong", "", item.template.replaceAll("_", " ")),
        makeElement("small", "", item.destination + " · " + String(item.package_id).slice(0, 8))
      );
      primary.append(copy);
      row.append(primary);
      const meta = makeElement("div", "notice-meta");
      if (isFailed) {
        const error = makeElement("small", "notice-error", item.last_error || "Delivery failed");
        meta.append(error);
        const retry = makeElement("button", "row-action primary-action", "Retry");
        retry.type = "button";
        retry.addEventListener("click", () => retryNotification(item.id, retry));
        meta.append(retry);
      } else {
        meta.append(statusBadge(item.status), makeElement("small", "", relativeTime(item.created_at)));
      }
      row.append(meta);
      element.append(row);
    }
  }

  async function loadNotifications() {
    if (!state.apiKey) return;
    const pending = await api("/api/v1/notifications/outbox?limit=12").catch((error) => {
      $("pending-notice-list").replaceChildren(makeEmptyCard("Queue unavailable", error.message));
      return null;
    });
    if (pending) renderNoticeList($("pending-notice-list"), pending, false);
    const summary = await api("/api/v1/analytics/summary").catch(() => null);
    if (summary) $("notification-pending-count").textContent = summary.pending_notifications;
    try {
      const failed = await api("/api/v1/notifications/outbox/failed?limit=12");
      state.failedAccess = "allowed";
      $("failed-access-tag").textContent = "ADMIN ACCESS";
      $("failed-nav-count").hidden = failed.length === 0;
      $("failed-nav-count").textContent = failed.length > 99 ? "99+" : String(failed.length);
      $("notification-failed-count").textContent = failed.length >= 12 ? "12+" : String(failed.length);
      renderNoticeList($("failed-notice-list"), failed, true);
    } catch (error) {
      if (error.status === 403) {
        state.failedAccess = "denied";
        $("failed-access-tag").textContent = "RESTRICTED";
        $("failed-nav-count").hidden = true;
        $("notification-failed-count").textContent = "—";
        $("failed-notice-list").replaceChildren(makeEmptyCard("Administrator access required", "Only administrators can inspect and retry failed events."));
      } else {
        $("failed-notice-list").replaceChildren(makeEmptyCard("Recovery queue unavailable", error.message));
      }
    }
  }

  async function refreshWorkspace() {
    if (!state.apiKey || state.isRefreshing) return;
    state.isRefreshing = true;
    const button = $("refresh-button");
    button.classList.add("is-loading");
    $("refresh-label").textContent = "Synchronising live records…";
    try {
      const tasks = [loadPackages()];
      if (state.role !== "collector") tasks.push(loadOverview(), loadNotifications());
      await Promise.allSettled(tasks);
      const now = new Date();
      $("last-updated").textContent = "Updated " + formatDate(now, { hour: "2-digit", minute: "2-digit", second: "2-digit" });
      $("refresh-label").textContent = "Live workspace · synced " + relativeTime(now);
    } finally {
      state.isRefreshing = false;
      button.classList.remove("is-loading");
    }
  }

  async function acknowledge(packageId, button) {
    setButtonBusy(button, true, "Saving…");
    try {
      await api("/api/v1/packages/" + encodeURIComponent(packageId) + "/notifications/acknowledge", { method: "POST" });
      toast("Resident notification acknowledgement recorded.");
      await refreshWorkspace();
    } catch (error) {
      toast(error.message, true);
      setButtonBusy(button, false);
    }
  }

  async function retryNotification(notificationId, button) {
    if (!window.confirm("Requeue this failed notification? Check the receiver before retrying.")) return;
    setButtonBusy(button, true, "Retrying…");
    try {
      await api("/api/v1/notifications/outbox/" + encodeURIComponent(notificationId) + "/retry", { method: "POST" });
      toast("Notification returned to the pending queue.");
      await refreshWorkspace();
    } catch (error) {
      toast(error.message, true);
      setButtonBusy(button, false);
    }
  }

  function openCollection(item) {
    const dialog = $("collection-dialog");
    const form = $("collection-form");
    form.reset();
    form.elements.package_id.value = item.id;
    form.elements.recipient_name.value = item.recipient_name;
    setMessage($("collection-message"), "");
    dialog.showModal();
  }

  async function openPackageDetails(packageId) {
    const dialog = $("detail-dialog");
    const target = $("package-detail-content");
    target.replaceChildren(makeElement("div", "loading-placeholder", "Loading package record and custody history…"));
    dialog.showModal();
    try {
      const [item, collections] = await Promise.all([
        api("/api/v1/packages/" + encodeURIComponent(packageId)),
        api("/api/v1/packages/" + encodeURIComponent(packageId) + "/collections")
      ]);
      $("detail-title").textContent = item.tracking_code;
      $("detail-subtitle").textContent = "Package " + item.id + " · received " + formatDate(item.received_at, { dateStyle: "medium", timeStyle: "short" });
      const terminalForm = $("terminal-status-form");
      terminalForm.reset();
      terminalForm.elements.package_id.value = item.id;
      terminalForm.hidden = !["admin", "concierge"].includes(state.role)
        || !["arrived", "notified"].includes(item.status);
      setMessage($("terminal-status-message"), "");
      target.replaceChildren();
      const grid = makeElement("div", "detail-grid");
      const fields = [
        ["Recipient", item.recipient_name],
        ["Unit", item.unit_number],
        ["Carrier", item.carrier],
        ["Sender", item.sender || "Not recorded"],
        ["Recipient contact", item.recipient_contact || "Restricted / not recorded"],
        ["Status", item.status],
        ["Received", formatDate(item.received_at, { dateStyle: "medium", timeStyle: "short" })],
        ["Last updated", formatDate(item.updated_at, { dateStyle: "medium", timeStyle: "short" })]
      ];
      for (const [label, value] of fields) {
        const field = makeElement("div", "detail-field");
        field.append(makeElement("small", "", label), makeElement("strong", "", value));
        grid.append(field);
      }
      target.append(grid, makeElement("h3", "detail-section-title", "Custody history"));
      if (!collections.length) {
        target.append(makeEmptyCard("No handover recorded", "The package has not been collected yet."));
      } else {
        for (const collection of collections) {
          const history = makeElement("div", "history-row");
          const left = makeElement("div", "");
          left.append(makeElement("strong", "", collection.recipient_name), makeElement("small", "", collection.verification_method.replaceAll("_", " ") + " · " + collection.collected_by));
          history.append(left, makeElement("small", "", formatDate(collection.handed_over_at, { dateStyle: "medium", timeStyle: "short" })));
          target.append(history);
        }
      }
    } catch (error) {
      target.replaceChildren(makeEmptyCard("Package details unavailable", error.message));
    }
  }

  async function connect(event) {
    event.preventDefault();
    const candidate = $("api-key").value.trim();
    if (!candidate) {
      setMessage($("auth-message"), "Enter your configured API key to continue.", true);
      $("api-key").focus();
      return;
    }
    const button = $("connect-button");
    setButtonBusy(button, true, "Connecting…");
    state.apiKey = candidate;
    try {
      await api("/api/v1/packages?limit=1");
      let role = "collector";
      try {
        await api("/api/v1/analytics/summary");
        role = "concierge";
        try {
          await api("/api/v1/notifications/outbox/failed?limit=1");
          role = "admin";
        } catch (error) {
          if (error.status !== 403) throw error;
        }
      } catch (error) {
        if (error.status !== 403) throw error;
      }
      state.role = role;
      $("api-key").value = "";
      updateConnection(true, role.toUpperCase());
      setMessage($("auth-message"), "Connected as " + role + ". Your API key remains in tab memory only.");
      toast("Secure PORCH session established.");
      if (role === "collector") showView("packages");
      else showView("overview");
      await refreshWorkspace();
      startPolling();
    } catch (error) {
      state.apiKey = "";
      updateConnection(false);
      setMessage($("auth-message"), error.message, true);
    } finally {
      setButtonBusy(button, false);
    }
  }

  function disconnect() {
    state.apiKey = "";
    state.role = "";
    state.page = 0;
    state.pagePackages = [];
    if (state.pollHandle) window.clearInterval(state.pollHandle);
    state.pollHandle = null;
    updateConnection(false);
    $("session-role").hidden = true;
    $("session-role").textContent = "";
    $("auth-message").textContent = "Disconnected. Enter an operator key to start a new session.";
    $("metric-total").textContent = "—";
    $("metric-arrived").textContent = "—";
    $("metric-notified").textContent = "—";
    $("metric-collected").textContent = "—";
    $("metric-pending").textContent = "—";
    $("notification-pending-count").textContent = "—";
    $("notification-failed-count").textContent = "—";
    $("completion-rate").textContent = "—";
    $("completion-caption").textContent = "Connect to view progress";
    $("completion-donut").style.background = "conic-gradient(var(--surface-3) 0 100%)";
    $("status-breakdown").replaceChildren(makeElement("div", "empty-inline", "Live package counts will appear here."));
    $("activity-list").replaceChildren(makeEmptyCard("Nothing to show yet", "Connect to view recorded operations."));
    setEmptyTable("Connect with an operator key to load packages.");
    $("pending-notice-list").replaceChildren(makeEmptyCard("Queue is waiting", "Connect to load pending events."));
    $("failed-notice-list").replaceChildren(makeEmptyCard("Recovery queue", "Administrator access is required to review failed events."));
    $("package-count").textContent = "0 RECORDS";
    $("table-message").textContent = "Package results appear here after connection.";
    $("refresh-label").textContent = "Connect to load live operations";
    $("last-updated").textContent = "Not synced";
    toast("Session disconnected.");
  }

  function startPolling() {
    if (state.pollHandle) window.clearInterval(state.pollHandle);
    state.pollHandle = window.setInterval(() => {
      if (state.apiKey && !document.hidden) refreshWorkspace();
    }, 45000);
  }

  function changeTheme() {
    const root = document.documentElement;
    const next = root.dataset.theme === "dark" ? "light" : "dark";
    root.dataset.theme = next;
    try { window.localStorage.setItem("porch-theme", next); } catch (_) { /* storage may be disabled */ }
    $("theme-toggle").setAttribute("aria-label", next === "dark" ? "Switch to light theme" : "Switch to dark theme");
    const themeColor = document.querySelector('meta[name="theme-color"]');
    if (themeColor) themeColor.content = next === "dark" ? "#101727" : "#111a2e";
  }

  function initialiseTheme() {
    try {
      const saved = window.localStorage.getItem("porch-theme");
      if (saved === "dark" || saved === "light") document.documentElement.dataset.theme = saved;
    } catch (_) { /* default theme remains usable */ }
    $("theme-toggle").setAttribute("aria-label", document.documentElement.dataset.theme === "dark" ? "Switch to light theme" : "Switch to dark theme");
  }

  function setupPWA() {
    if ("serviceWorker" in navigator) {
      window.addEventListener("load", () => {
        navigator.serviceWorker.register("/service-worker.js").catch(() => {});
      });
    }
    window.addEventListener("beforeinstallprompt", (event) => {
      event.preventDefault();
      state.installPrompt = event;
      $("install-button").hidden = false;
    });
    $("install-button").addEventListener("click", async () => {
      if (!state.installPrompt) return;
      state.installPrompt.prompt();
      await state.installPrompt.userChoice;
      state.installPrompt = null;
      $("install-button").hidden = true;
    });
  }

  function updateClock() {
    $("today-label").textContent = new Intl.DateTimeFormat(undefined, {
      weekday: "long", month: "long", day: "numeric"
    }).format(new Date()).toUpperCase();
  }

  $("auth-form").addEventListener("submit", connect);
  $("disconnect-button").addEventListener("click", disconnect);
  $("refresh-button").addEventListener("click", refreshWorkspace);
  $("export-page").addEventListener("click", exportCurrentPage);
  $("theme-toggle").addEventListener("click", changeTheme);
  $("reveal-key").addEventListener("click", () => {
    const input = $("api-key");
    const show = input.type === "password";
    input.type = show ? "text" : "password";
    $("reveal-key").textContent = show ? "Hide" : "Show";
    $("reveal-key").setAttribute("aria-label", show ? "Hide API key" : "Show API key");
  });

  document.querySelectorAll("[data-view]").forEach((tab) => {
    tab.addEventListener("click", () => showView(tab.dataset.view));
  });
  document.querySelectorAll("[data-open-view]").forEach((button) => {
    button.addEventListener("click", () => {
      showView(button.dataset.openView);
      if (button.dataset.openView === "packages") $("package-search").focus();
    });
  });

  $("package-form").addEventListener("submit", async (event) => {
    event.preventDefault();
    if (!state.apiKey) {
      setMessage($("form-message"), "Connect before registering a package.", true);
      return;
    }
    const form = event.currentTarget;
    const data = Object.fromEntries(new FormData(form).entries());
    for (const field of ["sender", "recipient_contact", "description"]) {
      if (!data[field]) data[field] = null;
    }
    const button = $("register-button");
    setButtonBusy(button, true, "Registering…");
    try {
      const created = await api("/api/v1/packages", { method: "POST", body: JSON.stringify(data) });
      form.reset();
      setMessage($("form-message"), "Package " + created.tracking_code + " was registered.");
      toast("Arrival registered and notification event queued.");
      state.page = 0;
      await refreshWorkspace();
    } catch (error) {
      setMessage($("form-message"), error.message, true);
    } finally {
      setButtonBusy(button, false);
    }
  });

  $("collection-form").addEventListener("submit", async (event) => {
    event.preventDefault();
    const form = event.currentTarget;
    const data = Object.fromEntries(new FormData(form).entries());
    const packageId = data.package_id;
    delete data.package_id;
    if (!data.verification_note) data.verification_note = null;
    const button = $("confirm-collection-button");
    setButtonBusy(button, true, "Saving handover…");
    try {
      await api("/api/v1/packages/" + encodeURIComponent(packageId) + "/collections", {
        method: "POST", body: JSON.stringify(data)
      });
      $("collection-dialog").close();
      toast("Collection recorded. Custody history updated.");
      await refreshWorkspace();
    } catch (error) {
      setMessage($("collection-message"), error.message, true);
    } finally {
      setButtonBusy(button, false);
    }
  });

  $("terminal-status-form").addEventListener("submit", async (event) => {
    event.preventDefault();
    if (!["admin", "concierge"].includes(state.role)) {
      setMessage($("terminal-status-message"), "Only administrators and concierges can change terminal status.", true);
      return;
    }
    const form = event.currentTarget;
    const data = Object.fromEntries(new FormData(form).entries());
    const packageId = data.package_id;
    delete data.package_id;
    const button = $("terminal-status-button");
    setButtonBusy(button, true, "Updating status…");
    try {
      await api("/api/v1/packages/" + encodeURIComponent(packageId) + "/status", {
        method: "POST",
        body: JSON.stringify(data)
      });
      $("detail-dialog").close();
      toast("Package status updated and audit event recorded.");
      await refreshWorkspace();
    } catch (error) {
      setMessage($("terminal-status-message"), error.message, true);
    } finally {
      setButtonBusy(button, false);
    }
  });

  $("close-collection-dialog").addEventListener("click", () => $("collection-dialog").close());
  $("close-detail-dialog").addEventListener("click", () => $("detail-dialog").close());
  $("toggle-intake").addEventListener("click", () => {
    const card = $("intake-card");
    const expanded = $("toggle-intake").getAttribute("aria-expanded") === "true";
    card.hidden = expanded;
    $("toggle-intake").setAttribute("aria-expanded", expanded ? "false" : "true");
    $("toggle-intake").textContent = expanded ? "＋ New arrival" : "− Close form";
  });

  for (const id of ["unit-filter", "status-filter"]) {
    $(id).addEventListener("change", () => {
      state.page = 0;
      loadPackages();
    });
  }
  $("package-search").addEventListener("input", () => {
    window.clearTimeout(state.searchHandle);
    state.searchHandle = window.setTimeout(applyLocalSearch, 140);
  });
  $("previous-page").addEventListener("click", () => {
    if (state.page > 0) {
      state.page -= 1;
      loadPackages();
    }
  });
  $("next-page").addEventListener("click", () => {
    if (state.pagePackages.length === PAGE_SIZE) {
      state.page += 1;
      loadPackages();
    }
  });

  document.addEventListener("keydown", (event) => {
    const active = document.activeElement;
    const typing = active && ["INPUT", "TEXTAREA", "SELECT"].includes(active.tagName);
    if (event.key === "/" && !typing) {
      event.preventDefault();
      showView("packages");
      $("package-search").focus();
    } else if ((event.key === "r" || event.key === "R") && !typing && state.apiKey) {
      refreshWorkspace();
    } else if (event.key === "Escape") {
      if ($("collection-dialog").open) $("collection-dialog").close();
      if ($("detail-dialog").open) $("detail-dialog").close();
    }
  });

  initialiseTheme();
  updateClock();
  setupPWA();
})();
