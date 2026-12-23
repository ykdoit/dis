# 自然灾害公众科普系统 REST 接口契约与工程基线

- **文档版本**：V1.0
- **冻结日期**：2026-12-23
- **适用范围**：公众端、后台管理端、统一后端服务（FastAPI）与前端路由入口
- **关联文档**：《软件开发需求清单》《系统架构设计》《开发计划》
- **契约原则**：新增科普系统接口按本契约实现；既有推演模拟接口保持原路径与原响应结构不变，避免影响现有工作台和冒烟测试。

## 一、现有工程基线（不可破坏）

### 1.1 后端基线

- 技术栈：FastAPI、Pydantic 2、SQLAlchemy 2、SQLite（开发默认 `backend/data/natdis.db`）。
- 启动入口：`backend/app/main.py`，API 前缀 `/api/v1`，静态文件挂载 `/files` 到 `settings.data_dir`。
- 运行约束：一期单 worker，不引入 Redis/Celery；后台任务使用进程内执行器。
- 既有接口（保持原路径、原方法、原原始 JSON 响应，不套新响应信封）：

| 方法 | 路径 | 说明 |
| --- | --- | --- |
| GET | `/health` | 健康检查，返回 `{"status":"ok","app":...}` |
| GET | `/api/v1/models` | 模型列表，返回数组 |
| GET | `/api/v1/models/{code}` | 模型详情 |
| PATCH | `/api/v1/models/{code}` | 修改模型参数/启用状态，`config_version` 自增 |
| DELETE | `/api/v1/models/{code}` | 停用模型（逻辑停用） |
| GET | `/api/v1/scenarios` | 情景列表，返回数组 |
| POST | `/api/v1/scenarios` | 新建情景，201 |
| GET | `/api/v1/scenarios/{id}` | 情景详情 |
| PATCH | `/api/v1/scenarios/{id}` | 更新情景 |
| DELETE | `/api/v1/scenarios/{id}` | 删除情景，204 |
| GET | `/api/v1/sim/runs` | 推演运行列表，支持 `?scenario_id=` |
| POST | `/api/v1/sim/runs` | 提交推演，201 |
| GET | `/api/v1/sim/runs/{id}` | 推演运行详情/轮询 |
| GET | `/api/v1/sim/runs/{id}/snapshots` | 推演快照列表 |
| POST | `/api/v1/sim/runs/{id}/cancel` | 取消推演 |
| GET | `/files/{path}` | 本地推演结果、瓦片、影像等静态文件 |

- 已有模块：`app/api/v1/{models,scenarios,sim}.py`、`app/models/entities.py`、`app/schemas.py`、`app/services`、`app/engine`、`app/tasks`。
- 后端冒烟基线命令（在 `backend/` 下）：`.venv/bin/python tests/smoke.py`，必须保持通过。
- 新增接口不得修改以上既有响应的字段名和数据结构；新增的健康检查别名 `/api/v1/health` 与既有 `/health` 并存。

### 1.2 前端基线

- 技术栈：Vue 3.5 + TypeScript + Vite 6；当前入口 `frontend/src/main.ts` 直接挂载 `App.vue`，`App.vue` 渲染 `WorkspaceLayout`。
- 当前没有 Vue Router，也没有 `router-view`；现有页面是推演工作台原型。
- 现有 API 客户端 `frontend/src/api/client.ts` 固定请求前缀 `/api/v1`，按原始 JSON 解析既有接口；新业务客户端必须独立封装并解包新接口的统一响应信封，不能改动既有 `api` 对象的行为。
- 本机构建约束：默认 `node` 为 v16，Vite 6 要求 Node ≥ 18；使用 `PATH=/opt/homebrew/bin:$PATH npm run build`（或等价的 Node 18 环境）。
- 现有开发代理：`/api`、`/files` 代理到 `http://127.0.0.1:8000`。

## 二、全局 REST 约定

### 2.1 路径与格式

