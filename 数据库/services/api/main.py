"""AutoPaint 云端/边缘流程 API。

数据库和设备算法的适配集中在本文件的 service 函数中，前端只依赖 HTTP 接口。
定位与路径调整算法尚未接入时，接口返回可追踪的占位结果，方便先完成联调。
"""

from __future__ import annotations

import json
import os
import uuid
from datetime import datetime, timezone
from typing import Any

import boto3
import psycopg
from fastapi import FastAPI, HTTPException, Query
from fastapi.middleware.cors import CORSMiddleware
from pydantic import BaseModel, Field


# ============================================================================
# 固定喷枪校准位置：算法/设备坐标确定后，只需要修改这里。
# 单位：米；姿态四元数顺序：[qx, qy, qz, qw]；frame 为喷漆房世界坐标系。
# ============================================================================
CALIBRATION_POSE = {
    "frame": "paint_room_world",
    "position_m": {"x": 0.0, "y": 0.0, "z": 2.0},
    "orientation_quaternion": [0.0, 0.0, 0.0, 1.0],
    "name": "A-01",
}


app = FastAPI(title="AutoPaint Control API", version="0.2.0")
app.add_middleware(
    CORSMiddleware,
    allow_origins=[item.strip() for item in os.getenv("API_CORS_ORIGINS", "http://127.0.0.1:4173,http://localhost:4173").split(",") if item.strip()],
    allow_methods=["GET", "POST"],
    allow_headers=["Content-Type", "Authorization"],
)
JOBS: dict[str, dict[str, Any]] = {}
ROOM_STATES: dict[str, dict[str, Any]] = {}


class PaintJobCreate(BaseModel):
    room_id: str = Field(min_length=1)
    model_code: str = Field(min_length=1)
    template_version: str | None = None


class LocalizationRequest(BaseModel):
    job_id: str = Field(min_length=1)
    room_id: str = Field(min_length=1)
    model_code: str = Field(min_length=1)


class AlignmentRequest(BaseModel):
    localization_id: str = Field(min_length=1)


class EmergencyStopRequest(BaseModel):
    job_id: str | None = None


def _env(name: str, default: str | None = None) -> str:
    value = os.getenv(name, default)
    if not value:
        raise RuntimeError(f"missing environment variable: {name}")
    return value


def _s3_client():
    return boto3.client(
        "s3",
        endpoint_url=_env("S3_ENDPOINT_URL", "http://127.0.0.1:9000"),
        aws_access_key_id=_env("S3_ACCESS_KEY_ID"),
        aws_secret_access_key=_env("S3_SECRET_ACCESS_KEY"),
        region_name=os.getenv("S3_REGION", "us-east-1"),
    )


def _signed_url(client, key: str | None) -> str | None:
    if not key:
        return None
    return client.generate_presigned_url(
        "get_object",
        Params={"Bucket": _env("MINIO_BUCKET", "autopaint-assets"), "Key": key},
        ExpiresIn=900,
    )


def _query_templates(query: str, limit: int) -> list[dict[str, Any]]:
    sql = """
        SELECT model_code, model_name, version,
               jsonb_array_length(path_template) AS paths_count
        FROM vehicle_spray_templates
        WHERE status = 'PUBLISHED'
          AND (%s = '' OR model_name ILIKE %s OR model_code ILIKE %s)
        ORDER BY model_name, version DESC
        LIMIT %s
    """
    with psycopg.connect(_env("DATABASE_DSN")) as conn:
        rows = conn.execute(sql, (query, f"%{query}%", f"%{query}%", limit)).fetchall()
    return [
        {"model_code": row[0], "model_name": row[1], "version": row[2], "paths_count": row[3]}
        for row in rows
    ]


