# 组合数据库的使用方式

## 1. 组件和数据出口

```text
开发/管理员后门
    └─ scripts/register_template.py
        ├─ MinIO/OSS：上传模型和 path 文件
        └─ PostgreSQL：写入一行 vehicle_spray_templates

工控软件/管理平台
    └─ GET /api/v1/templates/{model_code}?version=...
        └─ PostgreSQL 查已发布模板
        └─ 返回短期签名下载地址
```

业务侧不需要写数据库，也不需要拿 PostgreSQL 或 MinIO 的账号。业务侧只调用 API 的查询出口。

当前只读出口：

```http
GET /api/v1/templates/WJ_1
GET /api/v1/templates/WJ_1?version=1.0
```

返回内容包括：

- 车型编码和车型名称
- 模型格式、大小、SHA-256 和短期下载 URL
- 三个 path 的名称、摘要和 `program.json` 下载 URL
- `door_samples.json`、`planning_summary.json`（存在时）的下载 URL

签名 URL 默认 15 分钟有效。工控软件拿到清单后下载文件并校验 SHA-256。

## 2. 写入入口

写入入口不放在业务 API 中，只保留给开发人员和管理员使用的脚本：

```powershell
python scripts/register_template.py --manifest examples/WJ_1.json
```

manifest 中填写：

- `model_code`、`model_name`、`version`
- `model_file`
- `paths[]` 中每个 path 的 `path_code`、`program_file`
- 可选的 `door_samples_file`、`planning_summary_file`

脚本会：

1. 计算每个文件的 SHA-256；
2. 上传文件到对象存储；
3. 在 PostgreSQL 写入一行 `DRAFT` 模板；
4. 保存三个 path 的对象 key 和摘要。

审核确认后执行：

```powershell
python scripts/publish_template.py --model-code WJ_1 --version 1.0
```

只有 `PUBLISHED` 状态会从业务出口返回。

## 3. 启动开发环境

复制环境变量文件并修改密码：

```powershell
Copy-Item .env.example .env
```

安装并启动 PostgreSQL、MinIO：

```powershell
docker compose up -d postgres minio minio-init
```

启动只读 API：

```powershell
pip install -r services/api/requirements.txt
uvicorn services.api.main:app --host 127.0.0.1 --port 8080
```

查询：

```powershell
Invoke-RestMethod http://127.0.0.1:8080/api/v1/templates/WJ_1
```

当前开发机没有 Docker，因此这里只完成了可部署配置和脚本，尚未在本机启动容器。

## 4. 生产环境的入口控制

- PostgreSQL 和 MinIO 不对公网开放。
- 业务 API 只开放 `GET /api/v1/templates/...`。
- 写入脚本只在内网、VPN 或跳板机执行。
- 已发布模板不原地覆盖，修改必须创建新版本。
- 数据库和对象存储定期备份。
