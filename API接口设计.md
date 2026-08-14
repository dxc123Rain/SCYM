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
  "decision_metrics": {
    "model_confidence": 0.87,
    "data_completeness": 0.95,
    "risk_level": "medium",
    "auto_execution_eligible": false
  }
}
```

| 字段 | 类型 | 说明 |
|------|------|------|
| `code` | int | 业务码：`0`=成功，非 0=失败（见 §三） |
| `msg` | string | 提示信息 |
| `data` | object | 业务数据，结构因接口而异 |
| `decision_metrics` | object/null | 四项决策指标（`model_confidence`/`data_completeness`/`risk_level`/`auto_execution_eligible`）；非 AI 类接口为 null；`auto_execution_eligible=false` 时前端须暂停自动动作转人工 |

---

## 三、错误码约定

| code | HTTP 状态 | 含义 |
|------|:---:|------|
| 0 | 200 | 成功 |
| 40001 | 400 | 入参校验失败（InvalidInputError） |
| 40002 | 400 | 模型未就绪（ModelNotReadyError） |
| 40003 | 400 | NL2SQL 生成失败 |
| 40004 | 400 | 图谱为空（GraphEmptyError） |
| 40005 | 400 | 实验数据缺失（ExperimentDataError） |
| 40006 | 400 | 变更被驳回（ChangeRejectedError） |
| 40101 | 401 | 未登录 / token（令牌，登录凭证）失效 |
| 40301 | 403 | 无权限（RBAC 拒绝） |
| 42901 | 429 | 限流（请求过多） |
| 50000 | 500 | 服务器内部错误（返回时带 `error_id` 便于排查） |

错误体示例：
```json
{ "code": 40002, "msg": "defect_cnn 权重未训练，请先运行 train", "data": null, "decision_metrics": null }
```

---

## 四、鉴权（Authentication）

- 方式：**JWT（JSON Web Token，登录凭证令牌）**，无状态。
- 流程：用户登录 → 后端签发 access token（2h 过期）+ refresh token（7d）→ 后续请求带 `Authorization: Bearer <token>` 头。
- 中间件：`api/main.py` 全局校验，除 `/health`、`/auth/login` 外全部要求鉴权。
- 权限：从 JWT 解析 `role`（engineer/manager/admin），RBAC（基于角色的访问控制）控制数据可见范围（如工程师只能看自己产线）。
- **工艺变更审批**要求 `role ∈ {manager, admin}`（工程师只能提交提案，不能确认变更）。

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
→ { "code":0, "msg":"ok", "data": {"status":"up","version":"0.1.0"}, "decision_metrics":null }
```

### 5.2 晶圆缺陷诊断（含根因）
```
POST /defect/diagnose
Content-Type: multipart/form-data
字段: file=晶圆图文件(png/npy)

→ {
  "code":0, "msg":"success",
  "data": {
    "defect_pattern": "Edge-Ring",
    "probabilities": {"Center":0.01,"Edge-Ring":0.87,...},
    "wafer_heatmap": "data:image/png;base64,...",
    "qualification": "fail",
    "candidate_root_causes": [
      {"node":"Equipment:Litho-01","reason":"光刻对准偏移","contribution":0.42,"causality_evidence_level":"KNOWLEDGE_SUPPORTED"}
    ],
    "suggestion": "建议检查 Litho-01 对准系统并复测"
  },
  "decision_metrics": {"model_confidence":0.87,"data_completeness":0.9,"risk_level":"medium","auto_execution_eligible":false}
}
```
依赖：diagnosis Agent（阶段 1 识别 + 合格判定；阶段 2 起由 yield Agent 提供候选根因假设，标注 `causality_evidence_level`）。`/rootcause/analyze` 独立端点已取消，候选根因假设由良率分析与根因定位 Agent 产出。

### 5.3 良率预测与优化
```
POST /yield/predict
{ "line_no":"LINE3", "temperature":320.5, "pressure":3.2, "rf_power":300, "spin_speed":1500 }

→ {
  "code":0, "msg":"success",
  "data": {
    "predicted_yield": 91.3,
    "top_factors":["temperature","pressure"],
    "optimization": {"action":"降温 5°C","expected_gain":1.2}
  },
  "decision_metrics": {"model_confidence":0.78,"data_completeness":0.9,"risk_level":"low","auto_execution_eligible":false}
}
```
依赖：yield Agent（阶段 3）。`optimization` 字段可直接作为工艺改善与受控变更 Agent 的输入。

### 5.4 产线实时监控（含根因）
```
GET /monitor/status?line_no=LINE3
→ { "code":0, "data": { "status":"critical", "anomalies":[{"param":"temperature","value":412.3}], "candidate_root_causes":[...], "suggestion":"..." }, "decision_metrics": {"model_confidence":0.75,"data_completeness":0.9,"risk_level":"high","auto_execution_eligible":false} }

# 实时流（可选 WebSocket）
WS /monitor/stream
→ 服务端主动推: {"param":"temperature","value":412.3,"severity":"critical","candidate_root_cause":"...","ts":"..."}
```
依赖：monitor Agent + Redis（阶段 5）。`/anomaly/status` 已重命名为 `/monitor/status`，候选根因假设由良率分析与根因定位 Agent 产出。

