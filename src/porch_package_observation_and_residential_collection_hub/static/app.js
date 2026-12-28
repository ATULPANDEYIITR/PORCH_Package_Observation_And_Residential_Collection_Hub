(() => {
  "use strict";
  let apiKey = "";
  const $ = (id) => document.getElementById(id);
  const state = $("connection-state");
  const rows = $("package-rows");
  const formMessage = $("form-message");

  function setMessage(element, message, isError = false) {
    element.textContent = message;
    element.classList.toggle("error", isError);
  }

  async function api(path, options = {}) {
    if (!apiKey) throw new Error("Connect with an operator API key first.");
    const headers = new Headers(options.headers || {});
    headers.set("Authorization", "Bearer " + apiKey);
    if (options.body) headers.set("Content-Type", "application/json");
    const response = await fetch(path, { ...options, headers });
    const body = await response.json().catch(() => ({}));
    if (!response.ok) throw new Error(body.detail || "Request failed (" + response.status + ")");
    return body;
  }

  function addCell(row, content) {
    const cell = document.createElement("td");
    if (content instanceof Node) cell.append(content);
    else cell.textContent = content ?? "—";
    row.append(cell);
  }

  function renderPackages(packages) {
    rows.replaceChildren();
    if (!packages.length) {
      const row = document.createElement("tr");
      const cell = document.createElement("td");
      cell.colSpan = 6;
      cell.className = "empty-state";
      cell.textContent = "No package records match these filters.";
      row.append(cell);
      rows.append(row);
      return;
    }
    for (const item of packages) {
      const row = document.createElement("tr");
      const tracking = document.createElement("div");
      const code = document.createElement("strong");
      code.textContent = item.tracking_code;
      const id = document.createElement("small");
      id.textContent = item.id.slice(0, 8);
      tracking.append(code, id);
      addCell(row, tracking);
      const recipient = document.createElement("div");
      const name = document.createElement("strong");
      name.textContent = item.recipient_name;
      const unit = document.createElement("small");
      unit.textContent = item.unit_number;
      recipient.append(name, unit);
      addCell(row, recipient);
      addCell(row, item.carrier);
      const badge = document.createElement("span");
      badge.className = "status-pill status-" + item.status;
      badge.textContent = item.status;
      addCell(row, badge);
      addCell(row, new Date(item.received_at).toLocaleString());
      const actionCell = document.createElement("td");
      if (item.status === "arrived") {
        const button = document.createElement("button");
        button.className = "row-action";
        button.textContent = "Mark notified";
        button.addEventListener("click", () => acknowledge(item.id));
        actionCell.append(button);
      } else if (item.status === "notified") {
        const button = document.createElement("button");
        button.className = "row-action";
        button.textContent = "Verify collection";
        button.addEventListener("click", () => openCollection(item));
        actionCell.append(button);
      } else {
        actionCell.textContent = "—";
      }
      row.append(actionCell);
      rows.append(row);
    }
  }

  async function refresh() {
    if (!apiKey) return;
    const params = new URLSearchParams();
    const unit = $("unit-filter").value.trim();
    const statusFilter = $("status-filter").value;
    if (unit) params.set("unit_number", unit);
    if (statusFilter) params.set("status", statusFilter);
    try {
      const results = await Promise.all([
        api("/api/v1/packages?" + params.toString()),
        api("/api/v1/analytics/summary")
      ]);
      renderPackages(results[0]);
      $("metric-total").textContent = results[1].total_packages;
      $("metric-arrived").textContent = results[1].by_status.arrived;
      $("metric-notified").textContent = results[1].by_status.notified;
      $("metric-pending").textContent = results[1].pending_notifications;
      $("table-message").textContent = results[0].length + " record(s) shown. Metrics cover all registered packages.";
    } catch (error) {
      setMessage($("table-message"), error.message, true);
    }
  }

  async function acknowledge(packageId) {
    try {
      await api("/api/v1/packages/" + packageId + "/notifications/acknowledge", { method: "POST" });
      await refresh();
    } catch (error) {
      setMessage($("table-message"), error.message, true);
    }
  }

  function openCollection(item) {
    const dialog = $("collection-dialog");
    const form = $("collection-form");
    form.elements.package_id.value = item.id;
    form.elements.recipient_name.value = item.recipient_name;
    setMessage($("collection-message"), "");
    dialog.showModal();
  }

  $("connect-button").addEventListener("click", async () => {
    const candidate = $("api-key").value.trim();
    if (!candidate) return setMessage($("auth-message"), "Enter an API key.", true);
    apiKey = candidate;
    try {
      await api("/api/v1/packages?limit=1");
      $("api-key").value = "";
      $("refresh-button").disabled = false;
      state.textContent = "Connected";
      setMessage($("auth-message"), "Authenticated. The key remains in tab memory only.");
      await refresh();
    } catch (error) {
      apiKey = "";
      state.textContent = "Not connected";
      setMessage($("auth-message"), error.message, true);
    }
  });

  $("package-form").addEventListener("submit", async (event) => {
    event.preventDefault();
    const form = event.currentTarget;
    const data = Object.fromEntries(new FormData(form).entries());
    for (const key of ["sender", "recipient_contact", "description"]) if (!data[key]) data[key] = null;
    try {
      const created = await api("/api/v1/packages", { method: "POST", body: JSON.stringify(data) });
      form.reset();
      setMessage(formMessage, "Package " + created.tracking_code + " registered.");
      await refresh();
    } catch (error) {
      setMessage(formMessage, error.message, true);
    }
  });

  $("collection-form").addEventListener("submit", async (event) => {
    event.preventDefault();
    const form = event.currentTarget;
    const data = Object.fromEntries(new FormData(form).entries());
    const packageId = data.package_id;
    delete data.package_id;
    if (!data.verification_note) data.verification_note = null;
    try {
      await api("/api/v1/packages/" + packageId + "/collections", { method: "POST", body: JSON.stringify(data) });
      $("collection-dialog").close();
      await refresh();
    } catch (error) {
      setMessage($("collection-message"), error.message, true);
    }
  });

  $("refresh-button").addEventListener("click", refresh);
  $("unit-filter").addEventListener("change", refresh);
  $("status-filter").addEventListener("change", refresh);
  $("close-dialog").addEventListener("click", () => $("collection-dialog").close());
})();
