# API 接口设计文档（API Design）

> 项目：智能芯片良率分析与异常诊断平台
> 仓库：https://github.com/dxc123Rain/SCYM
> 配套：架构设计.md、Agent设计.md、数据库设计.md
> 读者：前端开发、后端开发、接口联调测试

---

## 一、概述

平台后端用 **FastAPI** 提供 REST API（表征性状态传输接口，基于 HTTP 协议让前后端对话）。每个 Agent 对应一个或多个 endpoint（接口地址，程序对外开的门牌号），统一经 `api/main.py` 挂载；`/chat` 与 `/qa` 走 `orchestrator`（编排器）统一分发。

**Base URL（基础地址）**：`http://127.0.0.1:8000`（开发态）；生产态由 nginx（反向代理）统一对外。

> 所有请求/响应均为 `application/json`（JSON，一种轻量数据交换格式），时间字段用 ISO8601（如 `2026-08-13T10:00:00Z`）。

---

## 二、统一返回格式

所有接口返回同一结构（`common/response.py` 的 `ApiResponse`）：

```json
{
  "code": 0,
  "msg": "success",
  "data": { },
  "confidence": 0.92
}
```

| 字段 | 类型 | 说明 |
|------|------|------|
| `code` | int | 业务码：`0`=成功，非 0=失败（见 §三） |
| `msg` | string | 提示信息 |
| `data` | object | 业务数据，结构因接口而异 |
| `confidence` | float/null | 置信度（0~1），非 AI 类接口为 null |

---

## 三、错误码约定

| code | HTTP 状态 | 含义 |
|------|:---:|------|
| 0 | 200 | 成功 |
| 40001 | 400 | 入参校验失败（InvalidInputError） |
| 40002 | 400 | 模型未就绪（ModelNotReadyError） |
| 40003 | 400 | NL2SQL 生成失败 |
| 40004 | 400 | 图谱为空（GraphEmptyError） |
| 40101 | 401 | 未登录 / token（令牌，登录凭证）失效 |
| 40301 | 403 | 无权限（RBAC 拒绝） |
| 42901 | 429 | 限流（请求过多） |
| 50000 | 500 | 服务器内部错误（返回时带 `error_id` 便于排查） |

错误体示例：
```json
{ "code": 40002, "msg": "defect_cnn 权重未训练，请先运行 train", "data": null, "confidence": null }
```

---

## 四、鉴权（Authentication）

- 方式：**JWT（JSON Web Token，登录凭证令牌）**，无状态。
- 流程：用户登录 → 后端签发 access token（2h 过期）+ refresh token（7d）→ 后续请求带 `Authorization: Bearer <token>` 头。
- 中间件：`api/main.py` 全局校验，除 `/health`、`/auth/login` 外全部要求鉴权。
- 权限：从 JWT 解析 `role`（engineer/manager/admin），RBAC（基于角色的访问控制）控制数据可见范围（如工程师只能看自己产线）。

登录示例：
```http
POST /auth/login
{ "username": "alice", "password": "******" }
→ { "code":0, "data": { "access_token":"eyJ...", "refresh_token":"eyJ..." } }
```

---

## 五、端点清单

### 5.1 健康检查
```
GET /health
→ { "code":0, "msg":"ok", "data": {"status":"up","version":"0.1.0"}, "confidence":null }
```

### 5.2 缺陷识别
```
POST /defect/predict
Content-Type: multipart/form-data
字段: file=晶圆图文件(png/npy)

→ {
  "code":0, "msg":"success",
  "data": {
    "defect_pattern": "Edge-Ring",
    "probabilities": {"Center":0.01,"Edge-Ring":0.87,...},
    "wafer_heatmap": "data:image/png;base64,..."
  },
  "confidence": 0.87
}
```
依赖：defect_detection Agent（阶段 1）。

### 5.3 良率预测
```
POST /yield/predict
{ "line_no":"LINE3", "temperature":320.5, "pressure":3.2, "rf_power":300, "spin_speed":1500 }

→ {
  "code":0, "msg":"success",
  "data": { "predicted_yield": 91.3, "top_factors":["temperature","pressure"] },
  "confidence": 0.78
}
```
依赖：yield_prediction Agent（阶段 3）。

### 5.4 根因分析
```
POST /rootcause/analyze
{ "defect_id": 123 }

→ {
  "code":0, "msg":"success",
  "data": {
    "ranked_causes": [
      {"node":"Equipment:Litho-01","reason":"光刻对准偏移","score":0.81},
      {"node":"Material:PR-07","reason":"光刻胶批次异常","score":0.55}
    ],
    "evidence_path": "[Defect:Edge-Ring]<-[CAUSES]-[Equipment:Litho-01]"
  },
  "confidence": 0.81
}
```
依赖：root_cause Agent + Neo4j（阶段 2）。

### 5.5 异常监测
```
GET /anomaly/status?line_no=LINE3
→ { "code":0, "data": { "status":"normal", "anomalies":[] }, "confidence":null }

# 实时流（可选 WebSocket）
WS /anomaly/stream
→ 服务端主动推: {"param":"temperature","value":412.3,"severity":"critical","ts":"..."}
```
依赖：anomaly_monitoring Agent + Redis（阶段 5）。

### 5.6 产线问答
```
POST /qa
{ "question": "上周 3 号线良率多少？" }

→ {
  "code":0, "msg":"success",
  "data": {
    "answer": "上周 3 号线平均良率 91.3%，较目标 93% 低 1.7pct。",
    "sources": ["qa_sessions#...","doc: Litho规范 p3"],
    "intent": "yield_query"
  },
  "confidence": 0.85
}
```
依赖：production_qa Agent + nl2sql + rag（阶段 4）。

### 5.7 统一对话入口（推荐前端主用）
```
POST /chat
{ "message": "这张晶圆图有什么问题？", "session_id":"sess_abc" }
→ orchestrator 自动识别意图 → 路由到对应 Agent → 返回同 §二 结构
```
> `/chat` 是前端统一入口，内部按 intent 分发到 5.2~5.6 对应 Agent；也可直接调具体 endpoint 做精细控制。

---

## 六、分页、限流与版本

| 项 | 约定 |
|----|------|
| 分页 | 列表类接口用 `page`(默认1) + `page_size`(默认20)，返回含 `total` |
| 限流 | 单用户 60 req/min（Redis 计数器实现），超了返 42901 |
| 版本 | 路径前缀 `/api/v1`，后续不兼容变更升 v2 |
| CORS（跨域，浏览器安全策略） | 开发态允许 `http://localhost:8501`（Streamlit 默认端口） |

---

## 七、API 文档自动生成

FastAPI 自带 **Swagger UI**（接口调试页面）：启动后访问 `http://127.0.0.1:8000/docs` 即可看到所有 endpoint、试调、导出 OpenAPI JSON。每个 endpoint 用 Pydantic（数据校验库）模型声明入参/出参，文档自动同步，无需手维护。

---

> 至此 5 份设计文档齐全：架构设计.md / 数据库设计.md / RAG设计.md / Agent设计.md / API接口设计.md，加之前的 PRD / 需求分析 / 模块设计，构成完整设计体系。下一步：等你确认设计文档后，按阶段 1 写/核对代码。
