# Agent 设计文档（Agent Design）

> 项目：智能芯片良率分析与异常诊断平台
> 仓库：https://github.com/dxc123Rain/SCYM
> 配套：架构设计.md、模块设计.md、RAG设计.md、API接口设计.md
> 读者：后端开发、算法工程师

---

## 一、概述

**Agent（智能助手程序）** = 封装某类业务能力、对外暴露统一接口的"专家"。本平台有 **5 个 Agent**，分别解决一类良率问题。所有 Agent 继承同一基类，保证输出格式一致、可被 `orchestrator`（编排器）统一调度。

> 统一哲学：**每个结论都必须带置信度（confidence，0~1 的可靠度分数）**，前端必须展示，绝不只丢一个裸结果。

---

## 二、Agent 基类接口

所有 Agent 实现 `BaseAgent`，核心方法：

```python
class BaseAgent(ABC):
    name: str                 # Agent 名，如 "defect_detection"
    intent: str               # 绑定的意图标签，如 "defect"
    supported_confidence: bool = True

    @abstractmethod
    def run(self, input: AgentInput) -> AgentOutput:
        """统一入口：输入→输出(含置信度)"""
        ...

class AgentInput(BaseModel):
    payload: dict             # 业务入参(晶圆图/参数/问题)
    context: dict | None      # 三层记忆上下文(可选)
    user_id: int | None

class AgentOutput(BaseModel):
    result: Any               # 业务结果
    confidence: float         # 0~1
    evidence: list[str]       # 证据链(来源/路径)
    explanation: str          # 人话解释(给工程师看)
    agent: str                # 哪个 Agent 出的
```

`run()` 内部约定：
1. 校验入参 → 失败抛 `InvalidInputError`
2. 调依赖模块（模型/图谱/RAG）→ 出原始结果
3. 调 `confidence_scorer` 算置信度
4. 组装 `AgentOutput` 返回（**绝不**裸返回）

---

## 三、五大 Agent 详细设计

### 3.1 defect_detection（缺陷识别）

| 项 | 内容 |
|----|------|
| 意图 | `defect` |
| 输入 | 晶圆图（numpy 数组 / 上传文件）→ `wafer_loader` + `wafer_preprocess` |
| 处理链 | 预处理 → `defect_cnn.infer()`（9 类概率）→ 取 top1 |
| 输出 | 缺陷模式(Center/Local/Edge-Ring/.../None) + 置信度 + 晶圆热力图 |
| 置信度算法 | CNN 的 top1 softmax 概率 × 图质量分(清晰度/覆盖度) |
| 失败处理 | 图尺寸异常→`InvalidInputError`；模型未加载→`ModelNotReadyError` 提示先训练 |
| 依赖 | L1 data_ingestion, L4 defect_cnn, L0 confidence |

> 阶段 1 即落地，数据用 WM-811K 或合成图（无 GPU 时用合成小数据跑通）。

### 3.2 yield_prediction（良率预测）

| 项 | 内容 |
|----|------|
| 意图 | `yield` |
| 输入 | 工艺参数（温度/压力/功率/转速等）→ `param_loader` + `param_preprocess` |
| 处理链 | 标准化 → `yield_regressor.infer()` → 良率% |
| 输出 | 预测良率% + 置信度 + 关键影响参数排序 |
| 置信度算法 | 模型预测方差 + 输入参数完整度（缺失越多分越低） |
| 失败处理 | 必填参数缺失→`InvalidInputError` |
| 依赖 | L1, L4 yield_regressor, L0 confidence |
| 阶段 | 阶段 3 |

### 3.3 anomaly_monitoring（异常监测）

| 项 | 内容 |
|----|------|
| 意图 | `anomaly` |
| 输入 | 实时参数流（订阅 Redis `rt:param:*`） |
| 处理链 | `anomaly_detector.infer()` → 与阈值比对 → 超阈值报警 |
| 输出 | 正常 / 报警 + 异常参数列表 + 严重级别 |
| 置信度算法 | 偏离度（距阈值多少倍）+ 检测器自身分数 |
| 失败处理 | Redis 断连→降级为"监测不可用"提示 |
| 依赖 | L0 redis, L4 anomaly_detector, alerts |
| 阶段 | 阶段 5 |

### 3.4 root_cause（根因分析）

