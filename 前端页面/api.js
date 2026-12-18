// 所有后端访问集中在这里。UI 不直接拼接 URL，后端接口变动时只改本文件。
const API_CONFIG = window.AUTOPAINT_CONFIG || {};
const API_BASE_URL = (API_CONFIG.API_BASE_URL || "http://127.0.0.1:8080").replace(/\/$/, "");
const REQUEST_TIMEOUT_MS = API_CONFIG.REQUEST_TIMEOUT_MS || 8000;

async function request(path, options = {}) {
  const controller = new AbortController();
  const timer = window.setTimeout(() => controller.abort(), REQUEST_TIMEOUT_MS);
  try {
    const response = await fetch(`${API_BASE_URL}${path}`, {
      ...options,
      headers: { "Content-Type": "application/json", ...(options.headers || {}) },
      signal: controller.signal,
    });
    const payload = await response.json().catch(() => ({}));
    if (!response.ok) throw new Error(payload.detail || `接口请求失败（${response.status}）`);
    return payload;
  } finally {
    window.clearTimeout(timer);
  }
}

export const autopaintApi = {
  searchTemplates(query) {
    const params = new URLSearchParams({ query, limit: "8" });
    return request(`/api/v1/templates?${params.toString()}`);
  },
  getTemplate(modelCode, version) {
    const suffix = version ? `?version=${encodeURIComponent(version)}` : "";
    return request(`/api/v1/templates/${encodeURIComponent(modelCode)}${suffix}`);
  },
  calibrate(roomId) {
    return request(`/api/v1/rooms/${encodeURIComponent(roomId)}/calibration`, { method: "POST", body: "{}" });
  },
  createPaintJob(payload) {
    return request("/api/v1/paint-jobs", { method: "POST", body: JSON.stringify(payload) });
  },
  localizeVehicle(payload) {
    return request("/api/v1/vehicle-localization", { method: "POST", body: JSON.stringify(payload) });
  },
  alignPaintJob(jobId, payload) {
    return request(`/api/v1/paint-jobs/${encodeURIComponent(jobId)}/align`, { method: "POST", body: JSON.stringify(payload) });
  },
  startPaintJob(jobId) {
    return request(`/api/v1/paint-jobs/${encodeURIComponent(jobId)}/start`, { method: "POST", body: "{}" });
  },
  getPaintJob(jobId) {
    return request(`/api/v1/paint-jobs/${encodeURIComponent(jobId)}`);
  },
  emergencyStop(roomId, jobId) {
    return request(`/api/v1/rooms/${encodeURIComponent(roomId)}/emergency-stop`, {
      method: "POST",
      body: JSON.stringify({ job_id: jobId }),
    });
  },
};

export { API_BASE_URL };
