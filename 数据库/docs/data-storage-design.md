# 模型与 Path 数据存储设计

## 结论

按照目前已经确认的业务约束，采用一张业务表：

```text
vehicle_spray_templates
    = 车模信息 + 模型文件引用 + 固定的一套 path 模板
```

一行代表一套可使用的“车模 + path 模板”。一个车型通常有约 3 个固定 path，例如左前门、右前门、机盖等。后续如果增加 path，只是该行 `path_template` 数组增加元素，不需要改变表结构。

数据库仍建议使用 PostgreSQL；模型文件和 path 文件仍放 MinIO/OSS/S3 对象存储。这里的“一张表”指业务元数据整合为一张表，不代表把几 MB 的模型和 `program.json` 原文塞进数据库。

## 推荐字段

| 字段 | 含义 |
|---|---|
| `model_code` | 稳定的车型编码，例如 `WJ_1` |
| `model_name` | 车型名称，例如“问界1” |
| `model_storage_key` | 对象存储中的模型文件 key |
| `model_file_*` | 文件名、格式、大小和 SHA-256 |
| `path_template` | 固定 path 模板数组，通常 3 个元素 |
| `metadata` | 为后续字段预留的 JSONB 扩展属性 |
| `status` | 草稿、校验中、已发布、废弃、归档 |
| `version` | 车模和整套 path 的版本 |

## `path_template` 示例

`path_template` 保存 path 的业务名称、文件引用和必要摘要，不保存完整的逐 tick `samples`：

```json
[
  {
    "path_code": "left_front_door",
    "name": "左前门",
    "program_object_key": "vehicle-templates/WJ_1/v1/left-front-door/program.json",
    "door_samples_object_key": "vehicle-templates/WJ_1/v1/left-front-door/door_samples.json",
    "planning_summary_object_key": "vehicle-templates/WJ_1/v1/left-front-door/planning_summary.json",
    "schema_version": "1.0",
    "mode": "robot_fk_replay",
    "frame": "model_y",
    "sample_rate_hz": 72,
    "total_samples": 3928,
    "duration_seconds": 54.56,
    "mesh_hash": "...",
    "robot_hash": "...",
    "program_sha256": "..."
  },
  {
    "path_code": "right_front_door",
    "name": "右前门",
    "program_object_key": "vehicle-templates/WJ_1/v1/right-front-door/program.json"
  },
  {
    "path_code": "hood",
    "name": "机盖",
    "program_object_key": "vehicle-templates/WJ_1/v1/hood/program.json"
  }
]
```

这样既符合“一个车模只有一套 path 模板”，又保留了文件版本、哈希、坐标系和后续扩展能力。

## 存储边界

### PostgreSQL

保存车型名称、模型对象存储 key、path 模板数组、文件哈希、版本、发布状态和可检索摘要。

### 对象存储

保存实际文件：

```text
vehicle-templates/{model_code}/{version}/vehicle.fbx
vehicle-templates/{model_code}/{version}/{path_code}/program.json
vehicle-templates/{model_code}/{version}/{path_code}/door_samples.json
vehicle-templates/{model_code}/{version}/{path_code}/planning_summary.json
```

不建议把 `C:\\HandLeVR\\...` 这样的本地绝对路径写入数据库，应保存跨机器有效的对象存储 key。

## 为什么仍然使用数据库 + JSON 文件

- JSON 适合保存和传输 `program.json`、`door_samples.json`。
- PostgreSQL 负责检索、版本、发布、权限和并发修改。
- 对象存储适合保存 FBX/GLB 和几 MB 的 path 文件。
- `metadata` 和 `path_template` 使用 JSONB，未来增加字段时不需要频繁改表。

因此第一版不需要两个数据库，也不需要模型表和 path 表。推荐结构就是：

```text
一张 PostgreSQL 业务表
+ 一个对象存储桶
+ JSON/FBX/GLB 文件
```

## 版本规则

- 模型或 path 有任何修改，创建新的整套模板版本。
- 不允许覆盖已发布版本中的文件。
- 只有 `PUBLISHED` 状态的行可以被喷涂任务引用。
- 发布前校验模型 SHA-256 与每个 path 的 `mesh_hash` 是否一致。
- 边缘设备下载时校验文件 SHA-256。
