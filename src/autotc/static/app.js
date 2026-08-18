const ui = {
  state: null,
  status: null,
  activeView: "sources",
  toastTimer: null,
};

const viewMeta = {
  sources: ["STEP 01", "Sources"],
  teachers: ["STEP 02", "Teachers"],
  score: ["STEP 03", "Fit score"],
  resolve: ["STEP 04", "Resolve"],
  drafts: ["STEP 05", "Drafts"],
  send: ["STEP 06", "Send"],
};

const issueLabels = {
  missing_email: "Missing email",
  invalid_email: "Invalid email",
  duplicate_email: "Duplicate email",
  missing_source: "Missing source",
  missing_research: "Missing research",
};

function escapeHtml(value) {
  return String(value ?? "").replace(/[&<>'"]/g, (char) => ({
    "&": "&amp;", "<": "&lt;", ">": "&gt;", "'": "&#39;", '"': "&quot;",
  })[char]);
}

async function api(path, options = {}) {
  const response = await fetch(path, options);
  const payload = await response.json().catch(() => ({}));
  if (!response.ok) throw new Error(payload.detail || `Request failed (${response.status})`);
  return payload;
}

function jsonOptions(method, body) {
  return { method, headers: { "Content-Type": "application/json" }, body: JSON.stringify(body) };
}

function toast(message, type = "ok") {
  const element = document.querySelector("#toast");
  element.textContent = message;
  element.className = `toast show${type === "error" ? " error" : ""}`;
  clearTimeout(ui.toastTimer);
  ui.toastTimer = setTimeout(() => { element.className = "toast"; }, 3200);
}

async function refresh({ preserveText = false } = {}) {
  const [state, status] = await Promise.all([api("/api/state"), api("/api/status")]);
  ui.state = state;
  ui.status = status;
  render(preserveText);
}

function setView(name) {
  ui.activeView = name;
  document.querySelectorAll(".step").forEach((button) => button.classList.toggle("active", button.dataset.view === name));
  document.querySelectorAll(".view").forEach((view) => view.classList.toggle("active", view.id === `view-${name}`));
  document.querySelector("#view-number").textContent = viewMeta[name][0];
  document.querySelector("#view-title").textContent = viewMeta[name][1];
  window.scrollTo({ top: 0, behavior: "smooth" });
}

function render(preserveText = false) {
  const summary = ui.state.summary;
  document.querySelector("#nav-teachers").textContent = summary.teachers;
  document.querySelector("#nav-issues").textContent = summary.needs_info;
  document.querySelector("#nav-drafts").textContent = summary.drafts;
  document.querySelector("#nav-queue").textContent = summary.queued;
  renderStatus();
  renderSources();
  renderTeachers();
  renderScore(preserveText);
  renderIssues();
  renderDrafts();
  renderSend();
}

function renderStatus() {
  const modelReady = ui.status.model_configured;
  const smtpReady = ui.status.smtp_configured;
  document.querySelector("#model-status").textContent = modelReady ? "Configured" : "Not configured";
  document.querySelector("#smtp-status").textContent = smtpReady ? "Configured" : "Not configured";
  document.querySelector("#model-dot").classList.toggle("ready", modelReady);
  document.querySelector("#smtp-dot").classList.toggle("ready", smtpReady);
  document.querySelector("#score-live").disabled = !modelReady;
  document.querySelector("#draft-live").disabled = !modelReady;
}

function renderSources() {
  document.querySelector("#source-input").value = ui.state.sources.join("\n");
  document.querySelector("#source-count").textContent = `${ui.state.sources.length} source${ui.state.sources.length === 1 ? "" : "s"}`;
  const list = document.querySelector("#source-list");
  list.innerHTML = ui.state.sources.length ? ui.state.sources.map((url, index) => `
    <div class="source-item"><span>${String(index + 1).padStart(2, "0")}</span><a href="${escapeHtml(url)}" target="_blank" rel="noreferrer">${escapeHtml(url)}</a></div>
  `).join("") : '<div class="empty">No source URLs saved.</div>';
}

