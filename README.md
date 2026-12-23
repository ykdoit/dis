# 自然灾害公众科普系统（NatDis）

**FastAPI 后端 + Vue3 前端**：在既有灾害推演基线上扩展公众科普 H5 与独立后台管理端，统一 RESTful API（`/api/v1`），本地文件存储，不引入 Redis / Celery / 对象存储。

## 功能与端（三个独立入口）

- **公众端 H5**（`http://localhost:5173/`，兼容旧链接 `/#/public`）：科普内容浏览/搜索、灾害分类、避难场所附近查询、在线答题自动评分、个人中心/学习记录、意见反馈；不承载后台和推演页面。
- **管理后台**（`http://localhost:5180/admin.html`，默认端口 `5173/admin.html`）：管理员/角色 RBAC、内容创建/送审/审核发布/下架、避难场所导入导出、题库与答题活动、意见反馈处理、统计概览与日志；只保留后台管理能力。
- **既有推演工作台**（`http://localhost:5180/workspace.html`，默认端口 `5173/workspace.html`）：`/models`、`/scenarios`、`/sim` 兼容保留，不回归，与公众端/管理后台分入口构建。
设计文档：
- `docs/自然灾害公众科普系统开发计划.md`
- `docs/自然灾害公众科普系统系统架构设计.md`
- `docs/自然灾害公众科普系统软件开发需求清单.md`
- `docs/自然灾害公众科普系统REST接口契约与工程基线.md`

## 目录

```
natdis/
├── backend/
│   ├── app/
│   │   ├── core/       配置、数据库、安全/RBAC、统一响应、本地文件存储
│   │   ├── models/     推演实体 + 科普业务实体
│   │   ├── schemas.py / civic_schemas.py  API 出入参
│   │   ├── engine/     模型适配器契约 + 演示适配器 + 注册表
│   │   ├── tasks/      进程内任务执行器（信号量限流 + 状态落库）
│   │   ├── services/   初始化种子、内容导出、审计
│   │   └── api/v1/     auth / public / admin / files / health / models / scenarios / sim
│   └── tests/          冒烟、鉴权 RBAC、API 契约、端到端流程
└── frontend/           Vue3 + TS + Vite：公众端、管理后台、推演工作台
```

## 后端启动

```bash
cd backend
python3 -m venv .venv && source .venv/bin/activate
pip install -r requirements.txt
uvicorn app.main:app --reload --port 8000
```

> 一期约定 **单 worker**，不要加 `--workers`，否则后台任务与进程内限流会失效。
> 启动时会自动建表、写入内置模型/示例情景及科普系统种子数据（默认管理员 `admin / Admin@123456`），把上次未完成的任务标记为失败。

REST 接口文档：http://127.0.0.1:8000/docs ，统一前缀 `/api/v1`，分组：
- `/api/v1/auth/**` 认证与令牌
- `/api/v1/public/**` 公众端
- `/api/v1/admin/**` 后台管理
- `/api/v1/health` 健康检查；静态文件 `/files/**`

## 前端启动

```bash
cd frontend
npm install
npm run dev
```


打开 http://localhost:5173：公众端 H5 使用 `/`，管理后台使用 `/admin.html`，推演工作台使用 `/workspace.html`；三个入口独立挂载、独立构建。旧链接 `/#/admin`、`/#/workspace` 会自动跳转到对应独立入口。Vite 已把 `/api` 和 `/files` 代理到后端 8000。

## 管理后台

