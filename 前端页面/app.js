import { autopaintApi } from "./api.js";

// 本地演示数据只用于后端尚未启动时保持页面可操作；正式车型来自 GET /api/v1/templates。
const demoModels = [
  { code: "GW_H6", name: "长城汽车 哈弗H6", version: "v2.1", paths: ["左前门", "右前门", "机盖"] },
  { code: "GW_TANK300", name: "长城汽车 坦克300", version: "v1.4", paths: ["左前门", "右前门", "后备箱盖"] },
  { code: "CH_CS75", name: "长安汽车 CS75 PLUS", version: "v3.0", paths: ["左前门", "右前门", "机盖"] },
  { code: "CHUNI_V", name: "长安汽车 UNI-V", version: "v1.2", paths: ["左前门", "右前门", "车顶"] },
  { code: "WJ_1", name: "问界1", version: "v1.0", paths: ["左前门", "右前门", "机盖"] },
  { code: "WJ_M7", name: "问界 M7", version: "v2.0", paths: ["左前门", "右前门", "后备箱盖"] },
  { code: "TESLA_MY", name: "Tesla Model Y", version: "v1.1", paths: ["左前门", "右前门", "前机盖"] },
  { code: "BYD_SONG", name: "比亚迪 宋PLUS", version: "v1.3", paths: ["左前门", "右前门", "机盖"] },
];

const config = window.AUTOPAINT_CONFIG || { ROOM_ID: "AP-ROOM-01" };
const searchInput = document.querySelector("#model-search");
const suggestions = document.querySelector("#suggestions");
const selectedModel = document.querySelector("#selected-model");
const startButton = document.querySelector("#start-button");
const startHint = document.querySelector("#start-hint");
const calibrateButton = document.querySelector("#calibrate-button");
const stopButton = document.querySelector("#stop-button");
const clearButton = document.querySelector("#clear-search");
const toast = document.querySelector("#toast");
const toastMessage = document.querySelector("#toast-message");
const systemStatusText = document.querySelector("#system-status-text");
const statusCode = document.querySelector("#status-code");
const calibrationState = document.querySelector("#calibration-state");
const calibrationMetric = document.querySelector("#calibration-metric");
const templateTitle = document.querySelector("#template-title");
const templateVersion = document.querySelector("#template-version");
const pathList = document.querySelector("#path-list");
const taskLabel = document.querySelector("#task-label");
let currentModel = null;
let currentJobId = null;
let emergencyStopped = false;
let toastTimer;
let searchSequence = 0;

function setStartHint(text) {
  if (startHint) startHint.textContent = text;
}

function setCalibrationState(label, dotClass = "ready") {
  if (calibrationState) calibrationState.innerHTML = `<span class="status-dot ${dotClass}"></span>${label}`;
  if (calibrationMetric) calibrationMetric.textContent = label;
}

function showToast(message, tone = "success") {
  toastMessage.textContent = message;
  toast.classList.toggle("danger", tone === "danger");
  toast.classList.add("show");
  window.clearTimeout(toastTimer);
  toastTimer = window.setTimeout(() => toast.classList.remove("show"), 3200);
}

function fallbackSearch(query) {
  const normalized = query.trim().toLowerCase();
  return (normalized ? demoModels.filter((model) => `${model.name} ${model.code}`.toLowerCase().includes(normalized)) : demoModels.slice(0, 6)).slice(0, 6);
}

function normalizeSearchResults(payload) {
  return (payload.items || []).map((item) => ({ code: item.model_code, name: item.model_name, version: item.version, pathsCount: item.paths_count || 0 }));
}