function metric(label, value) {
  return `<div class="metric"><span>${escapeHtml(label)}</span><strong>${value}</strong></div>`;
}

function filteredTeachers() {
  const query = document.querySelector("#teacher-search").value.trim().toLowerCase();
  const status = document.querySelector("#teacher-filter").value;
  return ui.state.teachers.filter((teacher) => {
    const haystack = [teacher.name, teacher.institution, teacher.department, teacher.research_summary, teacher.email].join(" ").toLowerCase();
    return (!query || haystack.includes(query)) && (status === "all" || teacher.status === status);
  });
}

function renderTeachers() {
  const s = ui.state.summary;
  document.querySelector("#teacher-summary").textContent = `${s.teachers} imported`;
  document.querySelector("#teacher-metrics").innerHTML = [
    metric("Total", s.teachers), metric("Shortlisted", s.shortlisted), metric("Needs info", s.needs_info), metric("Archived", s.filtered),
  ].join("");
  const rows = document.querySelector("#teacher-rows");
  const teachers = filteredTeachers();
  rows.innerHTML = teachers.length ? teachers.map((teacher) => `
    <tr>
      <td class="name-cell"><strong>${escapeHtml(teacher.name)}</strong><span>${escapeHtml(teacher.title || "No title")}</span></td>
      <td>${escapeHtml(teacher.institution || teacher.department || "—")}</td>
      <td>${escapeHtml(teacher.email || "—")}</td>
      <td>${teacher.score ?? "—"}</td>
      <td><span class="status ${teacher.status}">${escapeHtml(teacher.status.replace("_", " "))}</span></td>
      <td><button class="link-button edit-teacher" data-id="${escapeHtml(teacher.id)}">Edit</button></td>
    </tr>
  `).join("") : '<tr><td colspan="6" class="empty">No matching teacher records.</td></tr>';
  document.querySelectorAll(".edit-teacher").forEach((button) => button.addEventListener("click", () => openTeacher(button.dataset.id)));
}

function renderScore(preserveText) {
  if (!preserveText) {
    document.querySelector("#profile-text").value = ui.state.candidate_profile;
    document.querySelector("#template-text").value = ui.state.letter_template;
  }
  const ready = Boolean(ui.state.candidate_profile.trim() && ui.state.teachers.length);
  document.querySelector("#score-ready").textContent = ready ? `${ui.state.teachers.length} records ready` : "Profile and teacher records required";
  document.querySelector("#score-mock").disabled = !ready;
  document.querySelector("#score-live").disabled = !ready || !ui.status.model_configured;
}

function renderIssues() {
  const issues = ui.state.teachers.filter((teacher) => teacher.status === "needs_info");
  document.querySelector("#issue-summary").textContent = `${issues.length} record${issues.length === 1 ? "" : "s"} need attention`;
  document.querySelector("#issue-list").innerHTML = issues.length ? issues.map((teacher) => `
    <div class="issue-item">
      <div><strong>${escapeHtml(teacher.name)}</strong><span>${escapeHtml(teacher.institution || teacher.department || "—")}</span></div>
      <div class="issue-tags">${teacher.issues.map((issue) => `<span class="issue-tag">${escapeHtml(issueLabels[issue] || issue)}</span>`).join("")}</div>
      <button class="secondary edit-issue" data-id="${escapeHtml(teacher.id)}">Resolve</button>
    </div>
  `).join("") : '<div class="empty">No unresolved records.</div>';
  document.querySelectorAll(".edit-issue").forEach((button) => button.addEventListener("click", () => openTeacher(button.dataset.id)));
}

