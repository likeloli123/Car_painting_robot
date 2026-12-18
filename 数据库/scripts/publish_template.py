"""开发/管理员后门：审核后发布一套模板，使其出现在只读业务出口。"""

import argparse
import os

import psycopg


def env(name: str) -> str:
    value = os.getenv(name)
    if not value:
        raise RuntimeError(f"missing environment variable: {name}")
    return value


parser = argparse.ArgumentParser()
parser.add_argument("--model-code", required=True)
parser.add_argument("--version", required=True)
args = parser.parse_args()

with psycopg.connect(env("DATABASE_DSN")) as conn:
    cursor = conn.execute(
        """
        UPDATE vehicle_spray_templates
        SET status = 'PUBLISHED', updated_at = now()
        WHERE model_code = %s AND version = %s AND status IN ('DRAFT', 'VALIDATING')
        RETURNING id
        """,
        (args.model_code, args.version),
    )
    if cursor.fetchone() is None:
        raise SystemExit("template not found or is not in DRAFT/VALIDATING status")
    conn.commit()
print(f"published: {args.model_code} v{args.version}")
