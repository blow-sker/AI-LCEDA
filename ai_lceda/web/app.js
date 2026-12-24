const state = {
  projects: [],
  selectedId: null,
  status: null,
  view: "home",
};

const $ = (id) => document.getElementById(id);
const app = $("app");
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

function showView(view, { updateHash = true, scroll = true } = {}) {
  const nextView = view === "maker" ? "maker" : "home";
  state.view = nextView;
  app.dataset.view = nextView;
  $("home-view").hidden = nextView !== "home";
  $("maker-view").hidden = nextView !== "maker";

  if (updateHash) {
    const nextHash = nextView === "maker" ? "#maker" : "#top";
    if (window.location.hash !== nextHash) {
      window.history.pushState({ view: nextView }, "", nextHash);
    }
  }
  if (scroll) window.scrollTo({ top: 0, behavior: "smooth" });
  if (nextView === "maker") {
    window.setTimeout(() => requirementInput.focus({ preventScroll: true }), 420);
  }
}

function routeFromLocation() {
  const hash = window.location.hash;
  if (hash.startsWith("#project/")) {
    state.selectedId = hash.slice("#project/".length);
    showView("maker", { updateHash: false });
    return;
  }
  const isSectionAnchor = hash.startsWith("#") && !["#top", "#maker"].includes(hash);
  showView(hash === "#maker" ? "maker" : "home", {
    updateHash: false,
    scroll: !isSectionAnchor,
  });
}

const showcaseContent = {
  spec: {
    step: "01 / 05",
    heading: "把一句话变成可执行规格",
    copy: "拆解供电、接口、器件、尺寸、成本和供应链约束，缺失参数显式标记为假设，关键锁定项由用户确认。",
    list: ["结构化需求与假设", "功能模块和电源树", "机器可校验的验收指标"],
    filename: "project.spec.json",
  },
  selection: {
    step: "02 / 05",
    heading: "在真实供应链中完成选型",
    copy: "按电气参数、封装、库存、价格、生命周期和替代料比较器件，并同步生成原理图属性与下单 BOM。",
    list: ["参数与封装交叉校验", "立创供应链可用性", "成本、替代料与风险"],
    filename: "bom.selection.json",
  },
  schematic: {
    step: "03 / 05",
    heading: "生成原生可编辑原理图",
    copy: "通过嘉立创 EDA Source API 写入器件、导线、网络标签和连接关系，等待文档一致后执行 ERC。",
    list: ["模块化连接关系", "引脚几何与网络检查", "ERC 错误定位与修复"],
    filename: "schematic.plan.json",
  },
  pcb: {
    step: "04 / 05",
    heading: "把电路转换成可制造版图",
    copy: "根据供电、接口、热和结构约束完成分区布局、关键网络布线、铺铜、丝印与规则验证。",
    list: ["固定接口和安装孔", "电源与关键网络优先", "DRC / DFM 闭环"],
    filename: "pcb.implementation.json",
  },
  delivery: {
    step: "05 / 05",
    heading: "交付可进入下单流程的完整工程包",
    copy: "统一输出原生工程、BOM、Gerber、钻孔、贴片坐标、装配说明和可追溯验证报告。",
    list: ["原生 .eprj3 工程", "制造与贴片文件", "版本、日志和验收证据"],
    filename: "manufacturing.package.json",
  },
};

let showcaseTimer = null;

function showShowcase(stage) {
  const content = showcaseContent[stage];
  if (!content) return;
  document.querySelectorAll("[data-showcase]").forEach((button) => {
    const selected = button.dataset.showcase === stage;
    button.classList.toggle("active", selected);
    button.setAttribute("aria-selected", String(selected));
  });
  document.querySelectorAll("[data-preview]").forEach((panel) => {
    panel.hidden = panel.dataset.preview !== stage;
  });
  document.querySelector(".showcase-step").textContent = content.step;
  $("showcase-heading").textContent = content.heading;
  $("showcase-copy").textContent = content.copy;
  $("showcase-list").innerHTML = content.list.map((item) => `<li>${escapeHtml(item)}</li>`).join("");
  $("preview-filename").textContent = content.filename;
}

function startShowcaseRotation() {
  const stages = Object.keys(showcaseContent);
  let index = 0;
  window.clearInterval(showcaseTimer);
  showcaseTimer = window.setInterval(() => {
    if (state.view !== "home" || document.hidden) return;
    index = (index + 1) % stages.length;
    showShowcase(stages[index]);
  }, 5200);
}

async function loadStatus() {
  const payload = await api("/api/status");
  state.status = payload;
  const checks = payload.environment.checks;
  const modelReady = checks.deepseek_api_key.configured;
  const edaReady = checks.jlceda_cli.configured;

  document.querySelectorAll("[data-model-chip]").forEach((chip) => {
    chip.className = `status-chip ${modelReady ? "ready" : "missing"}`;
    chip.innerHTML = `<i></i>DeepSeek ${modelReady ? "已配置" : "未配置"}`;
  });
  document.querySelectorAll("[data-eda-chip]").forEach((chip) => {
    chip.className = `status-chip ${edaReady ? "ready" : "missing"}`;
    chip.innerHTML = `<i></i>嘉立创 CLI ${edaReady ? "已配置" : "未配置"}`;
  });
  const runtime = $("home-runtime");
  runtime.classList.toggle("ready", edaReady && modelReady);
  runtime.innerHTML = `<i></i>${edaReady ? "本地工具已就绪" : "本地智能体运行中"}`;
}

