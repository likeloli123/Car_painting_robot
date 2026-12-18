"""开发/管理员后门：上传并登记一整套车模 + path 模板。

用法：
    python scripts/register_template.py --manifest examples/WJ_1.json

该脚本不提供给业务前端。建议只在开发机、内网或 VPN 环境运行。
"""

from __future__ import annotations

import argparse
import hashlib
import json
import mimetypes
import os
from pathlib import Path
from typing import Any

import boto3
import psycopg


def env(name: str, default: str | None = None) -> str:
    value = os.getenv(name, default)
    if not value:
        raise RuntimeError(f"missing environment variable: {name}")
    return value


def file_info(path: Path) -> tuple[str, int]:
    digest = hashlib.sha256()
    size = 0
    with path.open("rb") as stream:
        while chunk := stream.read(1024 * 1024):
            digest.update(chunk)
            size += len(chunk)
    return digest.hexdigest(), size


def upload(s3, bucket: str, local: Path, key: str) -> tuple[str, int]:
    sha256, size = file_info(local)
    content_type = mimetypes.guess_type(local.name)[0] or "application/octet-stream"
    s3.upload_file(
        str(local),
        bucket,
        key,
        ExtraArgs={"ContentType": content_type, "Metadata": {"sha256": sha256}},
    )
    return sha256, size


def main() -> None:
    parser = argparse.ArgumentParser()
    parser.add_argument("--manifest", required=True, type=Path)
    args = parser.parse_args()
    manifest: dict[str, Any] = json.loads(args.manifest.read_text(encoding="utf-8"))

    model_code = manifest["model_code"]
    version = str(manifest.get("version", "1.0"))
    root = args.manifest.parent
    bucket = env("MINIO_BUCKET", "autopaint-assets")
    s3 = boto3.client(
        "s3",
        endpoint_url=env("S3_ENDPOINT_URL", "http://127.0.0.1:9000"),
        aws_access_key_id=env("S3_ACCESS_KEY_ID"),
        aws_secret_access_key=env("S3_SECRET_ACCESS_KEY"),
        region_name=os.getenv("S3_REGION", "us-east-1"),
    )

    model_file = root / manifest["model_file"]
    model_key = f"vehicle-templates/{model_code}/{version}/{model_file.name}"
    model_sha, model_size = upload(s3, bucket, model_file, model_key)

    paths = []
    for path in manifest["paths"]:
        path_code = path["path_code"]
        path_root = f"vehicle-templates/{model_code}/{version}/{path_code}"
        program = root / path["program_file"]
        program_key = f"{path_root}/program.json"
        program_sha, program_size = upload(s3, bucket, program, program_key)
        item: dict[str, Any] = {
            "path_code": path_code,
            "name": path.get("name", path_code),
            "program_object_key": program_key,
            "program_sha256": program_sha,
            "program_size_bytes": program_size,
        }
        for manifest_key, object_suffix in (
            ("door_samples_file", "door_samples.json"),
            ("planning_summary_file", "planning_summary.json"),
        ):
            if path.get(manifest_key):
                local = root / path[manifest_key]
                key = f"{path_root}/{object_suffix}"
                sha, size = upload(s3, bucket, local, key)
                item[f"{manifest_key.removesuffix('_file')}_object_key"] = key
                item[f"{manifest_key.removesuffix('_file')}_sha256"] = sha
                item[f"{manifest_key.removesuffix('_file')}_size_bytes"] = size
        item.update(path.get("summary", {}))
        paths.append(item)

    with psycopg.connect(env("DATABASE_DSN")) as conn:
        conn.execute(
            """
            INSERT INTO vehicle_spray_templates
              (model_code, model_name, model_storage_key, model_file_name,
               model_file_format, model_file_size_bytes, model_sha256,
               path_template, metadata, status, version)
            VALUES (%s, %s, %s, %s, %s, %s, %s, %s::jsonb, %s::jsonb, 'DRAFT', %s)
            """,
            (
                model_code,
                manifest["model_name"],
                model_key,
                model_file.name,
                model_file.suffix.removeprefix("."),
                model_size,
                model_sha,
                json.dumps(paths, ensure_ascii=False),
                json.dumps(manifest.get("metadata", {}), ensure_ascii=False),
                version,
            ),
        )
        conn.commit()
    print(f"registered DRAFT template: {model_code} v{version}")
    print("下一步：管理员审核后将 status 改为 PUBLISHED，业务出口才会返回它。")


if __name__ == "__main__":
    main()