- **入口**：`http://localhost:5173/admin.html`（本机当前联调端口示例：`http://localhost:5180/admin.html`）；需管理员登录，默认账号 `admin / Admin@123456`，默认绑定手机号 `13800000000`（可通过环境变量 `SEED_ADMIN_USERNAME` / `SEED_ADMIN_PASSWORD` / `SEED_ADMIN_PHONE` 覆盖）。
- **多种登录方式**：管理后台登录页支持「账号密码登录 / 手机号验证码登录」切换。验证码登录走 `/api/v1/auth/sms-codes` 与 `/api/v1/auth/login/sms`；当前为本地模拟短信，开发模式会在发送接口和页面提示中返回 `debug_code`，生产环境请设置 `SMS_MOCK_ENABLED=false` 并通过用户管理维护后台账号绑定手机号。
- **权限模型**：后端接口统一通过 `require_permission` 做 RBAC 校验，管理后台按登录用户权限动态显示页签与操作入口；内置角色与权限种子见 `backend/app/services/civic_seed.py`（内容编辑、内容审核员、场所管理员、答题管理员、反馈处理员、系统管理员等）。主要权限码：`cms:content:read/write/review`、`cms:taxonomy:manage`、`cms:promotion:manage`、`place:place:manage`、`quiz:manage`、`feedback:manage`、`statistics:read`、`file:manage`、`system:user:manage`、`system:role:manage`、`system:config:manage`、`system:log:read`。
- **功能矩阵**：`docs/管理后台功能实现对照.md` 逐项对应 ADM-001 至 ADM-048 的后端接口、前端入口与完成状态。

## 测试与验证

```bash
cd backend
.venv/bin/python tests/smoke.py           # 既有推演冒烟（SMOKE_OK）
.venv/bin/python tests/test_auth_rbac.py  # 鉴权与 RBAC（AUTH_RBAC_OK）
.venv/bin/python tests/test_civic_api.py  # REST 契约与异常/权限边界（CIVIC_API_OK）
.venv/bin/python tests/test_civic_flow.py # 端到端业务主流程（CIVIC_FLOW_OK）
.venv/bin/python tests/test_admin_flow.py   # 后台管理端到端流程（ADMIN_FLOW_OK）
.venv/bin/python tests/test_admin_ext.py    # 后台扩展接口契约（ADMIN_EXT_OK）
.venv/bin/python tests/test_admin_complete.py # 48 项后台功能闭环（ADMIN_COMPLETE_OK）
.venv/bin/python tests/check_admin_matrix.py  # 需求对照矩阵校验（ADMIN_MATRIX_OK）

cd ../frontend
node scripts/check-admin-console.mjs       # 管理后台前端面板与接口覆盖检查（ADMIN_CONSOLE_OK）

cd ../frontend
npm run build                             # vue-tsc 类型检查 + Vite 生产构建
```

## 本机环境注意

- 后端依赖装在 `backend/.venv`（系统 python3 是 3.9，代码按 3.9 兼容写，`Optional[...]` 不用 `X | None`）。
- 前端 Vite 6 需要 Node ≥ 18，本机默认 node 是 v16；`package.json` 的 `npm run build` 会自动优先使用 `/opt/homebrew/opt/node@18/bin`，本机也可手动 `PATH=/opt/homebrew/bin:$PATH npm run dev`。
- 本机 5173 已被其他进程占用，启动前先换端口：`npm run dev -- --port 5180`；Vite 只监听 `::1`，访问用 `http://localhost:5180` 而不是 `127.0.0.1`。
- 内网镜像缺 `@rollup/rollup-darwin-arm64@4.68.8`，`package.json` 已把 rollup 与平台包一起锁到 `4.68.7`。
- 一键后台拉起：`python3 scripts/dev_up.py 8000 5180`（日志与 pid 在 `.maclaw-tmp/`）。
- 冒烟测试：`backend/.venv/bin/python backend/tests/smoke.py`，会自动建库、跑完整推演并校验结果文件可访问。

## 关键约定

- **存储**：文件全部落在 `backend/data/`，数据库只存相对路径，统一由 `LocalFileStore` 读写；大文件（瓦片、结果、视频）由 `/files` 静态目录直接对外。
  目录结构：`basemap/ raw/ layers/ runs/{run_id}/ reports/ videos/ model_configs/`。
- **模型可配置**：模型注册表存 `params_schema`（前端据此动态渲染参数表单）+ `params`（全局默认值）+ `config_version`。
  新增灾种模型 = 写一个 `ModelAdapter` 子类并在 `engine/registry.py` 注册，主系统其余代码不动。
- **可追溯**：每次推演记录 `model_code + model_version + config_version + params_snapshot`，改参数后旧推演仍可复现。
- **任务状态**：一期不用队列，用 `BackgroundTasks` + 进程内信号量（`max_concurrent_runs`，默认 1）；任务状态和进度全部落库，进程重启自动把悬挂任务置为失败。