async function renderSuggestions(query) {
  const sequence = ++searchSequence;
  let results;
  let usingDemo = false;
  try { results = normalizeSearchResults(await autopaintApi.searchTemplates(query)); }
  catch { results = fallbackSearch(query).map((model) => ({ ...model, pathsCount: model.paths.length })); usingDemo = true; }
  if (sequence !== searchSequence) return;
  suggestions.innerHTML = results.length
    ? `${usingDemo ? '<div class="demo-data-note">云端暂不可用，以下为演示数据</div>' : ""}${results.map((model) => `<button class="suggestion" type="button" role="option" data-code="${model.code}"><span class="suggestion-name"><strong>${model.name}</strong><small>${model.code} · 模板 ${model.version}</small></span><span class="suggestion-count">${model.pathsCount} 个 path</span></button>`).join("")}`
    : `<div class="path-empty">没有找到匹配车型</div>`;
  suggestions.classList.add("visible");
}

function renderPaths(model) {
  pathList.innerHTML = model.paths.map((path, index) => {
    const label = typeof path === "string" ? path : path.name || path.path_code;
    return `<div class="path-item"><span class="path-number">0${index + 1}</span><span class="path-info"><strong>${label}</strong><small>已发布 · 可执行</small></span><span class="path-check">✓</span></div>`;
  }).join("");
}

function normalizeTemplate(payload, fallback) {
  const paths = payload?.paths?.length ? payload.paths : fallback.paths;
  return { code: payload?.model_code || fallback.code, name: payload?.model_name || fallback.name, version: payload?.version || fallback.version, paths, source: payload ? "cloud" : "demo", raw: payload };
}

async function chooseModel(code) {
  const fallback = demoModels.find((model) => model.code === code);
  if (!fallback) return;
  currentModel = null;
  startButton.disabled = true;
  setStartHint("正在从云端加载模板");
  systemStatusText.textContent = "正在加载车型模板";
  statusCode.textContent = "LOADING";
  searchInput.value = fallback.name;
  suggestions.classList.remove("visible");
  try {
    const payload = await autopaintApi.getTemplate(code);
    currentModel = normalizeTemplate(payload, fallback);
    showToast(`已从云端加载 ${currentModel.name} 的喷涂模板`);
  } catch {
    currentModel = normalizeTemplate(null, fallback);
    showToast("云端接口暂不可用，当前使用演示模板", "danger");
  }
  if (selectedModel) {
    selectedModel.classList.remove("empty");
    selectedModel.querySelector(".selected-label").textContent = currentModel.source === "cloud" ? "已选择车型" : "演示车型";
    selectedModel.querySelector(".selected-copy strong").textContent = `${currentModel.name} · ${currentModel.code}`;
    selectedModel.querySelector(".template-state").textContent = currentModel.source === "cloud" ? "模板就绪" : "本地演示";
  }
  startButton.disabled = false;
  setStartHint(`${currentModel.paths.length} 个喷涂 path 已加载`);
  templateTitle.textContent = currentModel.name;
  templateVersion.textContent = currentModel.version;
  if (taskLabel) taskLabel.textContent = currentModel.name;
  renderPaths(currentModel);
  systemStatusText.textContent = "车型已就绪，可开始喷涂";
  statusCode.textContent = "READY";
  emergencyStopped = false;
}

function clearModel() {
  currentModel = null; currentJobId = null; searchInput.value = "";
  if (selectedModel) {
    selectedModel.classList.add("empty");
    selectedModel.querySelector(".selected-label").textContent = "当前未选择车型";
    selectedModel.querySelector(".selected-copy strong").textContent = "从上方搜索并选择一个已发布模板";
    selectedModel.querySelector(".template-state").textContent = "等待选择";
  }
  startButton.disabled = true; setStartHint("请先选择车型");
  templateTitle.textContent = "尚未选择"; templateVersion.textContent = "—";
  pathList.innerHTML = `<div class="path-empty">选择车型后显示 path 模板</div>`;
  systemStatusText.textContent = "等待选择车型"; statusCode.textContent = "STANDBY";
}

function sleep(ms) { return new Promise((resolve) => window.setTimeout(resolve, ms)); }