def _fetch_template(model_code: str, version: str | None) -> dict[str, Any] | None:
    sql = """
        SELECT model_code, model_name, version, model_storage_key,
               model_file_name, model_file_format, model_file_size_bytes,
               model_sha256, path_template, metadata, status,
               created_at, updated_at
        FROM vehicle_spray_templates
        WHERE model_code = %s AND status = 'PUBLISHED'
    """
    params: list[Any] = [model_code]
    if version:
        sql += " AND version = %s"
        params.append(version)
    sql += " ORDER BY created_at DESC LIMIT 1"
    with psycopg.connect(_env("DATABASE_DSN")) as conn:
        with conn.cursor() as cursor:
            cursor.execute(sql, params)
            row = cursor.fetchone()
            columns = [item.name for item in cursor.description]
    return None if row is None else dict(zip(columns, row))


def _public_manifest(record: dict[str, Any]) -> dict[str, Any]:
    s3 = _s3_client()
    paths = record["path_template"]
    if isinstance(paths, str):
        paths = json.loads(paths)
    public_paths = []
    for path in paths:
        item = dict(path)
        item["program_url"] = _signed_url(s3, path.get("program_object_key"))
        item["door_samples_url"] = _signed_url(s3, path.get("door_samples_object_key"))
        item["planning_summary_url"] = _signed_url(s3, path.get("planning_summary_object_key"))
        item.pop("program_object_key", None)
        item.pop("door_samples_object_key", None)
        item.pop("planning_summary_object_key", None)
        public_paths.append(item)
    return {
        "model_code": record["model_code"],
        "model_name": record["model_name"],
        "version": record["version"],
        "model": {
            "file_name": record["model_file_name"],
            "format": record["model_file_format"],
            "size_bytes": record["model_file_size_bytes"],
            "sha256": record["model_sha256"],
            "url": _signed_url(s3, record["model_storage_key"]),
        },
        "paths": public_paths,
        "metadata": record["metadata"] or {},
    }


# 下面三个函数是算法适配边界。接入真实 SDK/算法时替换函数体，保持返回结构不变。
def localize_vehicle_placeholder(request: LocalizationRequest) -> dict[str, Any]:
    return {
        "localization_id": f"loc-{uuid.uuid4().hex[:12]}",
        "job_id": request.job_id,
        "status": "PLACEHOLDER",
        "confidence": 0.0,
        "position_offset_m": {"x": 0.0, "y": 0.0, "z": 0.0},
        "rotation_offset_rad": {"roll": 0.0, "pitch": 0.0, "yaw": 0.0},
        "message": "车辆定位算法尚未接入，这是流程占位结果",
    }


def align_paths_placeholder(job: dict[str, Any], localization: dict[str, Any]) -> dict[str, Any]:
    return {
        "alignment_id": f"align-{uuid.uuid4().hex[:12]}",
        "job_id": job["job_id"],
        "status": "PLACEHOLDER",
        "transform": {"frame": "paint_room_world", "matrix_4x4": [[1, 0, 0, 0], [0, 1, 0, 0], [0, 0, 1, 0], [0, 0, 0, 1]]},
        "message": "path 调整算法尚未接入，这是流程占位结果",
    }


def robot_start_placeholder(job: dict[str, Any]) -> dict[str, Any]:
    return {"job_id": job["job_id"], "status": "RUNNING", "message": "机械臂控制接口尚未接入"}


@app.get("/healthz")
def healthz() -> dict[str, str]:
    return {"status": "ok"}


@app.get("/api/v1/templates")
def search_templates(query: str = Query(default=""), limit: int = Query(default=8, ge=1, le=50)) -> dict[str, Any]:
    try:
        return {"items": _query_templates(query.strip(), limit)}
    except Exception:
        # 数据库不可用时，让前端可以明确识别为服务不可用并使用演示数据。
        raise HTTPException(status_code=503, detail="template database unavailable")


