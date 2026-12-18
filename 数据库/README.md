# 汽车自动喷涂云端平台

本项目用于建设汽车自动喷涂系统的云端平台和配套管理平台。

系统将采购的车型三维模型与老马生成的喷涂路径作为一套可版本化的“车型喷涂资产”存入云端。现场由屋顶奥比中光 3D 相机采集喷漆房、地面棋盘格和真车位姿，边缘工控系统完成实时定位、路径变换、喷涂控制和安全处理；云端负责资产、任务、设备、数据、AI、OTA 和业务管理。

详细边界与第一版设计见 [docs/platform-baseline.md](docs/platform-baseline.md)。

当前组合数据库和读写方式见 [docs/operations.md](docs/operations.md)：PostgreSQL 保存一行一套模板的元数据，MinIO/OSS 保存模型和 path 文件；业务侧只读，管理员通过内部脚本写入。

数据库/
├── .env.example
├── docker-compose.yml
├── README.md
├── db/
│   └── schema.sql
├── docs/
│   ├── database-details.md
│   ├── data-storage-design.md
│   └── operations.md
├── examples/
│   └── WJ_1.json
├── scripts/
│   ├── register_template.py
│   └── publish_template.py
└── services/
    └── api/
        ├── main.py
        └── requirements.txt