function renderDrafts() {
  const drafts = Object.values(ui.state.drafts);
  document.querySelector("#draft-summary").textContent = `${ui.state.summary.reviewed} of ${drafts.length} reviewed`;
  document.querySelector("#draft-list").innerHTML = drafts.length ? drafts.map((draft) => {
    const teacher = ui.state.teachers.find((item) => item.id === draft.teacher_id);
    return `<div class="draft-item">
      <div><strong>${escapeHtml(teacher?.name || draft.teacher_id)}</strong><span>${escapeHtml(teacher?.email || "")}</span></div>
      <div class="draft-subject">${escapeHtml(draft.subject)}</div>
      <span class="review-mark${draft.reviewed ? "" : " pending"}">${draft.reviewed ? "Reviewed" : "Pending"}</span>
      <button class="secondary edit-draft" data-id="${escapeHtml(draft.teacher_id)}">Review</button>
    </div>`;
  }).join("") : '<div class="empty">No drafts generated.</div>';
  document.querySelectorAll(".edit-draft").forEach((button) => button.addEventListener("click", () => openDraft(button.dataset.id)));
  const canGenerate = ui.state.summary.shortlisted > 0 && ui.state.candidate_profile.trim();
  document.querySelector("#draft-mock").disabled = !canGenerate;
  document.querySelector("#draft-live").disabled = !canGenerate || !ui.status.model_configured;
}

function renderSend() {
  const queue = ui.state.teachers.filter((teacher) => {
    const draft = ui.state.drafts[teacher.id];
    return teacher.status === "shortlisted" && !teacher.issues.length && draft?.reviewed;
  });
  document.querySelector("#queue-summary").textContent = `${queue.length} ready`;
  document.querySelector("#queue-list").innerHTML = queue.length ? queue.map((teacher) => `
    <div class="queue-item"><strong>${escapeHtml(teacher.name)}</strong><span>${escapeHtml(teacher.email)}</span><span>${escapeHtml(ui.state.drafts[teacher.id].subject)}</span></div>
  `).join("") : '<div class="empty">No reviewed drafts are ready.</div>';
  document.querySelector("#preview-send").disabled = !queue.length || ui.state.active_job?.status === "running";
  const liveReady = ui.status.smtp_configured && ui.status.send_enabled && queue.length && ui.state.active_job?.status !== "running";
  document.querySelector("#send-gate").textContent = ui.status.send_enabled ? (ui.status.smtp_configured ? "Enabled" : "SMTP incomplete") : "Disabled in .env";
  document.querySelector("#open-send-dialog").disabled = !liveReady;
  document.querySelector("#send-dialog-copy").textContent = `${queue.length} reviewed message${queue.length === 1 ? "" : "s"} will be sent with ${ui.state.materials.filter((m) => m.attach_to_email).length} attachment${ui.state.materials.filter((m) => m.attach_to_email).length === 1 ? "" : "s"}.`;
  renderMaterials();
  renderLog();
}

function renderMaterials() {
  const container = document.querySelector("#material-list");
  container.innerHTML = ui.state.materials.length ? ui.state.materials.map((material) => `
    <div class="material-item"><strong>${escapeHtml(material.name)}</strong><div class="material-controls"><label><input class="material-attach" data-id="${escapeHtml(material.id)}" type="checkbox" ${material.attach_to_email ? "checked" : ""}>Attach</label><button class="link-button delete-material" data-id="${escapeHtml(material.id)}">Remove</button></div></div>
  `).join("") : '<div class="empty">No local materials.</div>';
  document.querySelectorAll(".material-attach").forEach((input) => input.addEventListener("change", async () => {
    await runAction(() => api(`/api/materials/${input.dataset.id}`, jsonOptions("PATCH", { attach_to_email: input.checked })), "Attachment updated");
  }));
  document.querySelectorAll(".delete-material").forEach((button) => button.addEventListener("click", async () => {
    await runAction(() => api(`/api/materials/${button.dataset.id}`, { method: "DELETE" }), "Material removed");
  }));
}