- 新接口统一前缀：`/api/v1`。
- 面向公众：`/api/v1/public/**`；后台：`/api/v1/admin/**`；认证：`/api/v1/auth/**`；文件：`/api/v1/files/**`；健康检查：`/api/v1/health`。
- 请求和响应使用 `application/json; charset=utf-8`；文件上传使用 `multipart/form-data`。
- 资源名使用复数小写名词，多单词使用短横线（如 `content-reviews`、`quiz-activities`）。
- 时间统一使用 ISO 8601 带时区字符串（推荐 UTC，前端本地化展示）；日期字段用 `YYYY-MM-DD`。
- 查询参数：`page`（从 1 开始）、`page_size`（默认 20，最大 100）、`sort`（如 `-created_at`）；筛选项使用明确命名的查询参数。
- 每个响应回显 `X-Request-ID`；客户端可传入 `X-Request-ID`，后端在日志与错误体中复用。

### 2.2 响应信封

新接口统一返回信封；**既有 `/models`、`/scenarios`、`/sim` 接口除外**：

成功：

```json
{
  "code": "OK",
  "message": "success",
  "data": {},
  "request_id": "req_20261223_001"
}
```

失败：

```json
{
  "code": "AUTH_INVALID_TOKEN",
  "message": "登录状态已失效，请重新登录",
  "details": null,
  "request_id": "req_20261223_001"
}
```

分页数据放在 `data` 中：

```json
{
  "items": [],
  "page": 1,
  "page_size": 20,
  "total": 0,
  "total_pages": 0
}
```

- 创建成功返回 `201`；查询、更新、动作成功返回 `200`；删除成功返回 `204`（无响应体）。
- 业务动作失败必须使用合适 HTTP 状态码，不返回 `200` 包裹失败。
- 错误码与 HTTP 状态建议：

| HTTP | code | 场景 |
| --- | --- | --- |
| 400 | `BAD_REQUEST` | 请求语义错误、参数组合非法 |
| 401 | `AUTH_INVALID_CREDENTIALS` / `AUTH_TOKEN_EXPIRED` / `AUTH_INVALID_TOKEN` | 未登录、凭据错误、令牌失效 |
| 403 | `AUTH_FORBIDDEN` / `ACCOUNT_DISABLED` | 权限不足、账号被停用 |
| 404 | `NOT_FOUND` | 资源不存在 |
| 409 | `CONFLICT` / `INVALID_STATE_TRANSITION` / `IDEMPOTENCY_CONFLICT` | 唯一约束冲突、非法状态流转、幂等键复用但参数不同 |
| 413 | `FILE_TOO_LARGE` | 上传文件超限 |
| 415 | `UNSUPPORTED_MEDIA_TYPE` | 文件类型不支持 |
| 422 | `VALIDATION_ERROR` | 请求字段校验失败，`details` 返回字段错误列表 |
| 429 | `RATE_LIMITED` | 登录、短信、提交类接口触发频控 |
| 500 | `INTERNAL_ERROR` | 未预期服务端异常 |
| 502/503 | `THIRD_PARTY_UNAVAILABLE` / `SERVICE_UNAVAILABLE` | 第三方适配器或依赖不可用 |

- 校验错误 `details` 示例：`[{"field":"name","message":"不能为空"}]`。

### 2.3 鉴权与权限

