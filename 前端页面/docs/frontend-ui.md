# 喷漆控制台前端页面

## 文件组成

- `index.html`：控制台页面结构
- `styles.css`：页面样式和响应式布局
- `app.js`：车型选择、校准、开始喷涂、急停等交互
- `api.js`：统一后端接口客户端，页面组件不直接拼接 API 地址
- `config.js`：前端运行配置，部署时修改 API 地址和喷漆房编号

## 启动

在该目录上级运行静态服务器：

```powershell
python -m http.server 4173 -d 前端页面
```

浏览器访问：

```text
http://127.0.0.1:4173/
```

## 配置后端地址

修改 `config.js`：

```javascript
window.AUTOPAINT_CONFIG = Object.freeze({
  API_BASE_URL: "http://127.0.0.1:8080",
  ROOM_ID: "AP-ROOM-01",
  REQUEST_TIMEOUT_MS: 8000,
});
```

## 当前行为

- 车型搜索优先调用后端 `/api/v1/templates?query=...`
- 后端不可用时显示本地演示车型，方便先看页面流程
- 选择车型后请求 `/api/v1/templates/{model_code}` 获取车模和 path 模板
- 开始按钮触发创建任务、车辆定位、路径调整和启动喷涂流程
- 紧急停止调用 `/api/v1/rooms/{room_id}/emergency-stop`
- 校准调用 `/api/v1/rooms/{room_id}/calibration`