function renderLog() {
  const entries = [...ui.state.send_log].reverse().slice(0, 30);
  document.querySelector("#activity-log").innerHTML = entries.length ? entries.map((entry) => `
    <div class="log-item"><time>${escapeHtml(new Date(entry.timestamp).toLocaleString())}</time><strong>${escapeHtml(entry.teacher_name)}</strong><span>${escapeHtml(entry.email)}</span><span class="status ${entry.status === "sent" ? "sent" : "active"}">${escapeHtml(entry.status)}</span></div>
  `).join("") : '<div class="empty">No delivery activity.</div>';
}

function openTeacher(id) {
  const teacher = ui.state.teachers.find((item) => item.id === id);
  if (!teacher) return;
  document.querySelector("#edit-teacher-id").value = id;
  document.querySelector("#edit-name").value = teacher.name;
  document.querySelector("#edit-email").value = teacher.email;
  document.querySelector("#edit-institution").value = teacher.institution;
  document.querySelector("#edit-department").value = teacher.department;
  document.querySelector("#edit-title").value = teacher.title;
  document.querySelector("#edit-homepage").value = teacher.homepage;
  document.querySelector("#edit-research").value = teacher.research_summary;
  document.querySelector("#teacher-dialog").showModal();
}

function openDraft(id) {
  const draft = ui.state.drafts[id];
  const teacher = ui.state.teachers.find((item) => item.id === id);
  if (!draft) return;
  document.querySelector("#edit-draft-id").value = id;
  document.querySelector("#draft-teacher-name").textContent = teacher?.name || "Draft";
  document.querySelector("#edit-subject").value = draft.subject;
  document.querySelector("#edit-body").value = draft.body;
  document.querySelector("#edit-reviewed").checked = draft.reviewed;
  document.querySelector("#draft-dialog").showModal();
}

async function runAction(action, successMessage, preserveText = false) {
  try {
    ui.state = await action();
    if (successMessage) toast(successMessage);
    await refresh({ preserveText });
  } catch (error) {
    toast(error.message, "error");
  }
}

async function upload(kind, file) {
  if (!file) return;
  const form = new FormData();
  form.append("file", file);
  await runAction(() => api(`/api/materials/${kind}`, { method: "POST", body: form }), `${file.name} added`);
}

async function runModel(path, mode, label) {
  if (mode === "live" && !window.confirm(`${label} will call the configured model endpoint and may incur cost. Continue?`)) return;
  await runAction(() => api(path, jsonOptions("POST", { mode, confirm_cost: mode === "live" })), `${label} complete`);
}

async function pollJob() {
  for (let attempt = 0; attempt < 240; attempt += 1) {
    await new Promise((resolve) => setTimeout(resolve, 500));
    await refresh();
    if (ui.state.active_job?.status !== "running") {
      const failed = ui.state.active_job?.status === "failed";
      toast(failed ? ui.state.active_job.error : "Queue complete", failed ? "error" : "ok");
      return;
    }
  }
  toast("Queue is still running", "error");
}