- 认证方式：JWT Access Token + Refresh Token；请求头 `Authorization: Bearer <access_token>`。
- 登录响应返回 `access_token`、`token_type`、`expires_in`、`user`；Refresh Token 通过 `HttpOnly; Secure; SameSite=Lax` Cookie 下发，由 `/api/v1/auth/refresh` 轮换，前端不把刷新令牌写入 localStorage。
- 公众端与后台共用 `/api/v1/auth/**`，用户表统一，通过角色和权限隔离后台能力；后台接口必须叠加 RBAC 校验。
- JWT claims 至少包含：`sub`（用户 ID）、`user_type`（`public`/`admin`）、`roles`、`permissions`、`iat`、`exp`、`jti`。
- 权限编码建议 `domain:resource:action`，例如 `cms:content:read`、`cms:content:write`、`cms:content:review`、`place:place:manage`、`quiz:question:manage`、`system:user:manage`。
- 初始角色基线：`public_user`（公众）、`content_editor`（内容编辑）、`content_reviewer`（内容审核）、`place_manager`（场所管理）、`quiz_manager`（答题运营）、`system_admin`（系统管理员）、`auditor`（审计只读，P2 可选）。
- 公开读接口允许匿名访问；个人中心、答题提交、反馈提交需要公众登录；所有 `/api/v1/admin/**` 需要后台登录且校验对应权限。
- 登录、后台写操作、审核、导入导出、权限变更必须写入审计日志（操作人、动作、资源、请求 ID、IP、结果摘要，敏感字段脱敏）。

### 2.4 幂等、分页与文件

- 关键写接口支持 `Idempotency-Key` 请求头；`POST /public/quiz/attempts`、`POST /public/feedback`、后台导入/批量操作要求使用，服务端至少保留 24 小时结果；相同键相同请求返回首次结果，相同键不同请求返回 `409 IDEMPOTENCY_CONFLICT`。
- 列表接口统一分页结构；`sort` 允许字段白名单，禁止拼接原始 SQL。
- 文件上传：`POST /api/v1/files`，`multipart/form-data`，字段 `file`、`scene`（如 `content_cover`、`content_media`、`place_photo`、`feedback_attachment`）；图片默认限制 5 MB，音视频等按场景配置阈值并校验 MIME 与扩展名。
- 上传响应 `data`：`{id, url, filename, mime_type, size, sha256}`；URL 可走既有 `/files/...` 或后续对象存储签名地址。删除文件采用逻辑删除，已被业务引用的文件不得物理删除。

## 三、认证与公众端接口

### 3.1 认证接口 `/api/v1/auth`

| 方法 | 路径 | 鉴权 | 说明 |
| --- | --- | --- | --- |
| POST | `/register` | 否 | 公众注册：`{phone, password, nickname, sms_code}`，仅创建 `public_user` |
| POST | `/login` | 否 | `{account, password, client: "public" \| "admin"}`；后台登录校验后台角色 |
| POST | `/refresh` | 否（依赖 HttpOnly Cookie） | 轮换 Refresh Token，返回新的 `access_token` 与 `user` |
| POST | `/logout` | 是 | 撤销当前会话并清理 Refresh Cookie，返回 204 |
| POST | `/sms-codes` | 否 | `{phone, scene: "register" \| "login" \| "reset_password"}`，按手机号+场景频控 |
| POST | `/password/reset` | 否 | `{phone, sms_code, new_password}` |
| GET | `/me` | 是 | 返回当前用户、角色与权限集合 |

登录响应示例（`data` 内）：

```json
{
  "access_token": "eyJ...",
  "token_type": "bearer",
  "expires_in": 7200,
  "user": {
    "id": 1,
    "username": "demo",
    "nickname": "演示用户",
    "avatar_url": null,
    "user_type": "public",
    "roles": ["public_user"],
    "permissions": ["profile:read"]
  }
}
```

### 3.2 公众首页、分类与科普内容

