# 前端与后端流程接口

前端通过 `frontend/api.js` 访问后端，页面组件不直接拼接 API 地址。部署时只需要修改 `frontend/config.js` 的 `API_BASE_URL`、`ROOM_ID` 和超时时间。

## 车型模板

### 搜索车型

```http
GET /api/v1/templates?query=长&limit=8
```

返回已发布模板摘要：

```json
{
  "items": [
    {
      "model_code": "GW_H6",
      "model_name": "长城汽车 哈弗H6",
      "version": "2.1",
      "paths_count": 3
    }
  ]
}
```

### 获取车模和 path

```http
GET /api/v1/templates/GW_H6
```

返回模型文件和每个 path 的临时下载 URL。前端只保存模板摘要，实际文件由边缘系统下载并校验 SHA-256。

## 喷枪校准

```http
POST /api/v1/rooms/AP-ROOM-01/calibration
```

返回固定校准位姿。当前坐标在 `services/api/main.py` 顶部的 `CALIBRATION_POSE` 中，算法和设备坐标确定后只修改该配置块。

## 喷涂任务流程

```text
POST /api/v1/paint-jobs
        ↓ 返回 job_id
POST /api/v1/vehicle-localization
        ↓ 返回 localization_id、位置偏差和角度偏差
POST /api/v1/paint-jobs/{job_id}/align
        ↓ 返回路径变换矩阵和 alignment_id
POST /api/v1/paint-jobs/{job_id}/start
        ↓ 进入 RUNNING，调用机械臂启动适配器
GET  /api/v1/paint-jobs/{job_id}
```

### 车辆定位结果

当前占位结果包含：

```json
{
  "localization_id": "loc-...",
  "confidence": 0.0,
  "position_offset_m": {"x": 0.0, "y": 0.0, "z": 0.0},
  "rotation_offset_rad": {"roll": 0.0, "pitch": 0.0, "yaw": 0.0},
  "status": "PLACEHOLDER"
}
```

后续真实算法只要保持字段语义，前端流程无需改动。

### 路径调整结果

`POST /api/v1/paint-jobs/{job_id}/align` 当前返回单位矩阵占位结果：

```json
{
  "alignment_id": "align-...",
  "status": "PLACEHOLDER",
  "transform": {
    "frame": "paint_room_world",
    "matrix_4x4": [[1,0,0,0],[0,1,0,0],[0,0,1,0],[0,0,0,1]]
  }
}
```

## 紧急停止

```http
POST /api/v1/rooms/AP-ROOM-01/emergency-stop
Content-Type: application/json

{"job_id": "job-..."}
```

急停接口必须最终连接边缘安全控制器，不能只依赖云端普通任务状态。当前服务已预留适配位置，并会把内存任务状态置为 `EMERGENCY_STOP`。