### 5.5 工艺改进落地（Experiment + ChangeEval 合并）  ★ 新增
```
# 5.5.1 生成实验方案（DOE）
POST /improve/design
{ "source":"yield_agent", "optimization":{"action":"降温 5°C"}, "line_no":"LINE3" }
→ { "code":0, "data": { "exp_id":"EXP20260814", "doe_matrix":[...], "status":"designed" } }

# 5.5.2 执行/仿真验证
POST /improve/run
{ "exp_id":"EXP20260814" }
→ { "code":0, "data": { "verdict":"validated", "gain":1.4 }, "decision_metrics": {"model_confidence":0.82,"data_completeness":0.9,"risk_level":"low","auto_execution_eligible":false} }

# 5.5.3 生成变更提案（待人工确认）
POST /improve/propose
{ "exp_id":"EXP20260814" }
→ { "code":0, "data": {
    "proposal_id":"CHG001",
    "expected_gain":1.4,
    "risk_path":"[降温]<-[CAUSES]-[材料收缩]",
    "rollback_plan":"回退至原温度参数",
    "status":"pending_human"   ← 必须人工确认
  } }

# 5.5.4 人工检测确认（manager/admin 权限）
POST /improve/approve
{ "proposal_id":"CHG001", "decision":"approve", "approver":"manager_alice" }
→ { "code":0, "data": { "status":"approved", "next":"execute" } }

# 5.5.5 控制机器变更工艺参数（仅 approve 后可用）
POST /improve/execute
{ "proposal_id":"CHG001" }
→ { "code":0, "data": { "status":"executed", "machine":"MES-LINE3", "before_yield":91.3, "after_yield":92.7 } }
```
依赖：improve Agent（阶段 6）+ 审批工作流服务。**安全红线**：`/improve/execute` 必须在 `/improve/approve`（由审批工作流服务受理，审批结果发布 `approval_granted`/`approval_rejected` 事件）返回 approved 后才能成功，否则返 40006；写参由独立设备执行服务调 EAP/RMS 完成，Agent 不持设备写权限。

### 5.6 产线问答
```
POST /qa
{ "question": "上次变更后 3 号线良率涨了多少？" }

→ {
  "code":0, "msg":"success",
  "data": {
    "answer": "CHG001 变更后 3 号线良率由 91.3% 升至 92.7%，提升 1.4pct。",
    "sources": ["change_log#CHG001","qa_sessions#..."],
    "intent": "improve_query"
  },
  "decision_metrics": {"model_confidence":0.85,"data_completeness":0.9,"risk_level":"low","auto_execution_eligible":false}
}
```
依赖：交互与编排层 `qa` 门面（仅路由+查询，非 Agent）+ nl2sql + rag（阶段 4）。

### 5.7 统一对话入口（推荐前端主用）
```
POST /chat
{ "message": "这张晶圆图有什么问题？", "session_id":"sess_abc" }
→ orchestrator 自动识别意图 → 路由到对应业务 Agent 或 `qa` 门面 → 返回同 §二 结构
```
> `/chat` 是前端统一入口，内部按 intent 分发到 5.2~5.5 业务 Agent（检测/良率/监控/改善）+ 5.8 流转（trace）+ `qa` 门面（仅路由+查询，非 Agent）；也可直接调具体 endpoint 做精细控制。

### 5.8 生产流转与追溯（trace Agent）  ★ 补齐第五个 Agent 接口
```
# 5.8.1 批次冻结/解冻执行（接收质量请求后执行，判断与执行分离）
POST /trace/hold
{ "lot_id":"LOT-77", "reason":"defect_density_over_threshold", "object_type":"LOT", "object_id":"LOT-77" }
→ { "code":0, "data": { "event":"lot_hold_applied", "status":"frozen" } }

POST /trace/release
{ "lot_id":"LOT-77", "approval_status":"approved", "object_type":"LOT", "object_id":"LOT-77" }
→ { "code":0, "data": { "event":"lot_released", "status":"released" } }

# 5.8.2 出货追溯报告
POST /trace/report
{ "lot_id":"LOT-77", "object_type":"LOT", "object_id":"LOT-77" }
→ { "code":0, "data": { "trace_report": {"source":"...","steps":[...],"destination":"..."} } }
```
依赖：trace Agent（阶段 4 起）。所有请求均携带 `object_type`+`object_id`（通用对象标识，见 Agent设计.md §4.1）；冻结/解冻为**执行**动作，判定与请求由检测 Agent 发布，审批由审批工作流服务发布 `approval_granted` 后执行。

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

> 以上接口契约已与当前代码骨架对齐。生产部署前仍需将进程内事件总线替换为 Redis Stream/Kafka，将 StateStore/审批台账接入 MySQL，并通过独立设备执行服务对接 EAP/RMS。