| 方法 | 路径 | 鉴权 | 说明与主要参数 |
| --- | --- | --- | --- |
| GET | `/public/home` | 否 | 首页聚合：轮播、灾种入口、推荐内容、近期活动、最新预警摘要 |
| GET | `/public/disasters` | 否 | 灾种列表（含编码、名称、图标、简介、启用状态） |
| GET | `/public/categories` | 否 | 科普分类列表，可按 `disaster_id` 过滤 |
| GET | `/public/banners` | 否 | 轮播列表，`position=home` 等；仅返回已发布且在有效期内的数据 |
| GET | `/public/contents` | 否 | 已发布内容分页；支持 `disaster_id`、`category_id`、`content_type`、`keyword`、`page`、`page_size`、`sort` |
| GET | `/public/contents/{id}` | 否 | 内容详情；仅可访问已发布内容，返回正文、封面、附件、浏览数、发布时间、学习时长建议 |
| GET | `/public/cases` | 否 | 典型案例分页列表，支持 `disaster_id`、`keyword` |
| GET | `/public/cases/{id}` | 否 | 案例详情，字段与内容详情兼容 |
| GET | `/public/search` | 否 | 全站检索：`q` 必填，支持 `disaster_id`、`content_type`、`page`、`page_size`；无结果返回空分页而不是 404 |

内容列表项至少包含：`id, title, summary, cover_url, disaster_id, disaster_name, category_id, content_type, published_at, view_count, tags`。
未知或已下架内容对公众返回 `404 NOT_FOUND`，不泄露草稿内容。

### 3.3 避险自救与物资清单

| 方法 | 路径 | 鉴权 | 说明与主要参数 |
| --- | --- | --- | --- |
| GET | `/public/guides` | 否 | 指南分页；支持 `disaster_id`、`stage`（`pre`/`during`/`after`）、`keyword` |
| GET | `/public/guides/{id}` | 否 | 指南详情，包含适用灾种、阶段、步骤正文、注意事项、参考附件 |
| GET | `/public/supplies` | 否 | 应急物资清单；支持 `disaster_id`，返回物资名称、数量建议、说明、是否必备 |

### 3.4 避难场所

| 方法 | 路径 | 鉴权 | 说明与主要参数 |
| --- | --- | --- | --- |
| GET | `/public/places` | 否 | 已发布场所分页；支持 `disaster_id`、`category_id`、`keyword`、`lat`、`lng`、`radius_km` |
| GET | `/public/places/{id}` | 否 | 场所详情：名称、地址、经纬度、容量、级别、开放时间、联系电话、设施、图片 |
| GET | `/public/places/nearby` | 否 | 附近场所（P1）：`lat`、`lng` 必填，`radius_km` 默认 10（上限 100），按距离升序 |
| GET | `/public/places/{id}/route` | 否 | 到场所的路线规划（P1）：`from_lat`、`from_lng` 必填，`mode=walking\|driving`；返回距离、预计时长、路线折线；第三方不可用时返回明确降级标识和直线距离 |

场所列表项至少包含：`id, name, address, longitude, latitude, distance_km, category_id, category_name, capacity, status`。

### 3.5 答题互动

| 方法 | 路径 | 鉴权 | 说明 |
| --- | --- | --- | --- |
| GET | `/public/quiz/activities` | 否 | 已发布且未结束活动分页，返回活动名称、封面、起止时间、题量、参与人数 |
| GET | `/public/quiz/activities/{id}` | 否 | 活动详情与题目/选项；**不返回标准答案和解析** |
| POST | `/public/quiz/attempts` | 是 | 提交答卷；请求 `{activity_id, answers: [{question_id, option_ids: [1,2]}]}`；要求 `Idempotency-Key`；返回得分、是否通过、答题明细 |
| GET | `/public/quiz/attempts/{id}` | 是 | 查询本人答卷结果与解析；非本人返回 404/403，不泄露他人数据 |
| GET | `/public/quiz/records` | 是 | 本人答题记录分页，支持 `activity_id`、`page`、`page_size` |

- 自动评分规则：单选/判断题按选项完全匹配，多选题按配置（全对得分或部分得分）执行，以活动/题目配置为准。
- 同一活动限制规则（如每人一次或取最高分）由活动配置决定；重复提交返回 `409 CONFLICT` 或按配置覆盖，契约响应中明确 `attempt_id` 与 `score`。
- 提交后前端可刷新记录；服务端必须校验题目属于该活动、选项属于题目、作答时间在活动有效期内。

