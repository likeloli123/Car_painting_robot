# 喷涂后端流程框架

## 文件组成

- `api/main.py`：FastAPI 流程接口和占位算法适配边界
- `api/requirements.txt`：Python 依赖
- `docs/api-flow.md`：接口字段和调用顺序

## 启动

在仓库的 `框架` 目录中运行以下命令。数据库连接和对象存储环境变量见 [数据库说明](../../数据库/docs/operations.md) 与 [配置示例](../../数据库/.env.example)。本地运行 API 时请在当前终端导出这些环境变量。

```powershell
pip install -r api/requirements.txt
```

启动 API：

```powershell
python -m uvicorn api.main:app --host 127.0.0.1 --port 8080
```

## 固定校准位姿

在 `main.py` 顶部的 `CALIBRATION_POSE` 中修改：

```python
CALIBRATION_POSE = {
    "frame": "paint_room_world",
    "position_m": {"x": 0.0, "y": 0.0, "z": 2.0},
    "orientation_quaternion": [0.0, 0.0, 0.0, 1.0],
    "name": "A-01",
}
```

## 已预留的算法边界

- `localize_vehicle_placeholder`：接入真实车辆定位算法
- `align_paths_placeholder`：根据定位结果变换车模和 path
- `robot_start_placeholder`：接入机械臂和喷枪控制器

替换这些函数的内部实现即可，前端接口保持不变。

## 接口流程

```text
GET  /api/v1/templates?query=长
GET  /api/v1/templates/{model_code}
POST /api/v1/rooms/{room_id}/calibration
POST /api/v1/paint-jobs
POST /api/v1/vehicle-localization
POST /api/v1/paint-jobs/{job_id}/align
POST /api/v1/paint-jobs/{job_id}/start
GET  /api/v1/paint-jobs/{job_id}
POST /api/v1/rooms/{room_id}/emergency-stop
```

当前任务状态保存在进程内存中，仅用于流程联调。接入正式环境时应换成数据库或任务服务，并将急停连接到独立的边缘安全控制器。
