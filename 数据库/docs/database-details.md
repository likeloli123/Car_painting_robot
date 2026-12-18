# 汽车喷漆车模与 Path 组合数据库

## 1. 这套数据库解决什么问题

本系统保存一套固定的“车模 + path 模板”。当前业务约束是：一个车型只有一套固定模板，一套模板大约包含 3 个 path。数据库中用一行记录表示一个版本的完整模板。

示例：

```text
问界1 v1.0
├── 车模文件 vehicle.fbx
├── 左前门 program.json
├── 右前门 program.json
└── 机盖 program.json
```

数据库不保存几 MB 的模型文件和逐 tick 的 `samples[]` 原文。数据库只保存文件引用、哈希、版本、发布状态和 path 摘要；实际文件保存在 MinIO、云 OSS 或 Amazon S3 兼容对象存储中。

## 2. 组件结构

```text
PostgreSQL
  └── vehicle_spray_templates
      └── 一行 = 一个版本的车模 + 固定 path 模板

MinIO / OSS / S3
  ├── vehicle.fbx / vehicle.glb
  ├── program.json
  ├── door_samples.json
  └── planning_summary.json

只读 API
  └── 工控软件和管理平台调用，返回模板信息和临时下载地址

管理员脚本
  └── 开发人员和管理员使用，上传文件、登记模板、发布模板
```

## 3. 数据库表

数据库表名为 `vehicle_spray_templates`。

| 字段 | 类型 | 说明 |
|---|---|---|
| `id` | UUID | 主键 |
| `model_code` | VARCHAR | 稳定车型编码，例如 `WJ_1` |
| `model_name` | VARCHAR | 车型名称，例如“问界1” |
| `model_storage_key` | TEXT | 模型在对象存储中的 key |
| `model_file_name` | VARCHAR | 模型原始文件名 |
| `model_file_format` | VARCHAR | `fbx`、`glb` 等 |
| `model_file_size_bytes` | BIGINT | 模型文件大小 |
| `model_sha256` | CHAR(64) | 模型 SHA-256 |
| `path_template` | JSONB | 固定 path 模板数组，通常包含 3 个元素 |
| `metadata` | JSONB | 未来扩展字段 |
| `status` | ENUM | `DRAFT`、`VALIDATING`、`PUBLISHED`、`DEPRECATED`、`ARCHIVED` |
| `version` | VARCHAR | 整套车模和 path 的版本 |
| `created_at` | TIMESTAMPTZ | 创建时间 |
| `updated_at` | TIMESTAMPTZ | 更新时间 |

表结构文件位于 `db/schema.sql`。

## 4. `path_template` 格式

`path_template` 是 JSONB 数组，每个元素代表一个喷涂 path：

```json
[
  {
    "path_code": "left_front_door",
    "name": "左前门",
    "program_object_key": "vehicle-templates/WJ_1/1.0/left-front-door/program.json",
    "door_samples_object_key": "vehicle-templates/WJ_1/1.0/left-front-door/door_samples.json",
    "planning_summary_object_key": "vehicle-templates/WJ_1/1.0/left-front-door/planning_summary.json",
    "schema_version": "1.0",
    "mode": "robot_fk_replay",
    "frame": "model_y",
    "sample_rate_hz": 72,
    "total_samples": 3928,
    "duration_seconds": 54.56,
    "mesh_hash": "...",
    "robot_hash": "...",
    "program_sha256": "..."
  }
]
```

完整的 `program.json` 仍在对象存储中，数据库里的 JSONB 只保存 key 和可检索摘要。

## 5. 对象存储目录

推荐使用以下 key 规则：

```text
vehicle-templates/{model_code}/{version}/vehicle.fbx
vehicle-templates/{model_code}/{version}/{path_code}/program.json
vehicle-templates/{model_code}/{version}/{path_code}/door_samples.json
vehicle-templates/{model_code}/{version}/{path_code}/planning_summary.json
```

不要保存 `C:\\HandLeVR\\...` 这类机器本地绝对路径。数据库只保存跨机器有效的对象存储 key。

## 6. 数据写入方式

业务 API 不提供写入入口。数据由开发人员或管理员通过内部脚本写入。

### 6.1 准备 manifest

参考 `examples/WJ_1.json`：

```json
{
  "model_code": "WJ_1",
  "model_name": "问界1",
  "version": "1.0",
  "model_file": "vehicle.fbx",
  "paths": [
    {
      "path_code": "left_front_door",
      "name": "左前门",
      "program_file": "left-front-door/program.json",
      "door_samples_file": "left-front-door/door_samples.json",
      "planning_summary_file": "left-front-door/planning_summary.json"
    }
  ]
}
```

manifest 中的文件路径相对于 manifest 文件所在目录。

### 6.2 登记模板

```powershell
python scripts/register_template.py --manifest examples/WJ_1.json
```

脚本会计算 SHA-256、上传对象存储，并在 PostgreSQL 中创建 `DRAFT` 记录。

### 6.3 审核并发布

```powershell
python scripts/publish_template.py --model-code WJ_1 --version 1.0
```

只有 `PUBLISHED` 数据能被业务出口查询。发布后不允许覆盖原文件；修改应创建新的整套版本，例如 `1.1`。

## 7. 数据出口

工控软件和管理平台调用只读 API：

```http
GET /api/v1/templates/WJ_1
GET /api/v1/templates/WJ_1?version=1.0
```

接口只查 `PUBLISHED` 状态，并返回：

- 车型编码和名称
- 模型文件信息、SHA-256 和临时下载 URL
- 每个 path 的摘要
- `program.json` 的临时下载 URL
- 可选的 `door_samples.json` 和 `planning_summary.json` 下载 URL

临时 URL 默认有效 15 分钟。工控软件下载后应校验 SHA-256，再将 path 交给边缘执行系统。

## 8. 启动开发环境

### 8.1 配置环境变量

```powershell
Copy-Item .env.example .env
```

然后修改 `.env` 中的数据库和 MinIO 密码。

### 8.2 启动 PostgreSQL 和 MinIO

```powershell
docker compose up -d postgres minio minio-init
```

PostgreSQL 初始化时自动执行 `db/schema.sql`。MinIO 初始化服务会创建配置的 bucket。

### 8.3 启动只读 API

```powershell
pip install -r services/api/requirements.txt
uvicorn services.api.main:app --host 127.0.0.1 --port 8080
```

查询示例：

```powershell
Invoke-RestMethod http://127.0.0.1:8080/api/v1/templates/WJ_1
```

## 9. 生产部署边界

- PostgreSQL 不对公网开放。
- MinIO/OSS 不把永久访问密钥交给工控软件。
- 业务侧只获得模板查询权限和短期下载地址。
- 管理员写入脚本只在内网、VPN 或跳板机运行。
- 已发布版本不可原地修改。
- 数据库和对象存储需要分别备份。
- API 当前是只读骨架，生产环境应放在内部网络或已有鉴权网关之后。

## 10. 当前目录文件说明

| 文件 | 作用 |
|---|---|
| `db/schema.sql` | PostgreSQL 表结构 |
| `docker-compose.yml` | 启动 PostgreSQL、MinIO 和 bucket 初始化服务 |
| `.env.example` | 环境变量模板 |
| `services/api/main.py` | 只读查询 API |
| `services/api/requirements.txt` | API Python 依赖 |
| `scripts/register_template.py` | 管理员导入模板 |
| `scripts/publish_template.py` | 管理员发布模板 |
| `examples/WJ_1.json` | manifest 示例 |
| `docs/data-storage-design.md` | 数据存储设计 |
| `docs/operations.md` | 快速操作说明 |