### 3.6 个人中心与反馈

| 方法 | 路径 | 鉴权 | 说明 |
| --- | --- | --- | --- |
| GET | `/public/profile` | 是 | 当前用户资料、学习统计、答题统计 |
| PATCH | `/public/profile` | 是 | 修改昵称、头像、性别等可编辑字段；手机号/密码走独立安全流程 |
| GET | `/public/learning-records` | 是 | 我的学习记录分页，支持 `page`、`page_size` |
| POST | `/public/learning-records` | 是 | 上报学习记录：`{content_id, duration_seconds, progress}`；同一内容可合并更新 |
| GET | `/public/feedback` | 是 | 我的反馈列表分页 |
| POST | `/public/feedback` | 是 | 提交反馈：`{type, title, content, contact, attachment_ids: []}`；要求 `Idempotency-Key` |
| GET | `/public/feedback/{id}` | 是 | 我的反馈详情与官方回复；仅本人可见 |

## 四、后台管理端接口 `/api/v1/admin`

所有接口均要求后台登录及对应 RBAC 权限；写操作记录审计日志。通用返回仍使用统一响应信封。

### 4.1 内容资源与宣传管理

| 方法 | 路径 | 说明 |
| --- | --- | --- |
| GET/POST | `/admin/disasters` | 灾种列表/新建；支持 `enabled` 过滤 |
| GET/PUT/DELETE | `/admin/disasters/{id}` | 灾种详情/更新/逻辑停用 |
| GET/POST | `/admin/categories` | 科普分类列表/新建，支持 `disaster_id` |
| GET/PUT/DELETE | `/admin/categories/{id}` | 分类详情/更新/删除（有关联内容时禁止物理删除） |
| GET | `/admin/contents` | 内容管理分页；支持 `status`、`disaster_id`、`category_id`、`content_type`、`keyword`、`page`、`page_size` |
| POST | `/admin/contents` | 新建内容草稿，返回 201 |
| GET | `/admin/contents/{id}` | 内容编辑详情（含草稿、审核记录） |
| PUT | `/admin/contents/{id}` | 全量更新内容字段；已发布内容修改需重新送审或按配置保留发布状态 |
| DELETE | `/admin/contents/{id}` | 逻辑删除/归档，返回 204 |
| POST | `/admin/contents/{id}/submit-review` | 提交审核：`{comment}`；仅 `draft`/`rejected` 可提交 |
| GET | `/admin/content-reviews` | 待审核/已审核队列分页；支持 `status`、`disaster_id`、`keyword` |
| PATCH | `/admin/contents/{id}/review` | 审核：`{action: "approve" \| "reject", comment}`；审核通过进入可发布状态 |
| PATCH | `/admin/contents/{id}/status` | 发布/下架：`{status: "published" \| "offline"}`；校验状态流转 |
| GET/POST | `/admin/banners` | 轮播列表/新建；字段含标题、图片、链接、排序、有效期、状态 |
| GET/PUT/DELETE | `/admin/banners/{id}` | 轮播详情/更新/删除 |
| GET/POST | `/admin/activities` | 科普宣传活动列表/新建；字段含标题、封面、内容、起止时间、地点、状态 |
| GET/PUT/DELETE | `/admin/activities/{id}` | 活动详情/更新/删除（发布后下架优先用状态更新） |

内容状态：`draft`（草稿）→ `pending_review`（待审核）→ `published`（已发布）/ `rejected`（已驳回）；`published` ↔ `offline`（已下架）；`rejected` 可修改后重新送审。非法流转返回 `409 INVALID_STATE_TRANSITION`。

### 4.2 场所、答题与反馈管理

