-- PostgreSQL 16+
-- 一行代表一套固定的“车模 + path 模板”。
-- 大型模型和 program.json 仍放对象存储，数据库保存引用和摘要。

CREATE EXTENSION IF NOT EXISTS pgcrypto;

CREATE TYPE vehicle_template_status AS ENUM (
    'DRAFT',
    'VALIDATING',
    'PUBLISHED',
    'DEPRECATED',
    'ARCHIVED'
);

CREATE TABLE vehicle_spray_templates (
    id                    UUID PRIMARY KEY DEFAULT gen_random_uuid(),
    model_code            VARCHAR(128) NOT NULL,
    model_name            VARCHAR(255) NOT NULL,
    model_storage_key     TEXT NOT NULL,
    model_file_name       VARCHAR(255),
    model_file_format     VARCHAR(32),
    model_file_size_bytes BIGINT CHECK (
        model_file_size_bytes IS NULL OR model_file_size_bytes >= 0
    ),
    model_sha256          CHAR(64),

    -- 固定的一套 path 模板，通常包含约 3 个 path。
    -- 每个元素建议包含：path_code、name、program_object_key、
    -- door_samples_object_key、sha256、frame、mode、sample_rate_hz、summary。
    path_template         JSONB NOT NULL DEFAULT '[]'::jsonb,

    metadata              JSONB NOT NULL DEFAULT '{}'::jsonb,
    status                vehicle_template_status NOT NULL DEFAULT 'DRAFT',
    version               VARCHAR(64) NOT NULL DEFAULT '1.0',
    created_at            TIMESTAMPTZ NOT NULL DEFAULT now(),
    updated_at            TIMESTAMPTZ NOT NULL DEFAULT now(),

    CHECK (jsonb_typeof(path_template) = 'array'),
    CHECK (jsonb_array_length(path_template) >= 1),
    UNIQUE (model_code, version),
    UNIQUE (model_name, version)
);

CREATE INDEX idx_vehicle_spray_templates_status
    ON vehicle_spray_templates(status);

CREATE INDEX idx_vehicle_spray_templates_model_code
    ON vehicle_spray_templates(model_code);

CREATE INDEX idx_vehicle_spray_templates_path_template
    ON vehicle_spray_templates USING GIN(path_template);