| 项 | 内容 |
|----|------|
| 意图 | `rootcause` |
| 输入 | 缺陷结果（来自 defect_detection 或指定 defect_id） |
| 处理链 | 查 `knowledge_graph` CAUSES 路径 → GraphRAG 补文档 → 排序根因 |
| 输出 | 根因排序(设备/材料/工序) + 证据链(path) + 置信度 |
| 置信度算法 | 图谱路径强度 × 文档支撑度（图谱权重更高） |
| 失败处理 | 图谱为空→提示"请先建初始因果图谱" |
| 依赖 | L2 knowledge_graph, RAG(GraphRAG), L0 confidence |
| 阶段 | 阶段 2 |

### 3.5 production_qa（产线问答）

| 项 | 内容 |
|----|------|
| 意图 | `qa` |
| 输入 | 自然语言问题（如"上周 3 号线良率"） |
| 处理链 | `intent_detector`(已是qa) → `nl2sql` 查 MySQL / `rag` 检索文档 → 汇总 |
| 输出 | 自然语言答案 + 数据来源 + 置信度 |
| 置信度算法 | 检索相关性 × 数据完整度 |
| 失败处理 | 意图识别失败→转闲聊/提示重写；SQL 生成失败→`NL2SQLError` |
| 依赖 | L5 nl2api, L2 vector_store/rag/memory, L0 confidence |
| 阶段 | 阶段 4 |

---

## 四、编排层（Orchestration）

负责"听懂人话 → 分给对的 Agent → 汇总"。

### 4.1 intent_detector（意图识别）
- 输入：自然语言
- 输出：意图标签 ∈ {defect, yield, anomaly, rootcause, qa, chat}
- 实现：规则（关键词）+ 可选小模型分类
- 对应 `nl2api/intent_detector.py`

### 4.2 nl2sql（自然语言转 SQL）
- 输入：自然语言查询（如"上周 3 号线良率"）
- 输出：SQL 语句 → 查 MySQL
- 实现：模板匹配 + LLM（大语言模型）生成，白名单防注入（只允许 SELECT，禁止 DROP/DELETE）
- 对应 `nl2api/nl2sql.py`

### 4.3 router（路由）
- 输入：意图 + 原始请求
- 处理：`agent = registry[意图]` → `output = agent.run(input)` → 包装返回
- 对应 `orchestrator/router.py`
- **关键**：router 是唯一知会所有 Agent 的地方，新增 Agent 只需注册，不改主流程（开闭原则）。

---

## 五、跨 Agent 协作

| 场景 | 协作方式 |
|------|---------|
| 缺陷 → 根因 | `defect_detection` 出缺陷后，前端可一键调 `root_cause` 传入 defect_id |
| 根因 → 问答 | `root_cause` 结论写入长期记忆，后续 `production_qa` 可引用 |
| 问答 → 实时 | `production_qa` 触发查实时参数时，可唤起 `anomaly_monitoring` 状态 |

> 协作通过**共享数据（MySQL/Neo4j/Redis）+ orchestrator 串联**，Agent 之间**不直接 import 对方**（解耦）。

---

## 六、置信度体系落地

`confidence_scorer.py` 统一实现，输入"证据强度"→输出 0~1：
```
confidence = w1*model_score + w2*data_completeness + w3*graph_evidence
```
- 各 Agent 只负责收集证据分，打分交给 scorer，避免各算各的。
- 前端必须展示 `confidence` 与 `evidence`，低分(如<0.6)显式提示"建议人工复核"。

---

## 七、错误处理约定

| 异常 | 含义 | 处理 |
|------|------|------|
| `InvalidInputError` | 入参不合法 | 返回 400 + 明确字段错误 |
| `ModelNotReadyError` | 模型权重未训练 | 提示先跑 train |
| `NL2SQLError` | 自然语言转 SQL 失败 | 提示换说法 |
| `GraphEmptyError` | 图谱无数据 | 提示先建图谱 |
| 兜底 | 未知错误 | 记日志 + 返回 500 + 错误 ID |

所有异常经 `common/exceptions.py` 统一捕获，`api/` 层转 `ApiResponse` 错误体。

---

> 下接：`API接口设计.md`（五大 Agent 如何通过 endpoint 对外暴露）、`架构设计.md`。