| 方法 | 路径 | 说明 |
| --- | --- | --- |
| GET | `/admin/places` | 场所管理分页；支持 `status`、`disaster_id`、`category_id`、`keyword`、`page`、`page_size` |
| POST | `/admin/places` | 新建场所，默认 `draft`，返回 201 |
| GET/PUT/DELETE | `/admin/places/{id}` | 场所详情/更新/逻辑删除 |
| PATCH | `/admin/places/{id}/status` | 状态流转：`{status: "draft" \| "published" \| "offline"}` |
| POST | `/admin/places/import` | 批量导入（`multipart/form-data`，CSV/XLSX），返回成功数、失败行与错误原因；默认进入草稿/待发布 |
| GET | `/admin/places/export` | 导出场所列表（CSV/XLSX），支持与列表相同的筛选条件 |
| GET/POST | `/admin/questions` | 题库分页/新建；支持题型（单选、多选、判断）、难度、灾种、启用状态 |
| GET/PUT/DELETE | `/admin/questions/{id}` | 题目详情/更新/删除；题目含选项、答案、解析、分值 |
| GET/POST | `/admin/exams` | 试卷列表/新建；支持关联题目与组卷规则 |
| GET/PUT/DELETE | `/admin/exams/{id}` | 试卷详情/更新/删除 |
| GET/POST | `/admin/quiz-activities` | 答题活动列表/新建；支持起止时间、关联试卷、参与规则、状态 |
| GET/PUT/DELETE | `/admin/quiz-activities/{id}` | 答题活动详情/更新/删除 |
| PATCH | `/admin/quiz-activities/{id}/status` | 发布/结束/下架：`{status: "draft" \| "published" \| "ended" \| "offline"}` |
| GET | `/admin/feedbacks` | 反馈列表分页；支持 `status`、`type`、`keyword`、`page`、`page_size` |
| GET | `/admin/feedbacks/{id}` | 反馈详情与附件、处理记录 |
| PATCH | `/admin/feedbacks/{id}` | 更新处理状态/回复：`{status: "processing" \| "resolved" \| "closed", reply}` |

### 4.3 统计与系统管理

| 方法 | 路径 | 说明 |
| --- | --- | --- |
| GET | `/admin/statistics/overview` | 总览指标：内容数、发布数、用户数、答题次数、反馈数、场所数 |
| GET | `/admin/statistics/contents` | 内容统计：按时间范围、灾种、分类聚合浏览量、学习量、发布量 |
| GET | `/admin/statistics/quiz` | 答题统计：参与人数、完成率、平均分、题目正确率 |
| GET | `/admin/statistics/places` | 场所统计：按灾种/区域/状态统计数量与访问量（P1） |
| GET | `/admin/statistics/export` | 统计导出（P1）；`format=csv\|xlsx`，需权限并记录审计 |
| GET/POST | `/admin/users` | 后台用户列表/新建；支持 `status`、`role_id`、`keyword` |
| GET/PUT/DELETE | `/admin/users/{id}` | 用户详情/更新/停用；不能删除当前登录账号 |
| PATCH | `/admin/users/{id}/status` | 启用/停用：`{status: "active" \| "disabled"}` |
| GET/POST | `/admin/roles` | 角色列表/新建；含权限编码集合 |
| GET/PUT/DELETE | `/admin/roles/{id}` | 角色详情/更新/删除；已绑定用户的角色优先停用 |
| GET/PUT | `/admin/menus` | 后台菜单与按钮权限树维护（P0 可先提供只读查询，P1 开放编辑） |
| GET/PUT | `/admin/configs` | 系统参数读取/更新；敏感配置不回显明文 |
| GET/POST | `/admin/dicts` | 数据字典类型列表/新建 |
| GET/PUT/DELETE | `/admin/dicts/{id}/items` | 字典项维护（路径中的 id 为字典类型 ID） |
| GET | `/admin/logs/operation` | 操作日志分页；支持 `operator`、`action`、`resource`、时间范围 |
| GET | `/admin/logs/login` | 登录日志分页；支持账号、IP、时间范围 |

## 五、文件、健康检查与第三方边界