document.querySelectorAll(".step").forEach((button) => button.addEventListener("click", () => setView(button.dataset.view)));
document.querySelector("#refresh-button").addEventListener("click", () => refresh().then(() => toast("Workspace refreshed")).catch((error) => toast(error.message, "error")));
document.querySelector("#save-sources").addEventListener("click", async () => {
  const sources = document.querySelector("#source-input").value.split(/\r?\n/).map((line) => line.trim()).filter(Boolean);
  await runAction(() => api("/api/sources", jsonOptions("PUT", { sources })), "Sources saved");
});
document.querySelector("#copy-agent-task").addEventListener("click", async () => {
  const sources = document.querySelector("#source-input").value.trim();
  const prompt = `Use $autotc-outreach to inspect and collect faculty from these source URLs, then import the normalized records into this local AutoTC project:\n${sources}`;
  try { await navigator.clipboard.writeText(prompt); document.querySelector("#copy-status").textContent = "Copied"; } catch { toast("Clipboard access was unavailable", "error"); }
});
document.querySelector("#teacher-file").addEventListener("change", async (event) => {
  const file = event.target.files[0];
  if (!file) return;
  try {
    const parsed = JSON.parse(await file.text());
    const teachers = Array.isArray(parsed) ? parsed : parsed.teachers;
    if (!Array.isArray(teachers)) throw new Error("JSON needs an array or teachers array");
    const replace = !ui.state.teachers.length || window.confirm("Replace the current teacher records? Cancel appends and updates by ID.");
    await runAction(() => api("/api/teachers/import", jsonOptions("POST", { teachers, replace })), `${teachers.length} records imported`);
  } catch (error) { toast(error.message, "error"); }
  event.target.value = "";
});
document.querySelector("#teacher-search").addEventListener("input", renderTeachers);
document.querySelector("#teacher-filter").addEventListener("change", renderTeachers);
document.querySelector("#validate-teachers").addEventListener("click", () => runAction(() => api("/api/teachers/validate", { method: "POST" }), "Records validated"));
document.querySelector("#resolve-validate").addEventListener("click", () => runAction(() => api("/api/teachers/validate", { method: "POST" }), "Records validated"));
document.querySelector("#save-teacher").addEventListener("click", async () => {
  const id = document.querySelector("#edit-teacher-id").value;
  const payload = { name: document.querySelector("#edit-name").value, email: document.querySelector("#edit-email").value, institution: document.querySelector("#edit-institution").value, department: document.querySelector("#edit-department").value, title: document.querySelector("#edit-title").value, homepage: document.querySelector("#edit-homepage").value, research_summary: document.querySelector("#edit-research").value };
  await runAction(() => api(`/api/teachers/${id}`, jsonOptions("PATCH", payload)), "Teacher updated");
  document.querySelector("#teacher-dialog").close();
});
document.querySelector("#save-text").addEventListener("click", () => runAction(() => api("/api/text", jsonOptions("PUT", { candidate_profile: document.querySelector("#profile-text").value, letter_template: document.querySelector("#template-text").value })), "Profile saved"));
document.querySelector("#profile-file").addEventListener("change", (event) => upload("profile", event.target.files[0]).finally(() => { event.target.value = ""; }));
document.querySelector("#template-file").addEventListener("change", (event) => upload("template", event.target.files[0]).finally(() => { event.target.value = ""; }));
document.querySelector("#attachment-file").addEventListener("change", (event) => upload("attachment", event.target.files[0]).finally(() => { event.target.value = ""; }));
document.querySelector("#score-mock").addEventListener("click", () => runModel("/api/score", "mock", "Assessment"));
document.querySelector("#score-live").addEventListener("click", () => runModel("/api/score", "live", "Assessment"));
document.querySelector("#draft-mock").addEventListener("click", () => runModel("/api/drafts/generate", "mock", "Draft generation"));
document.querySelector("#draft-live").addEventListener("click", () => runModel("/api/drafts/generate", "live", "Draft generation"));
document.querySelector("#save-draft").addEventListener("click", async () => {
  const id = document.querySelector("#edit-draft-id").value;
  const payload = { subject: document.querySelector("#edit-subject").value, body: document.querySelector("#edit-body").value, reviewed: document.querySelector("#edit-reviewed").checked };
  await runAction(() => api(`/api/drafts/${id}`, jsonOptions("PATCH", payload)), "Draft saved");
  document.querySelector("#draft-dialog").close();
});
document.querySelector("#preview-send").addEventListener("click", async () => {
  await runAction(() => api("/api/send", jsonOptions("POST", { mode: "dry_run" })), "Preview queue started");
  pollJob();
});
document.querySelector("#open-send-dialog").addEventListener("click", () => { document.querySelector("#send-confirmation").value = ""; document.querySelector("#send-dialog").showModal(); });
document.querySelector("#confirm-send").addEventListener("click", async () => {
  const confirmation = document.querySelector("#send-confirmation").value;
  await runAction(() => api("/api/send", jsonOptions("POST", { mode: "live", confirmation })), "Live queue started");
  if (ui.state.active_job?.status === "running") { document.querySelector("#send-dialog").close(); pollJob(); }
});

refresh().catch((error) => toast(error.message, "error"));
