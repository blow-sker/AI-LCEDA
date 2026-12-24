const state = {
  projects: [],
  selectedId: null,
  status: null,
};

const $ = (id) => document.getElementById(id);
const requirementInput = $("requirement");
const createButton = $("create-button");
const formMessage = $("form-message");

const stageLabels = {
  requirements: "需求分析",
  selection: "器件选型",
  schematic: "原理图",
  pcb: "PCB 设计",
  verification: "规则验证",
  delivery: "制造交付",
};

function escapeHtml(value) {
  return String(value)
    .replaceAll("&", "&amp;")
    .replaceAll("<", "&lt;")
    .replaceAll(">", "&gt;")
    .replaceAll('"', "&quot;")
    .replaceAll("'", "&#039;");
}

function formatTime(value) {
  const date = new Date(value);
  return Number.isNaN(date.getTime()) ? value : date.toLocaleString("zh-CN", { hour12: false });
}

async function api(path, options = {}) {
  const response = await fetch(path, options);
  const payload = await response.json();
  if (!response.ok || !payload.ok) {
    throw new Error(payload.message || payload.error || `HTTP ${response.status}`);
  }
  return payload;
}

async function loadStatus() {
  const payload = await api("/api/status");
  state.status = payload;
  $("version-label").textContent = `v${payload.version}`;

  const checks = payload.environment.checks;
  const modelChip = $("model-chip");
  const edaChip = $("eda-chip");
  modelChip.className = `status-chip ${checks.deepseek_api_key.configured ? "ready" : "missing"}`;
  modelChip.innerHTML = `<i></i>DeepSeek ${checks.deepseek_api_key.configured ? "已配置" : "未配置"}`;
  edaChip.className = `status-chip ${checks.jlceda_cli.configured ? "ready" : "missing"}`;
  edaChip.innerHTML = `<i></i>嘉立创 CLI ${checks.jlceda_cli.configured ? "已配置" : "未配置"}`;
}

async function loadProjects() {
  const payload = await api("/api/projects");
  state.projects = payload.projects;
  if (!state.selectedId && state.projects.length) {
    state.selectedId = state.projects[0].id;
  }
  renderProjectList();
  if (state.selectedId) {
    const selected = state.projects.find((item) => item.id === state.selectedId);
    if (selected) renderProject(selected);
  }
}

function renderProjectList() {
  const list = $("project-list");
  if (!state.projects.length) {
    list.innerHTML = '<div class="list-placeholder">还没有本地项目，从左侧输入第一条需求。</div>';
    return;
  }
  list.innerHTML = state.projects.map((project) => `
    <button class="project-item ${project.id === state.selectedId ? "active" : ""}" data-project-id="${project.id}" type="button">
      <strong>${escapeHtml(project.title)}</strong>
      <span>${escapeHtml(stageLabels[project.stage] || project.stage)} · ${escapeHtml(formatTime(project.updated_at))}</span>
    </button>
  `).join("");
  list.querySelectorAll("[data-project-id]").forEach((button) => {
    button.addEventListener("click", () => selectProject(button.dataset.projectId));
  });
}

function renderProject(project) {
  $("empty-state").hidden = true;
  $("project-detail").hidden = false;
  $("project-title").textContent = project.title;
  $("project-requirement").textContent = project.requirement;
  $("project-phase").textContent = stageLabels[project.stage] || project.stage;
  $("project-meta").innerHTML = `
    <span class="meta-item">ID ${escapeHtml(project.id.slice(0, 8))}</span>
    <span class="meta-item">状态 ${escapeHtml(project.status)}</span>
    <span class="meta-item">模型 ${escapeHtml(project.model.provider)} / ${escapeHtml(project.model.status)}</span>
    <span class="meta-item">创建 ${escapeHtml(formatTime(project.created_at))}</span>
  `;
  document.querySelectorAll("#workflow li").forEach((item) => {
    item.classList.toggle("current", item.dataset.stage === project.stage);
  });
}

function selectProject(projectId) {
  const project = state.projects.find((item) => item.id === projectId);
  if (!project) return;
  state.selectedId = projectId;
  renderProject(project);
  renderProjectList();
}

async function createProject() {
  const requirement = requirementInput.value.trim();
  formMessage.textContent = "";
  if (requirement.length < 8) {
    formMessage.textContent = "请至少输入 8 个字符，说明你要开发的硬件。";
    requirementInput.focus();
    return;
  }

  createButton.disabled = true;
  createButton.firstChild.textContent = "正在登记项目 ";
  try {
    const payload = await api("/api/projects", {
      method: "POST",
      headers: { "Content-Type": "application/json" },
      body: JSON.stringify({ requirement }),
    });
    state.selectedId = payload.project.id;
    await loadProjects();
    renderProject(payload.project);
  } catch (error) {
    formMessage.textContent = `创建失败：${error.message}`;
  } finally {
    createButton.disabled = false;
    createButton.firstChild.textContent = "创建本地项目 ";
  }
}

document.querySelectorAll("[data-example]").forEach((button) => {
  button.addEventListener("click", () => {
    requirementInput.value = button.dataset.example;
    requirementInput.focus();
  });
});

createButton.addEventListener("click", createProject);
$("refresh-button").addEventListener("click", async () => {
  await loadStatus();
  await loadProjects();
});

Promise.all([loadStatus(), loadProjects()]).catch((error) => {
  formMessage.textContent = `本地服务连接失败：${error.message}`;
});