| 方法 | 路径 | 鉴权 | 说明 |
| --- | --- | --- | --- |
| POST | `/api/v1/files` | 是 | 上传文件，`multipart/form-data`；返回 `{id, url, filename, mime_type, size, sha256}` |
| GET | `/api/v1/files/{id}` | 是（本人或后台权限） | 文件元数据；敏感附件校验归属 |
| DELETE | `/api/v1/files/{id}` | 后台权限 | 逻辑删除文件，已被引用时返回 `409 CONFLICT` |
| GET | `/api/v1/health` | 否 | 新健康检查别名：`{status, app, database, timestamp}` |
| GET | `/health` | 否 | 保留既有健康检查，响应结构不变 |
| POST | `/api/v1/callbacks/content-review` | 回调校验 | 内容审核服务回调（P1）；校验签名、幂等处理 |
| POST | `/api/v1/callbacks/alerts` | 回调校验 | 预警平台回调（P1）；校验来源、去重入库 |

第三方能力统一由后端 `integrations` 层封装：短信、地图定位与路线、对象存储/CDN、内容审核、预警资讯、推送、埋点。前端不得直接持有第三方密钥；第三方失败必须降级并保留可重试/失败状态，不能阻塞主流程。P2 外部认证/发布能力通过独立适配器和开关接入，不影响既有接口。

## 六、状态与字段约定

### 6.1 业务状态

| 资源 | 状态值 | 初始状态 | 允许流转 |
| --- | --- | --- | --- |
| 内容 | `draft`、`pending_review`、`rejected`、`published`、`offline` | `draft` | `draft→pending_review`；`pending_review→published/rejected`；`rejected→draft/pending_review`；`published↔offline` |
| 场所 | `draft`、`published`、`offline` | `draft` | `draft→published`；`published↔offline`；`offline→published` |
| 答题活动 | `draft`、`published`、`ended`、`offline` | `draft` | `draft→published`；`published→ended/offline`；`ended→offline` |
| 反馈 | `pending`、`processing`、`resolved`、`closed` | `pending` | `pending→processing`；`processing→resolved`；`resolved/processing→closed` |
| 用户 | `active`、`disabled` | `active` | `active↔disabled` |

### 6.2 通用字段

- 列表项至少包含 `id`、`created_at`、`updated_at`；后台实体包含 `status`。
- 后台用户/操作人字段统一返回 `{id, username, nickname}` 或 `operator_id`，不得回传密码哈希、 Refresh Token、第三方密钥。
- 富文本内容必须服务端清洗；封面/附件使用文件 ID 或受控 URL；排序字段单独校验。
- 统计接口使用 `start_date`、`end_date` 查询参数，按业务时区（默认 `Asia/Shanghai`）解释，响应返回统计口径与生成时间。

## 七、前端路由入口基线

### 7.1 路由技术约束

- 新增 `frontend/src/router/index.ts`，在 `main.ts` 注册 Vue Router；根组件 `App.vue` 使用 `<router-view />`，不再直接固定渲染 `WorkspaceLayout`。
- 路由 meta 统一包含 `title`、`layout`（`public`/`admin`/`workbench`）、`requiresAuth`、`roles`、`permissions`。
- 公众端使用独立 `PublicLayout`，后台使用 `AdminLayout`；未登录访问个人中心跳转 `/login`，后台未登录/无权限跳转 `/admin/login` 或 403 页面。
- 现有推演工作台保留到 `/sim` 路径，不放入公众和后台导航；既有 `/api`、`/files` 代理配置保持不变。
- 路由懒加载页面组件；路由守卫只做入口拦截，最终权限仍由后端接口校验。

### 7.2 公众端路由