@app.get("/api/v1/templates/{model_code}")
def get_template(model_code: str, version: str | None = Query(default=None)) -> dict[str, Any]:
    try:
        record = _fetch_template(model_code, version)
    except Exception:
        raise HTTPException(status_code=503, detail="template database unavailable")
    if record is None:
        raise HTTPException(status_code=404, detail="published template not found")
    return _public_manifest(record)


@app.post("/api/v1/rooms/{room_id}/calibration")
def calibrate_room(room_id: str) -> dict[str, Any]:
    ROOM_STATES[room_id] = {"status": "CALIBRATING", "calibration_pose": CALIBRATION_POSE, "updated_at": datetime.now(timezone.utc).isoformat()}
    # TODO: 在这里调用边缘机械臂的回零/待机位接口。
    ROOM_STATES[room_id]["status"] = "READY"
    return {"room_id": room_id, "status": "READY", "calibration_pose": CALIBRATION_POSE, "message": "校准接口占位成功"}


@app.post("/api/v1/paint-jobs")
def create_paint_job(request: PaintJobCreate) -> dict[str, Any]:
    record = _fetch_template(request.model_code, request.template_version)
    if record is None:
        raise HTTPException(status_code=404, detail="published template not found")
    job_id = f"job-{uuid.uuid4().hex[:12]}"
    job = {"job_id": job_id, "room_id": request.room_id, "model_code": request.model_code, "template_version": record["version"], "status": "CREATED", "created_at": datetime.now(timezone.utc).isoformat()}
    JOBS[job_id] = job
    return job


@app.post("/api/v1/vehicle-localization")
def localize_vehicle(request: LocalizationRequest) -> dict[str, Any]:
    job = JOBS.get(request.job_id)
    if job is None:
        raise HTTPException(status_code=404, detail="paint job not found")
    result = localize_vehicle_placeholder(request)
    job["status"] = "LOCALIZED"
    job["localization"] = result
    return result


@app.post("/api/v1/paint-jobs/{job_id}/align")
def align_paint_job(job_id: str, request: AlignmentRequest) -> dict[str, Any]:
    job = JOBS.get(job_id)
    if job is None:
        raise HTTPException(status_code=404, detail="paint job not found")
    localization = job.get("localization")
    if localization is None or localization["localization_id"] != request.localization_id:
        raise HTTPException(status_code=400, detail="localization result is required")
    result = align_paths_placeholder(job, localization)
    job["status"] = "ALIGNED"
    job["alignment"] = result
    return result


@app.post("/api/v1/paint-jobs/{job_id}/start")
def start_paint_job(job_id: str) -> dict[str, Any]:
    job = JOBS.get(job_id)
    if job is None:
        raise HTTPException(status_code=404, detail="paint job not found")
    if job.get("status") == "EMERGENCY_STOP":
        raise HTTPException(status_code=409, detail="paint job is emergency-stopped and must be reset")
    if job.get("status") != "ALIGNED":
        raise HTTPException(status_code=409, detail="paint job must be aligned before start")
    result = robot_start_placeholder(job)
    job["status"] = "RUNNING"
    return result


@app.get("/api/v1/paint-jobs/{job_id}")
def get_paint_job(job_id: str) -> dict[str, Any]:
    job = JOBS.get(job_id)
    if job is None:
        raise HTTPException(status_code=404, detail="paint job not found")
    return job


@app.post("/api/v1/rooms/{room_id}/emergency-stop")
def emergency_stop(room_id: str, request: EmergencyStopRequest) -> dict[str, Any]:
    ROOM_STATES[room_id] = {"status": "EMERGENCY_STOP", "updated_at": datetime.now(timezone.utc).isoformat()}
    if request.job_id and request.job_id in JOBS:
        JOBS[request.job_id]["status"] = "EMERGENCY_STOP"
    # TODO: 在这里调用边缘安全控制器的急停接口；该接口必须独立于普通喷涂流程。
    return {"room_id": room_id, "job_id": request.job_id, "status": "EMERGENCY_STOP", "message": "急停接口占位成功"}