async function loadProjects() {
  const payload = await api("/api/projects");
  state.projects = payload.projects;
  if (!state.selectedId && state.projects.length) {
    state.selectedId = state.projects[0].id;
  } else if (state.selectedId && !state.projects.some((item) => item.id === state.selectedId)) {
    state.selectedId = state.projects[0]?.id || null;
  }
  renderProjectList();
  renderHomeRecent();
  const selected = state.projects.find((item) => item.id === state.selectedId);
  if (selected) renderProject(selected);
  else {
    $("empty-state").hidden = false;
    $("project-detail").hidden = true;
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
  bindProjectButtons(list);
}

function renderHomeRecent() {
  const list = $("home-recent-list");
  const continueButton = $("continue-project");
  if (!state.projects.length) {
    list.innerHTML = '<div class="recent-placeholder">还没有项目。进入工作台，写下第一条硬件需求。</div>';
    continueButton.hidden = true;
    return;
  }

  const latest = state.projects[0];
  continueButton.hidden = false;
  continueButton.textContent = `继续：${latest.title.slice(0, 18)}${latest.title.length > 18 ? "…" : ""}`;
  list.innerHTML = state.projects.slice(0, 4).map((project, index) => `
    <button class="recent-card ${index === 0 ? "recent-card-featured" : ""}" data-project-id="${project.id}" type="button">
      <span class="recent-number">0${index + 1}</span>
      <div>
        <small>${escapeHtml(stageLabels[project.stage] || project.stage)}</small>
        <strong>${escapeHtml(project.title)}</strong>
        <p>${escapeHtml(project.requirement)}</p>
      </div>
      <span class="recent-arrow">↗</span>
    </button>
  `).join("");
  bindProjectButtons(list);
}

function bindProjectButtons(container) {
  container.querySelectorAll("[data-project-id]").forEach((button) => {
    button.addEventListener("click", () => openProject(button.dataset.projectId));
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
  document.querySelectorAll("#workflow-list li").forEach((item) => {
    item.classList.toggle("current", item.dataset.stage === project.stage);
  });
}

function openProject(projectId) {
  const project = state.projects.find((item) => item.id === projectId);
  if (!project) return;
  state.selectedId = projectId;
  renderProject(project);
  renderProjectList();
  showView("maker");
  window.history.replaceState({ view: "maker", projectId }, "", `#project/${projectId}`);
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
  $("create-button-label").textContent = "正在登记项目";
  try {
    const payload = await api("/api/projects", {
      method: "POST",
      headers: { "Content-Type": "application/json" },
      body: JSON.stringify({ requirement }),
    });
    state.selectedId = payload.project.id;
    await loadProjects();
    renderProject(payload.project);
    showView("maker", { updateHash: false });
    window.history.replaceState(
      { view: "maker", projectId: payload.project.id },
      "",
      `#project/${payload.project.id}`,
    );
  } catch (error) {
    formMessage.textContent = `创建失败：${error.message}`;
  } finally {
    createButton.disabled = false;
    $("create-button-label").textContent = "创建本地项目";
  }
}

document.querySelectorAll("[data-example]").forEach((button) => {
  button.addEventListener("click", () => {
    requirementInput.value = button.dataset.example;
    requirementInput.focus();
  });
});

$("enter-maker").addEventListener("click", () => showView("maker"));
$("enter-maker-top").addEventListener("click", () => showView("maker"));
document.querySelectorAll("[data-enter-maker]").forEach((button) => {
  button.addEventListener("click", () => showView("maker"));
});
document.querySelectorAll("[data-showcase]").forEach((button) => {
  button.addEventListener("click", () => {
    showShowcase(button.dataset.showcase);
    startShowcaseRotation();
  });
});
$("back-home").addEventListener("click", () => showView("home"));
$("brand-home").addEventListener("click", () => showView("home"));
$("continue-project").addEventListener("click", () => {
  if (!state.projects.length) return;
  openProject(state.projects[0].id);
});
$("refresh-button").addEventListener("click", async () => {
  await loadStatus();
  await loadProjects();
});
$("home-refresh").addEventListener("click", loadProjects);
createButton.addEventListener("click", createProject);

window.addEventListener("hashchange", routeFromLocation);
window.addEventListener("popstate", routeFromLocation);

routeFromLocation();
showShowcase("spec");
startShowcaseRotation();
Promise.all([loadStatus(), loadProjects()]).catch((error) => {
  formMessage.textContent = `本地服务连接失败：${error.message}`;
});