| 路径 | 页面 | 鉴权 | 优先级 |
| --- | --- | --- | --- |
| `/` | 首页（轮播、灾种入口、推荐内容、近期活动） | 否 | P0 |
| `/disasters/:code` | 灾种专题页 | 否 | P0 |
| `/contents` | 科普内容列表/筛选 | 否 | P0 |
| `/contents/:id` | 科普内容详情 | 否 | P0 |
| `/cases`、`/cases/:id` | 典型案例列表/详情 | 否 | P1 |
| `/guides`、`/guides/:id` | 避险自救指南列表/详情 | 否 | P0 |
| `/supplies` | 应急物资清单 | 否 | P1 |
| `/places` | 避难场所列表/地图 | 否 | P0 |
| `/places/:id` | 避难场所详情 | 否 | P0 |
| `/search` | 全站检索 | 否 | P1 |
| `/quiz` | 答题活动列表 | 否 | P0 |
| `/quiz/:activityId` | 活动详情/开始答题 | 是 | P0 |
| `/quiz/attempts/:attemptId` | 答题结果与解析 | 是 | P0 |
| `/profile` | 个人中心概览 | 是 | P0 |
| `/profile/learning` | 我的学习记录 | 是 | P1 |
| `/profile/records` | 我的答题记录 | 是 | P0 |
| `/profile/feedback` | 我的反馈列表/提交 | 是 | P0 |
| `/login`、`/register`、`/forgot-password` | 公众登录/注册/找回密码 | 否 | P0 |
| `/:pathMatch(.*)*` | 404 页面 | 否 | P0 |

### 7.3 后台管理端路由

| 路径 | 页面 | 权限基线 | 优先级 |
| --- | --- | --- | --- |
| `/admin/login` | 后台登录 | 否 | P0 |
| `/admin` | 管理首页/数据概览 | 后台登录 | P0 |
| `/admin/contents`、`/admin/contents/new`、`/admin/contents/:id/edit` | 内容编辑管理 | `cms:content:read/write` | P0 |
| `/admin/content-reviews` | 内容审核队列 | `cms:content:review` | P0 |
| `/admin/disasters`、`/admin/categories` | 灾种与分类 | `cms:taxonomy:manage` | P0 |
| `/admin/banners`、`/admin/activities` | 宣传轮播与活动 | `cms:promotion:manage` | P1 |
| `/admin/places` | 场所维护与导入导出 | `place:place:manage` | P0 |
| `/admin/questions`、`/admin/exams`、`/admin/quiz-activities` | 题库、试卷、答题活动 | `quiz:manage` | P0 |
| `/admin/feedbacks`、`/admin/feedbacks/:id` | 用户反馈处理 | `feedback:manage` | P0 |
| `/admin/statistics` | 数据统计 | `statistics:read` | P1 |
| `/admin/system/users`、`/roles`、`/menus`、`/configs`、`/dicts`、`/logs` | 系统管理（RBAC、参数、字典、日志） | `system:*` | P0/P1 |
| `/sim` | 既有推演工作台 | 后台登录（开发期可放宽） | 保留 |

## 八、后端路由与测试验收边界

- 目标新增路由模块：`app/api/v1/auth.py`、`public_*.py`、`admin_*.py`、`files.py`、`health.py`、扩展 `callbacks.py`；统一在 `main.py` 以 `settings.api_prefix` 注册，不改变既有路由注册顺序和行为。
- 新增接口统一异常处理器负责响应信封、错误码与 `request_id`；既有路由不被新处理器改变原始输出（通过路由分组或独立响应封装隔离）。
- 新增测试必须覆盖：注册/登录/刷新/退出、公开内容与下架内容隔离、RBAC 拒绝、内容审核与发布状态流转、场所附近查询、答题提交幂等与自动评分、反馈提交与回复、文件上传校验、分页与统一错误体。
- 既有验证回归：后端 `tests/smoke.py` 必须通过；前端 `PATH=/opt/homebrew/bin:$PATH npm run build` 必须通过。
- 本契约冻结后，如后续需要变更既有接口字段或路径，必须先更新本文档并保留兼容期；新增能力优先追加资源路径，不覆盖既有路由。