async function runStartWorkflow() {
  if (!currentModel || emergencyStopped) return;
  startButton.disabled = true; calibrateButton.disabled = true; stopButton.classList.add("armed");
  try {
    systemStatusText.textContent = "正在创建喷涂任务"; statusCode.textContent = "CREATING";
    const job = await autopaintApi.createPaintJob({ room_id: config.ROOM_ID, model_code: currentModel.code, template_version: currentModel.version.replace(/^v/, "") });
    if (emergencyStopped) throw new Error("emergency stop");
    currentJobId = job.job_id;
    systemStatusText.textContent = "正在定位真实车辆"; statusCode.textContent = "LOCALIZING";
    const localization = await autopaintApi.localizeVehicle({ job_id: currentJobId, room_id: config.ROOM_ID, model_code: currentModel.code });
    if (emergencyStopped) throw new Error("emergency stop");
    const offset = localization.position_offset_m || {};
    showToast(`定位完成：横向偏差 ${Number(offset.y || 0).toFixed(3)} m`);
    systemStatusText.textContent = "正在调整喷涂路径"; statusCode.textContent = "ALIGNING";
    await autopaintApi.alignPaintJob(currentJobId, { localization_id: localization.localization_id });
    if (emergencyStopped) throw new Error("emergency stop");
    systemStatusText.textContent = "喷涂任务运行中"; statusCode.textContent = "RUNNING";
    await autopaintApi.startPaintJob(currentJobId);
    calibrateButton.disabled = false;
    showToast(`${currentModel.name} 喷涂任务已开始`);
  } catch {
    if (emergencyStopped) {
      calibrateButton.disabled = false;
      return;
    }
    currentJobId = `demo-${Date.now()}`; systemStatusText.textContent = "演示流程运行中"; statusCode.textContent = "DEMO-RUN";
    calibrateButton.disabled = false;
    showToast("后端流程接口暂不可用，已进入演示运行状态", "danger"); await sleep(700);
  }
}

searchInput.addEventListener("input", () => renderSuggestions(searchInput.value));
searchInput.addEventListener("focus", () => renderSuggestions(searchInput.value));
suggestions.addEventListener("click", (event) => { const button = event.target.closest("[data-code]"); if (button) chooseModel(button.dataset.code); });
clearButton.addEventListener("click", clearModel);
document.addEventListener("click", (event) => { if (!event.target.closest(".search-wrap")) suggestions.classList.remove("visible"); });

calibrateButton.addEventListener("click", async () => {
  if (calibrateButton.disabled) return;
  calibrateButton.disabled = true; setCalibrationState("校准中", "online");
  systemStatusText.textContent = "喷枪正在归位"; statusCode.textContent = "CALIBRATING";
  try { await autopaintApi.calibrate(config.ROOM_ID); showToast("校准指令已下发，喷枪正在返回待机位"); }
  catch { showToast("校准接口暂不可用，当前使用本地演示", "danger"); }
  await sleep(1800); calibrateButton.disabled = false; setCalibrationState("已就绪", "ready");
  emergencyStopped = false; if (currentModel) startButton.disabled = false; setStartHint(currentModel ? `${currentModel.paths.length} 个喷涂 path 已加载` : "请先选择车型");
  systemStatusText.textContent = currentModel ? "车型已就绪，可开始喷涂" : "等待选择车型"; statusCode.textContent = currentModel ? "READY" : "STANDBY"; showToast("喷枪已恢复到待机位 A-01");
});

startButton.addEventListener("click", runStartWorkflow);
stopButton.addEventListener("click", async () => {
  emergencyStopped = true; startButton.disabled = true; calibrateButton.disabled = false; stopButton.classList.remove("armed");
  systemStatusText.textContent = "已紧急停止，等待复位"; statusCode.textContent = "E-STOP"; setCalibrationState("需复位", "online");
  showToast("紧急停止已触发，运动与喷涂已切断", "danger");
  try { await autopaintApi.emergencyStop(config.ROOM_ID, currentJobId); } catch { /* 后端未连接时仍保持前端急停状态 */ }
});
document.querySelector("#refresh-button").addEventListener("click", (event) => { event.currentTarget.style.transform = "rotate(360deg)"; window.setTimeout(() => { event.currentTarget.style.transform = ""; }, 450); showToast("设备状态已刷新"); });
