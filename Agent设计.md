# Agent 设计文档（Agent Design）

> 项目：智能芯片良率分析与异常诊断平台
> 仓库：https://github.com/dxc123Rain/SCYM
> 配套：架构设计.md、模块设计.md、RAG设计.md、API接口设计.md
> 读者：后端开发、算法工程师

---

## 一、概述

**Agent（智能助手程序，Agent）** = 封装某条"端到端业务流"、对外暴露统一接口的"专家"。本平台有 **5 个业务 Agent** + 1 个**交互与编排层（统一自然语言入口）**；5 个业务 Agent 各吃掉一条完整的业务闭环，业务之间完全不重叠，问答入口不持有生产决策权。

### 设计原则

1. **每个 Agent 处理完全不同的业务**，不再是"按功能点切的并列功能 Agent"。
2. **根因分析（root cause）降级为被复用的内部能力**（基于 `knowledge_graph` 因果图谱查询），不再单独成 Agent；主要由**良率分析与根因定位 Agent** 产出跨环节根因候选，**检测测试与质量处置**、**制程与设备健康监控**通过订阅已发布事件或查询已落库事实使用其结论，避免重复建设。
3. **工艺改善与受控变更 Agent** 合并了原计划的"工程实验方案 Agent（Experiment）"与"工艺变更影响评估 Agent（ChangeEval）"，形成完整闭环：实验室出更优工艺 → 人工检测确认 → 审批工作流批准 → 独立设备执行服务调用设备自动化系统（EAP，Equipment Automation Program，管设备自动化的程序）/配方管理系统（RMS，Recipe Management System，管工艺配方版本的系统）变更参数 → 良率提升。

> 统一哲学：**每个结论都必须带四项决策依据**——`model_confidence`（模型置信度，0~1）、`data_completeness`（数据完整度）、`risk_level`（风险等级：low / medium / high）、`auto_execution_eligible`（指标上是否适合自动化）；凡涉及人工审批的动作还必须带 `approval_status`（not_required / pending / approved / rejected），未获批准不得执行；前端必须展示这些字段，绝不只丢一个裸结果。

---

## 一、生产流程全栈 AI 覆盖与角色映射

### 1. AI 全覆盖总述
本平台的 5 个端到端业务 Agent（智能体，Agent，能自主干一类活的 AI 程序）不是孤立工具，而是**合力覆盖从"晶圆入线"到"成品出货"的整条芯片生产流**；另有 1 个**交互与编排层**作为统一自然语言入口，负责听懂人话并路由到下游业务 Agent。每个业务 Agent 守住产线的一个核心环节，彼此通过共享数据库（MySQL / Milvus / Neo4j / Redis）+ orchestrator（编排器，负责把请求分给对的 Agent）串联，实现**全过程监测、异常自动流转、决策自动闭环**——即"AI 在芯片生产流程的全部监测和流转"。

### 2. 芯片生产主流程 × Agent 覆盖图（文字版，真实工序）

| 生产阶段 | 典型工序 | 介入的 Agent | 在该阶段做什么 |
|---------|---------|-------------|---------------|
| ① 来料 / 入线 | 晶圆来料检验、批次建档 | 生产流转与追溯 Agent + 检测测试与质量处置 Agent | 流转追溯 Agent：来料登记、批次建档；检测测试与质量处置 Agent：首件 / 抽检晶圆图 → 认缺陷 → 合格判定 |
| ② 前道制程 | 光刻 → 刻蚀 → 沉积（CVD/PVD，化学/物理气相沉积）→ 离子注入 → CMP（化学机械抛光，Chemical Mechanical Planarization）→ 金属化 | 制程与设备健康监控 Agent | 实时盯设备参数 → 工艺稳定性判断 → 异常报警 → 预测性维护建议 |
| ③ 制程中良率 | 每道工序后的 inline（在线）量测 | 良率分析与根因定位 Agent | 跨工序 / 设备 / 缺陷 / 测试数据 → 分析良率损失 → 输出候选根因假设及贡献度 |
| ④ 工程改善 | 发现更优工艺参数组合 | 工艺改善与受控变更 Agent | DOE（实验设计，Design of Experiments）实验 → 风险评估 → 审批流程 → 小批上线 → 回退方案 → 收益验证 |
| ⑤ 晶圆测试 | CP（Chip Probing，晶圆测试） | 良率分析与根因定位 Agent + 检测测试与质量处置 Agent | 良率分析与根因定位：测试良率损失分解；检测测试与质量处置：晶圆测试 / 终测失效图诊断、合格判定 |
| ⑥ 后道封装 | 切割、封装、FT（Final Test，终测） | 制程与设备健康监控 Agent（封装段参数） | 封装段参数异常监测 |
| ⑦ 出货 / 复盘 | 批次出货、质量复盘 | 生产流转与追溯 Agent + 交互与编排层（问答入口） | 流转追溯 Agent：出货追溯报告；问答入口：一句话查任意批次 / 产线历史、根因、良率趋势（路由到下游业务 Agent 取数） |

> **覆盖说明**：①~⑦ 七个环节在当前设计范围内均有业务 Agent 负责，形成“设计层覆盖”；是否达到现场全覆盖，还需要完成数据接入、接口联调和验收。**检测测试与质量处置**守"看图认缺陷 / 量测 / 测试合格判定"环节，**制程与设备健康监控**守"设备参数 / 工艺稳定性"环节，**良率分析与根因定位**守"良率损失根因"环节，**工艺改善与受控变更**守"受控变更闭环"环节，**生产流转与追溯**守"来料登记 / 在制品跟踪 / 出货追溯"环节；**交互与编排层**作为统一自然语言入口，把人的提问路由到上述业务 Agent 并汇总结果，自身不持有生产决策权。

### 2. 覆盖范围补全（缺失环节）

> 在 §2 主流程覆盖图之外，以下环节此前被遗漏，现补齐并明确归属与数据流，形成从"原材料入厂"到"客诉闭环"的设计范围覆盖；现场是否无盲区仍以数据接入和验收结果为准。

| 新增环节 | 负责 Agent | 数据来源 | 触发时机 | 输出动作 |
|---------|-----------|---------|---------|---------|
| 原材料 / 化学品 / 气体 / 掩模版来料检验 | 生产流转与追溯 Agent（来料登记、批次建档、冻结执行）+ 检测测试与质量处置 Agent（合格 / 不合格判定） | 供应商 COA（Certificate of Analysis，分析证书，供应商给的物料合格证明）、来料检验记录、MES 物料批次 | 物料到厂入库前（来料检验工位） | 来料登记入账（流转 Agent）→ 检测测试与质量处置 Agent 做合格 / 不合格判定，不合格则发布 `quality_hold_requested`；生产流转与追溯 Agent 接收该事件后**执行冻结**并发布 `lot_hold_applied`（判断与执行分离：判定归检测 Agent，冻结执行归流转 Agent，联动检测 Agent 复检） |
| 在制品调度与瓶颈分析 | 生产流转与追溯 Agent | WIP（在制品，Work In Process，正在生产线上、尚未完工的货）状态、设备负载、工序节拍、MES 排产工单 | 实时 / 班次级（定时或事件触发） | 调度建议、瓶颈工序预警、产能优化建议 |
| 设备预测性维护与腔体匹配 | 制程与设备健康监控 Agent | 设备传感器、保养记录、历史故障库、腔体（chamber，反应腔）参数 | 实时监测识别劣化趋势时 / 定期 | 预测性维护建议、腔体匹配建议（哪台设备 / 腔体更适合某工艺） |
| 封装外观、焊线、贴片、X 光、声学扫描 | 检测测试与质量处置 Agent | AOI（自动光学检测，Automated Optical Inspection）图像、X 光图像、声学扫描（C-SAM，C-mode Scanning Acoustic Microscopy，超声扫描显微镜）结果、焊线 / 贴片检测数据 | 封装段各检测工位完成后 | 缺陷识别、合格 / 不合格判定、发布 `quality_hold_requested`（由流转 Agent 执行冻结） |
| 终测分档、电性失效、可靠性试验 | 检测测试与质量处置 Agent（或与良率分析协作） | FT（终测，Final Test，终测）结果、分档（binning，按性能把芯片分成不同档位）数据、电性失效日志、可靠性试验（如 HTOL 高温工作寿命、TC 温度循环）结果 | FT 完成后 / 可靠性试验结束后 | 分档判定、失效模式识别、合格判定、发布 `quality_hold_requested`（由流转 Agent 执行冻结）；可靠性数据回流良率分析与根因定位做根因更新 |
| 客户投诉与失效分析 | 良率分析与根因定位 Agent（作为输入） | 客诉单（8D 报告、RMA 退回品）、现场失效数据、回溯的批次生产记录 | 收到客户投诉 / 退货时 | 作为良率分析与根因定位 Agent 的输入，关联历史根因候选、更新贡献度、产出闭环改善建议 |

### 3. 角色对应关系（各角色常用 Agent，可多选）

> **主要决策批准人**（按具体决策类型确定）：一个 Agent 可以涉及多种决策，也可以被多个角色查看；但**每一种具体决策类型都有且只有一个最终批准角色**（见下方决策类型→唯一批准人矩阵）。
> - 生产流转与追溯 Agent → 生产管理人员（主要决策批准人）
> - 检测测试与质量处置 Agent → 检测工程师 / 质量工程师（按决策类型区分，见矩阵）
> - 制程与设备健康监控 Agent → 设备工程师 / 产线操作员（按决策类型区分，见矩阵）
> - 良率分析与根因定位 Agent → 良率工程师 / 工艺工程师（按决策类型区分，见矩阵）
> - 工艺改善与受控变更 Agent → 工艺负责人 / 变更审批人（按决策类型区分，见矩阵）

| 角色（人员） | 常用 Agent（可多选） | 说明 |
|------------|-------------------|------|
| 生产计划员（Production Planner） | 生产流转与追溯 | 排产、调度、WIP（在制品，Work In Process，正在生产线上、尚未完工的货）跟踪 |
| 物流人员（Logistics） | 生产流转与追溯、交互与编排层（问答入口） | 批次流转、出入库、出货追溯查询 |
| 生产管理人员（Production Manager） | 生产流转与追溯、制程与设备健康监控、交互与编排层（问答入口） | 批次扣留 / 放行决策、全程追溯（**主要决策批准人**） |
| 检测工程师（Test / Inspection Engineer） | 检测测试与质量处置 | 缺陷识别、合格判定、发布质量扣留请求 `quality_hold_requested`（**主要决策批准人**） |
| 质量工程师（QE） | 检测测试与质量处置、工艺改善与受控变更（变更评估） | 缺陷确认、变更风险研判（**主要决策批准人**） |
| 产线操作员（Line Operator） | 制程与设备健康监控 | 实时参数、报警确认（**主要决策批准人**） |
| 设备工程师（Equipment Engineer） | 制程与设备健康监控 | 设备健康、预测性维护（**主要决策批准人**） |
| 良率工程师（Yield Engineer） | 良率分析与根因定位、检测测试与质量处置 | 良率趋势、失效分析（**主要决策批准人**） |
| 工艺工程师（Process Engineer） | 良率分析与根因定位（**主要决策批准人**）、工艺改善与受控变更、制程与设备健康监控 | 工艺优化方向、实验落地 |
| 工艺负责人（Process Owner） | 工艺改善与受控变更 | 实验设计、变更审批（**主要决策批准人**） |
| 变更审批人（Change Approver） | 工艺改善与受控变更 | 受控变更最终批准（**主要决策批准人**） |
| 产线管理者（Line Manager） | 制程与设备健康监控（dashboard，看板）、良率分析与根因定位 | 实时健康度、异常汇总 |
| 企业高管（Executive） | 交互与编排层（问答入口，自然语言报表）、良率分析与根因定位 | 全局良率、改善成效 |

> **设计要点**：每一种具体业务决策都有且只有一个最终批准角色（见下方矩阵）；同一个 Agent 若涉及多种决策，可以对应不同批准角色，但**每种决策的批准人必须唯一**，且多个角色都可查看结果。这样可避免"一个聊天框啥都干"导致的职责混乱；统一由交互与编排层做意图识别（intent，意图，用户想干啥）后路由，用户在问答入口里也能间接调用其余 5 个业务 Agent。

> **决策类型 → 唯一批准角色矩阵（步骤12 明确唯一性）**：下表按"决策类型"维度列示，每一种决策类型有且只有一个最终批准角色（主要决策批准人），确保拍板权唯一、可审计。
>
> | 决策类型（业务动作） | 负责 Agent | 唯一批准角色（主要决策批准人） |
> |------|------|------|
> | 缺陷合格判定 / 发布质量扣留请求 `quality_hold_requested` | 检测测试与质量处置（diagnosis） | 检测工程师 |
> | 质量放行批准 `quality_release_approved` | 审批工作流服务（quality Agent 提交申请）→ 生产流转（trace，执行解冻） | 质量工程师 |
> | 参数漂移 SPC 判定 / 预测性维护建议 | 制程与设备健康监控（monitor） | 设备工程师 |
> | 实时报警确认 | 制程与设备健康监控（monitor） | 产线操作员 |
> | 良率异常候选 / 确认 `yield_anomaly_candidate` → `yield_anomaly_confirmed` | 良率分析（候选）→ 审批工作流服务（确认） | 良率工程师 |
> | 改善效果评估 `effect_evaluated` / `effect_evaluation_approved` | 良率分析（评估）→ 审批工作流服务（批准） | 工艺工程师 |
> | 改善方案起草（技术决策） | 工艺改善与受控变更（improve） | 工艺负责人 |
> | 受控变更最终批准 / 回退申请（`human_approval` / `change_rollback_requested`） | 工艺改善与受控变更（improve，提）→ 审批工作流服务 | 变更审批人 |
> | 批次扣留执行 `lot_hold_applied` / 批次放行执行 `lot_released` | 生产流转与追溯（trace） | 生产管理人员 |
> | 出货单创建 `shipment_created` | 生产流转与追溯（trace） | 物流人员 |
> | 实际出货确认 `shipment_dispatched` | 生产流转与追溯（trace） | 生产管理人员 |
>
> 注：唯一批准人以“决策类型”而不是工序大类为准。审批工作流服务发布 `approval_granted` / `approval_rejected`（见 §四 4.4）；设备执行服务发布已执行事实。一个工序可以包含多个动作，但每个动作必须在本矩阵中单独指定批准角色。

### 4. Agent 之间的协作（基于统一业务事件）

本平台 **废除 Agent 之间的直接函数调用**（不再有"A 直接喂给 B"或"互相 import"的写法）。所有跨 Agent 协作一律通过 **统一业务事件（Unified Business Event）** 完成：一个 Agent 作为**事件发布方（producer，生产者）**把业务动作封装成事件，通过 **Transactional Outbox（事务性发件箱，见 §4.3）** 可靠投递到**消息队列（message queue，在多个程序之间传消息的中间件，如 Redis Stream / Kafka）**；其它关心该事件的 Agent 作为**事件订阅方（consumer，消费者）**收到后各自处理。Outbox 只负责事务内待投递事件的可靠投递；审计、历史查询和安全重放由独立的 `event_log` 负责。

#### 4.1 统一业务事件标准字段（所有事件都必须携带）

> **通用对象标识（必填，所有事件必须带）**：每个事件都必须通过 `object_type` + `object_id` 唯一定位业务主体；其余字段**涉及时必填、否则留空**（空值统一用 `null` 表示），不再强制全填，以兼容来料 / 在制品 / 出货 / 客诉等非晶圆场景。

| 字段 | 含义 | 必填 | 示例 |
|------|------|------|------|
| `object_type` | 业务主体类型（枚举：LOT / WAFER / EQUIPMENT / MATERIAL / SHIPMENT / COMPLAINT，见下表） | **必填** | `LOT` |
| `object_id` | 业务主体标识（与 `object_type` 对应的主键：lot 号 / wafer 号 / 设备号 / 物料批号 / 出货批号 / 客诉单号） | **必填** | `LOT20260814-A01` |
| `schema_version` | 事件结构版本（防止生产者和消费者字段理解不一致） | **必填** | `v1` |
| `producer` | 事件发布组件（哪个 Agent / 服务产生了事件） | **必填** | `yield-agent` |
| `causation_id` | 触发本事件的上游事件编号 | 可选 | `evt-previous-001` |
| `actor_id` | 实际操作或批准人的用户编号；自动事件为空 | 可选 | `user-1024` |
| `source_system` | 原始数据或动作来源系统 | **必填** | `MES` |
| `lot_id` | 批次号（lot，一批晶圆/产品的编号；主体为 LOT 或归属某 LOT 时填） | 可选 | `LOT20260814-A01` |
| `wafer_id` | 晶圆编号（wafer，硅片编号；涉及时填） | 可选 | `W12` |
| `unit_id` | 单颗芯片或封装单元编号（终测 / 封装场景涉及时填） | 可选 | `UNIT-0007` |
| `equipment_id` | 设备编号（跑这道工序的机器；涉及时填） | 可选 | `EQP-ETCH-03` |
| `chamber_id` | 腔体编号（chamber，设备里的反应腔；涉及时填） | 可选 | `CH-02` |
| `process_step` | 工序步骤（当前走到哪一步；涉及时填） | 可选 | `LITHO_02` |
| `recipe_version` | 配方版本（recipe，工艺配方文件的版本；涉及配方变更时填） | 可选 | `REC-v3.2.1` |
| `event_time` | 事件发生的 UTC 时间（ISO-8601） | 必填 | `2026-08-14T04:10:22Z` |
| `trace_id` | 追踪号（trace，一串把一次完整业务流串起来的唯一 ID，用于全链路排查） | 必填 | `tr-9f3a-...` |

> 此外每个事件还自带 `event_id`（全局唯一，用于幂等去重）和 `event_type`（事件类型，见下表）。
> **`object_type` 枚举说明**：`LOT`=批次、`WAFER`=晶圆、`EQUIPMENT`=设备/腔体、`MATERIAL`=来料/物料批次、`SHIPMENT`=出货批次、`COMPLAINT`=客户投诉单。任何事件至少通过 `object_type`+`object_id` 即可定位业务主体，与其余可选字段是否填写无关。

#### 4.2 核心业务事件类型

| 事件类型（event_type） | 发布方 Agent | 订阅方 Agent | 触发时机 | 业务含义 |
|------------------------|-------------|-------------|----------|----------|
| `lot_created`（批次创建） | 生产流转与追溯 | 检测测试与质量处置、制程与设备健康监控、良率分析与根因定位 | MES 新建批次入线时 | 新批次建档，下游 Agent 开始按批次关联数据 |
| `equipment_anomaly`（设备异常） | 制程与设备健康监控 | 良率分析与根因定位、工艺改善与受控变更 | 设备参数超阈值 / 稳定性破防 | 报警并触发根因分析、变更评估 |
| `quality_hold_requested`（质量扣留请求） | 检测测试与质量处置（**仅质量判定**） | 生产流转与追溯、交互与编排层 | 合格判定不通过 / 风险批次 | 质量侧提出扣留请求——**判断与执行分离**：只请求，不冻结批次 |
| `lot_hold_applied`（批次扣留已执行） | 生产流转与追溯（**执行冻结**） | 检测测试与质量处置、交互与编排层 | 收到 `quality_hold_requested` 后冻结批次 | 批次被挂起、禁止流向下游（状态写入 `batch` 表） |
| `quality_release_requested`（质量放行申请） | 检测测试与质量处置（提出申请） | 审批工作流服务 | 质量判定符合放行条件 | 提交质量放行申请，不代表已经批准 |
| `quality_release_approved`（质量放行批准） | 审批工作流服务（质量工程师批准） | 生产流转与追溯、交互与编排层 | 质量工程师在授权界面确认 | 质量侧批准放行请求——**判断、批准与执行分离** |
| `lot_released`（批次已放行） | 生产流转与追溯（**执行解冻**） | 检测测试与质量处置、交互与编排层 | 收到 `quality_release_approved` 后解冻批次 | 批次恢复流转（状态更新 `batch` 表） |
| `inspection_done`（检测完成） | 检测测试与质量处置 | 良率分析与根因定位、制程与设备健康监控 | 缺陷图/量测/CP-FT 判定结束 | 检测结果可参与良率损失分析 |
| `yield_anomaly_candidate`（良率异常候选） | 良率分析与根因定位 | 审批工作流服务、交互与编排层 | 发现良率异常并形成候选根因 | 提供候选，不代表人工确认 |
| `yield_anomaly_confirmed`（良率异常确认） | 审批工作流服务（良率工程师批准） | 工艺改善与受控变更、制程与设备健康监控 | 良率工程师在授权界面确认 | 人工确认存在良率损失，启动改善流程 |
| `improvement_proposed`（改善方案提出） | 工艺改善与受控变更 | 生产流转与追溯（排小批）、制程与设备健康监控 | DOE 验证通过、生成变更提案 | 方案待审批，准备小批上线 |
| `human_approval`（人工审批动作） | 审批工作流服务（审批 UI 后端，归编排层；**不是智能问答入口**） | 工艺改善与受控变更 | 责任人在授权界面点"确认/驳回" | 由审批工作流服务统一受理，并据此发布 `approval_granted` / `approval_rejected`（见下两行）；智能问答入口不参与审批事件发布 |
| `approval_granted`（审批通过） | 审批工作流服务（审批 UI 后端，归编排层） | 工艺改善与受控变更（及关联 Agent） | 责任人在授权 UI 点"确认" | 审批通过，驱动工艺改善状态机 `PROPOSED → APPROVED`（见 §四 4.4），允许进入小批写参 |
| `approval_rejected`（审批驳回） | 审批工作流服务（审批 UI 后端，归编排层） | 工艺改善与受控变更 | 责任人在授权 UI 点"驳回" | 未执行的变更进入 `REJECTED`，可重新起草回到 `PROPOSED`；不直接进入 `ROLLED_BACK` |
| `pilot_run_started`（小批上线） | 工艺改善与受控变更 | 制程与设备健康监控、良率分析与根因定位 | 审批通过、小批量试产启动 | 新参数进产线，进入观察期 |
| `effect_evaluated`（效果评估结果） | 良率分析与根因定位 | 审批工作流服务、工艺改善与受控变更 | 小批良率对比完成 | 产出 `result: passed \| failed`，仅是评估结果 |
| `effect_evaluation_approved`（效果评估批准） | 审批工作流服务（工艺工程师批准） | 工艺改善与受控变更 | 工艺工程师确认评估结果 | 批准正式发布或回退 |
| `recipe_released`（正式发布事实） | 设备执行服务（执行成功后） | 制程与设备健康监控、生产流转与追溯、交互与编排层 | 收到批准且新配方实际全量生效 | 记录新配方已经生效，不是 Agent 的预测结论 |
| `change_rollback_requested`（变更回退申请） | 工艺改善与受控变更 | 审批工作流服务 | 效果评估失败，需要回退 | 提交回退申请，不代表已经执行 |
| `change_rolled_back`（变更回退事实） | 设备执行服务（回退成功后） | 制程与设备健康监控、生产流转与追溯、交互与编排层 | 收到回退批准且已恢复上一已批准版本 | 记录回退已经完成；回退原因 / 批准人 / 原版本→目标版本 / 执行结果 / 回退后设备状态与良率恢复情况必须落库 |
| `change_execution_failed`（变更执行失败） | 设备执行服务 | 工艺改善与受控变更、制程与设备健康监控、交互与编排层 | 设备接口不可用、互锁失败或写参失败 | 保持现状、记录失败原因并转人工，不伪装成 `equipment_anomaly` |
| `material_received`（物料收到） | 生产流转与追溯 | 检测测试与质量处置 | 原材料 / 物料批次到厂登记 | 来料登记入账（`object_type=MATERIAL`），不代表检验合格 |
| `material_inspection_completed`（来料检验完成） | 检测测试与质量处置 | 生产流转与追溯、良率分析与根因定位 | 来料检验完成 | 发布合格结果或 `quality_hold_requested`，触发质量复检与良率基线更新 |
| `lot_move_started`（批次进入下一工序） | 生产流转与追溯 | 制程与设备健康监控、良率分析与根因定位 | 批次开始下一工序加工 | WIP（在制品）流转，设备开始加工，进入监控 / 量测窗口（`object_type=LOT`） |
| `lot_move_completed`（批次完成当前工序） | 生产流转与追溯 | 良率分析与根因定位、制程与设备健康监控 | 当前工序加工完成 | 工序产出，可触发量测 / 良率统计与稳定性判断（`object_type=LOT`） |
| `final_test_completed`（终测完成） | 检测测试与质量处置 | 良率分析与根因定位、生产流转与追溯 | FT（Final Test，终测）分档与电性失效判定完成 | 终测结果可参与良率损失分解与出货决策（`object_type=LOT`） |
| `shipment_created`（出货批次创建） | 生产流转与追溯 | 交互与编排层 | 成品批次建立出货单 | 建立出货追溯记录，不代表已经发运（`object_type=SHIPMENT`） |
| `shipment_dispatched`（出货已发运） | 生产流转与追溯 | 交互与编排层 | 物流确认实际发运 | 关闭该批次在制状态并记录发运事实（`object_type=SHIPMENT`） |
| `customer_complaint_received`（客户投诉反馈） | 客诉接入服务 / 交互与编排层 | 良率分析与根因定位 | 收到客户投诉 / RMA 退回 | 客诉回流，关联历史根因候选、更新贡献度、触发闭环改善（`object_type=COMPLAINT`）；问答入口只查询，不发布该事件 |
| `incident_closed`（异常事件关闭） | 异常处理服务 / 编排层（在最终验证通过且人工确认后） | 全部业务 Agent、交互与编排层 | 异常五阶段（发现→诊断→处置→验证→关闭）均完成、最终验证通过且人工确认 | 整条异常事件关闭，释放跟踪资源、归档全过程（`object_type` 沿用原业务主体类型） |

> 上述事件与 §4.2 前述事件共同构成**覆盖来料（`material_received` / `material_inspection_completed`）→ 在制品（`lot_move_started` / `lot_move_completed`）→ 检测 / 良率（`inspection_done` / `final_test_completed` / `yield_anomaly_candidate` → `yield_anomaly_confirmed`）→ 变更（`improvement_proposed` … `change_rolled_back`）→ 出货（`shipment_created` → `shipment_dispatched`）→ 客诉（`customer_complaint_received`）** 的设计生命周期事件闭环。每个事件均须携带 `object_type`+`object_id`（见 §4.1）。

#### 4.3 发布-订阅与消息队列

- **传输层**：采用消息队列（Redis Stream 轻量起步 / Kafka 生产级扩展）作为事件总线（event bus，所有事件流经的中枢）。每个 Agent 启动时向队列**订阅（subscribe）**自己关心的 `event_type`，同时作为**发布方**把本 Agent 产出的业务动作发出去。
- **解耦（decoupling，把互相依赖的两块拆开）**：Agent 之间**互不知道对方存在**，只认"事件类型"。例如良率分析只发 `yield_anomaly_candidate`，审批工作流服务确认后才发 `yield_anomaly_confirmed`，至于工艺改善 Agent 要不要听、怎么听，由订阅关系决定，不在代码里写死调用。
- **共享事件存储（Transactional Outbox，事务性发件箱模式）**：业务数据（如批次状态变更）与**待发送事件在同一个数据库事务中**写入 `outbox` 表（含全部标准字段 + payload + `status=pending`）。**不再采用"先写业务库再发队列"或"同时写库和队列"的双写方式**。独立的**投递程序（relay，中转器）**持续轮询 `outbox` 表，把 `status=pending` 的事件发到消息队列，收到 MQ 的 ack（确认收到）后把该行 `status` 更新为 `sent`，确保**最终可靠投递**。Outbox 只负责可靠投递，不承担长期审计和任意重放。
- **不可变事件日志（event log，已经发生过的事实记录）**：投递成功的事件另写入只追加的 `event_log` 表，供审计和查询；重放必须先标记为 dry-run（只演练不产生外部副作用）或使用新的重放编号，禁止直接重放设备写参等有副作用的事件。

#### 4.4 幂等性（Idempotency）与重试机制

- **幂等性**：同一条事件被投递/处理多次，结果必须一致（不能因为重复收到 `lot_hold_applied` 就冻结批次两次）。做法：消费端先以 `event_id`（或 `trace_id + event_type + 业务主键`）查幂等表（idempotency table，记录已处理 event_id 的表），**已处理则直接 ack（确认收到）跳过**；未处理才执行并写回幂等表。
- **重试（retry，失败后自动再试）**：消费抛异常时，消息队列按**指数退避（exponential backoff，每次等待时间翻倍，如 1s→2s→4s）**自动重投，最多 `max_retries=5` 次。
- **死信队列（DLQ，Dead Letter Queue，放永远处理不了的消息的单独队列）**：超过最大重试仍失败的事件，转入 DLQ 并告警，由人工在运维界面介入，不阻塞主流程。
- **顺序与丢失（与 Outbox 协同）**：关键事件（如 `recipe_released`、`change_rolled_back`）要求**至少一次投递（at-least-once，保证不丢，可能重复，靠幂等兜底）**；非关键观测指标才可使用**至多一次（at-most-once）**。**幂等消费策略（idempotent consumption，幂等消费，同样事件处理多次结果一致）**：因 Outbox 保证至少一次投递，消费端必须幂等——以 `event_id`（或 `trace_id + event_type + 业务主键`）查幂等表；对外部设备写参，还必须以 `command_id` 在设备执行服务内再次幂等，防止“设备已写成功但服务落库前崩溃”导致重试再次写参。

> 交互与编排层（问答入口）仍通过 nl2sql（自然语言转 SQL）+ rag（检索增强生成，Retrieval-Augmented Generation，先查资料再回答）+ memory（三层记忆）检索 `events` 表与业务表，统一作答——问答本身不发布生产事件，只订阅/查询。

---

## 二、Agent 基类接口

所有 Agent 实现 `BaseAgent`，以**事件驱动（event-driven）**为核心：Agent 平时订阅自己关心的 `event_type`，事件到达时由 `on_event(event)` 触发处理；`run()` 不再是唯一的"同步调用入口"，而是 `on_event` 内部针对具体事件调用的**单元工作方法（unit-of-work）**。这样支持异步、长时流程（如工艺改善"提案→审批→小批→验证"可跨多天推进），且流程状态可追踪。

```python
class BaseAgent(ABC):
    name: str                 # Agent 名，如 "diagnosis"
    intent: str               # 绑定的意图标签，如 "defect"
    supported_decision_metrics: bool = True   # 是否输出四项决策指标
    # 状态必须按 change_id / incident_id / object_id 保存，不能是 Agent 全局共享状态
    state_store: StateStore              # 按业务实例读取和保存状态

    @abstractmethod
    def on_event(self, event: BusinessEvent) -> None:
        """事件驱动入口：收到订阅的事件后统一分发到对应处理逻辑（不再仅依赖同步 run()）。"""
        ...

    @abstractmethod
    def run(self, input: AgentInput) -> AgentOutput:
        """单元工作方法：被 on_event 在合适的事件分支中调用，输入→输出(含四项决策指标)。"""
        ...

class AgentInput(BaseModel):
    payload: dict             # 业务入参(晶圆图/参数/问题/方案)
    context: dict | None      # 三层记忆上下文(可选)
    user_id: int | None

class AgentOutput(BaseModel):
    result: Any               # 业务结果
    model_confidence: float    # 模型置信度 0~1
    data_completeness: float   # 数据完整度 0~1
    risk_level: str            # 风险等级 low/medium/high
    auto_execution_eligible: bool  # 指标上是否适合自动化；最终还要检查 approval_status
    approval_status: str          # not_required / pending / approved / rejected
    evidence: list[str]       # 证据链(来源/路径)
    explanation: str          # 人话解释(给工程师看)
    agent: str                # 哪个 Agent 出的
```

`on_event(event)` 通用分发骨架（伪代码）：
```python
def on_event(self, event):
    # 1. 按 event_type 路由到对应处理器
    handler = self.handlers.get(event.event_type)
    if not handler: return          # 不关心该事件，忽略
    # 2. 校验事件（object_type/object_id 必填、签名、幂等）
    # 3. 推进本 Agent 的 state（如有状态机）
    # 4. 必要时调用 run() 完成具体单元工作，组装 AgentOutput 并发布下游事件
```

`run()` 内部约定（作为单元工作方法）：
1. 校验入参 → 失败抛 `InvalidInputError`
2. 调依赖模块（模型/图谱/RAG）→ 出原始结果
3. 调 `decision_scorer` 计算四项决策指标，并读取 `approval_status`（`model_confidence` / `data_completeness` / `risk_level` / `auto_execution_eligible`）
4. 组装 `AgentOutput` 返回（**绝不**裸返回；`auto_execution_eligible=false` 或 `approval_status != approved` 时必须显式标记需人工接管）

> **从同步到事件驱动（对应完善 #5）**：原设计以"同步 `run()` 直接调用"为主；本轮改为**订阅事件 → `on_event` 分发 → 必要时调用 `run()`** 的模式。各 Agent 不再被其他 Agent 直接函数调用（见 §4 废除直接调用），也不假设"一次 `run` 就出最终结果"；长时流程通过 `state_store` 按 `change_id` / `incident_id` / `object_id` 保存状态，跨事件持续推进，不能使用 Agent 全局状态覆盖不同业务实例。

---

## 三、五大业务 Agent 详细设计（端到端业务流）

### 3.1 检测测试与质量处置 Agent（diagnosis）

| 项 | 内容 |
|----|------|
| 意图 | `defect` |
| 唯一业务责任 | 制程量测数据接收、晶圆缺陷图识别、封装检测、晶圆测试（CP）/ 终测（FT）、合格判定，并发布 `quality_hold_requested`（质量扣留请求）/ `quality_release_requested`（质量放行申请） |
| 主要决策批准人 | 检测工程师（Test / Inspection Engineer）、质量工程师（QE） |
| 输入 | 晶圆缺陷图（numpy 数组 / 上传文件）→ `wafer_loader` + `wafer_preprocess`；制程量测数据；封装 / 晶圆测试 / 终测结果文件 |
| 处理链 | 预处理 → `defect_cnn.infer()`（9 类概率）→ 取 top1 缺陷模式 → 结合量测 / 测试数据做**合格判定** → 不合格则发布 **`quality_hold_requested`**（质量扣留请求，由生产流转与追溯 Agent 执行冻结）；合格且需要放行时发布 `quality_release_requested`，由审批工作流服务接收人工批准 |
| 输出 | 缺陷模式(Center/Local/Edge-Ring/.../None) + **四项决策指标**（`model_confidence` / `data_completeness` / `risk_level` / `auto_execution_eligible`）+ **合格 / 不合格判定** + **`quality_hold_requested` / `quality_release_requested` 事件**（如适用）+ 晶圆热力图 |
| 明确不负责 | **不提出设备参数变更**（设备参数调整归制程与设备健康监控 / 工艺改善与受控变更）；完整跨环节根因定位归良率分析与根因定位 Agent |
| 决策指标算法 | `model_confidence`=CNN top1 softmax 概率 × 图质量分(清晰度/覆盖度)；`data_completeness`=量测/测试字段齐全度；`risk_level`=按缺陷严重度定级；`auto_execution_eligible`=综合前三项判定 |
| 失败处理 | 图尺寸异常→`InvalidInputError`；模型未加载→`ModelNotReadyError` 提示先训练；量测数据缺失→判定降级为"待人工复检" |
| 依赖 | L1 data_ingestion, L4 defect_cnn, L0 decision_scorer |
| 阶段 | 阶段 1（识别即可跑）+ 阶段 2（量测 / 测试数据接入后启用合格判定） |

> 本 Agent 是产线的"质量闸门"：只做**检测、判定，并发布 `quality_hold_requested` / `quality_release_requested`**；质量工程师的批准由审批工作流服务发布 `quality_release_approved`，**批次冻结 / 解冻的执行动作由生产流转与追溯 Agent 完成**（判断、批准与执行分离），本 Agent 不碰工艺参数、不做跨环节根因分析，根因候选由良率分析与根因定位 Agent 统一产出。

#### 3.1.1 禁止事项（本 Agent 绝对不能做的操作）
- 禁止自动修改任何设备 / 工艺参数（参数调整归制程与设备健康监控 / 工艺改善与受控变更 Agent）。
- 禁止输出"跨环节完整根因分析报告"——只输出缺陷模式 + 合格判定，完整根因候选归良率分析与根因定位 Agent。
- 禁止在 `auto_execution_eligible=false` 或 `model_confidence` 不足时自动放行批次——只能降级为"待人工复检"。
- 禁止绕过质量扣留请求直接放行不合格批次——须先发布 `quality_hold_requested`，由生产流转与追溯 Agent 执行冻结，不可跳过；质量放行须先发布 `quality_release_requested`，再由审批工作流服务发布 `quality_release_approved`。
- 禁止删除 / 篡改已判定的缺陷记录与扣留指令（审计留痕，仅可追加更正）。

#### 3.1.2 人工接管条件（必须暂停自动动作并通知人工）
- `model_confidence` < 0.7，或图质量分低（模糊 / 覆盖不全）→ 转人工复检，不自动判定；且 `auto_execution_eligible=false` 时必须暂停自动动作并通知人工。
- 量测 / 测试数据缺失导致无法判定 → 降级"待人工复检"并通知检测工程师。
- 缺陷模式为模型低概率未知分布（非 9 类稳定模式）→ 人工确认模式。
- 发布 `quality_hold_requested` 后质量工程师未在时限内确认 → 升级告警至质量工程师 / 生产管理人员。
- 模型未加载（`ModelNotReadyError`）→ 暂停自动判定，通知工程师先训练 / 加载。

### 3.2 制程与设备健康监控 Agent（monitor）

| 项 | 内容 |
|----|------|
| 意图 | `anomaly` |
| 唯一业务责任 | 设备参数监测、工艺稳定性判断（SPC，统计过程控制，Statistical Process Control，用统计方法盯工艺是否稳定）、异常报警、预测性维护建议（predictive maintenance，根据设备状态提前预判何时该保养） |
| 主要决策批准人 | 产线操作员（Line Operator）、设备工程师（Equipment Engineer） |
| 输入 | 实时参数流（订阅 Redis `rt:param:*`）、设备健康 / 保养记录 |
| 处理链 | `anomaly_detector.infer()` → 与阈值 / SPC 控制限比对 → 超限 → **异常报警** + 严重级别 → 基于历史趋势给**预测性维护建议** |
| 输出 | 正常 / 报警 + 异常参数列表 + 工艺稳定性结论（受控 / 失控）+ 严重级别 + **预测性维护建议** |
| 明确不负责 | **不决定良率根因**（根因候选归良率分析与根因定位 Agent）、**不设计实验**（实验设计归工艺改善与受控变更 Agent） |
| 决策指标算法 | `model_confidence`=检测器自身分数；`data_completeness`=实时参数流字段齐全度；`risk_level`=按偏离度/SPC 超限严重度定级（如 >5σ 或安全参数越限为 high）；`auto_execution_eligible`=综合前三项判定（涉及停机/写参必为 false） |
| 失败处理 | Redis 断连→降级为"监测不可用"提示 |
| 依赖 | L0 redis, L4 anomaly_detector, L0 decision_scorer, 设备保养记录接口 |
| 阶段 | 阶段 5 |

> 本 Agent 是产线的"设备卫士"：只盯设备与工艺稳定性、报警、给维护建议，不分析良率根因、不做实验设计。

#### 3.2.1 禁止事项（本 Agent 绝对不能做的操作）
- 禁止自动下发设备写指令或调整任何参数（只报警 + 给维护建议，写参归工艺改善与受控变更 Agent）。
- 禁止直接判定良率根因（根因候选归良率分析与根因定位 Agent）。
- 禁止自行设计实验（DOE）或发起变更（归工艺改善与受控变更 Agent）。
- 禁止屏蔽 / 抑制已确认的异常报警（报警只可确认闭环，不可静默）。
- 禁止在互锁条件不满足（设备处于生产 / 报警 / 保养中）时"建议"强制写参。

#### 3.2.2 人工接管条件（必须暂停自动动作并通知人工）
- 异常偏离度超严重阈值（如 > 5σ）或涉及安全参数（温度 / 压力越限）→ 立即升级设备工程师，必要时触发停机确认。
- 预测性维护建议涉及停机 → 必须人工（设备工程师）确认才执行，不自动停机。
- 检测器自身分数低 / Redis 断连 → 降级为"监测不可用"，通知产线操作员，不自动判定。
- 连续多次误报 → 通知设备工程师复核 SPC 阈值。
- 参数趋势突变且无法解释 → 人工介入分析，不自动归因为某根因。

### 3.3 良率分析与根因定位 Agent（yield）

| 项 | 内容 |
|----|------|
| 意图 | `yield` |
| 唯一业务责任 | 跨设备 / 工序 / 缺陷 / 测试数据综合分析良率损失，输出**候选根因假设及贡献度**（如"工序 B 贡献 42%，材料批次 X 贡献 28%"），并标注 `causality_evidence_level`；**最终因果确认须由工艺工程师或实验验证完成** |
| 主要决策批准人 | 良率工程师（Yield Engineer）、工艺工程师（Process Engineer） |
| 输入 | 历史良率数据 + 各设备 / 工序参数 + 缺陷记录（`defects` 表）+ 晶圆测试 / 终测结果 |
| 处理链 | 数据整合 → 良率损失分解（loss decomposition，把总良率损失拆到各因素）→ **候选根因假设**排序（贡献度，标注 `causality_evidence_level`）→ 发布 `yield_anomaly_candidate` → 经人工批准后形成 `yield_anomaly_confirmed` → 产出**改善候选**（不落地） |
| 输出 | 良率损失分解图 + **候选根因假设列表（含贡献度 % + `causality_evidence_level`）** + **四项决策指标**（`model_confidence` / `data_completeness` / `risk_level` / `auto_execution_eligible`）+ **改善候选建议**（可喂给工艺改善与受控变更 Agent） |
| 明确不负责 | **只提出改善候选，不执行变更**（变更执行归工艺改善与受控变更 Agent） |
| 决策指标算法 | `model_confidence`=统计/模型吻合度；`data_completeness`=数据字段齐全度；`risk_level`=按损失规模定级；`auto_execution_eligible`=综合前三项；另输出 `causality_evidence_level`（CORRELATION_ONLY / KNOWLEDGE_SUPPORTED / EXPERIMENT_VERIFIED） |
| 失败处理 | 必填数据缺失→`InvalidInputError`；图谱空→根因候选降级为"待补数据" |
| 依赖 | L1, L4 yield_regressor（贡献度估算）, L2 knowledge_graph（根因路径）, L0 decision_scorer |
| 阶段 | 阶段 3 |

> 本 Agent 是产线的"良率医生"：只提出"良率为什么低、谁贡献最大"的**候选根因假设**（并标注证据等级），给出改善方向；**统计相关 ≠ 因果**，最终因果确认须由工艺工程师或实验验证完成，本 Agent 不自行定性为确定根因。

#### 3.3.1 禁止事项（本 Agent 绝对不能做的操作）
- **禁止自动修改任何配方 / 工艺参数**（如温度 / 压力 / 功率）——参数写回归工艺改善与受控变更 Agent，须经 EAP/RMS + 权限审批。
- 禁止自行执行实验（DOE）或发起变更提案（只输出"改善候选"，实验 / 变更归工艺改善与受控变更 Agent）。
- 禁止越过审批直接下发变更工单（任何生产变更必须经 human-in-the-loop 审批）。
- 禁止删除历史良率数据或根因记录（审计留痕，只可追加）。
- 禁止将 `causality_evidence_level=CORRELATION_ONLY`（仅统计相关、无知识/实验支撑）的根因候选标注为"确定根因"——只能以"候选根因假设 + 贡献度 + 证据等级"呈现；**最终因果确认须工艺工程师或实验验证**。

#### 3.3.2 人工接管条件（必须暂停自动动作并通知人工）
- 候选根因假设 `causality_evidence_level` 不足（仅 CORRELATION_ONLY）或贡献度置信度 < 阈值 → 标注"待补数据/待实验验证"并通知良率工程师补数据或工艺工程师安排验证实验。
- 必填数据缺失（`InvalidInputError`）→ 暂停分析，通知工程师补全数据。
- 知识图谱为空 → 根因降级为"待补数据"，通知良率工程师建图谱。
- 多个根因贡献度接近（无法区分主因）→ 人工研判，不强行排第一。
- 改善候选涉及高风险参数变更 → 通知工艺工程师 + 变更审批人双重确认后再移交工艺改善 Agent。

### 3.4 工艺改善与受控变更 Agent（improve）  ★ 合并 Experiment + ChangeEval

| 项 | 内容 |
|----|------|
| 意图 | `improve` |
| 唯一业务责任 | 实验设计（DOE）、风险评估、审批流程、小批上线（pilot run，先小批量试产验证）、受控回退（恢复到**上一已批准配方版本**，须落库记录回退原因/批准人/版本映射/执行结果/回退后状态）、收益验证 |
| 主要决策批准人 | 工艺负责人（Process Owner）、变更审批人（Change Approver） |
| 输入 | 改善候选（来源：① 良率分析与根因定位 Agent 给的改善候选 ② 人工直接输入） |
| 处理链（端到端闭环） | 见下方「处理链详解」 |
| 输出 | 实验方案 + 验证结论 + 变更提案(含风险 / 回退预案) + **审批状态** + 小批上线结果 + **收益验证报告**(变更前后良率对比) |
| 明确不负责 | **不承担日常全线监控**（日常监控归制程与设备健康监控 Agent） |
| 决策指标算法 | `model_confidence`=仿真/历史相似案例吻合度；`data_completeness`=实验样本量与数据齐全度；`risk_level`=按图谱风险路径严重度定级（高风险变更必为 high）；`auto_execution_eligible`=综合前三项（须 `human_approval` 后才允许进入写参，故小批前必为 false） |
| 失败处理 | 实验数据缺失→`ExperimentDataError`；人工驳回→`ChangeRejectedError`（记录驳回原因） |
| 依赖 | L1 param_loader, L4 yield_regressor（预估收益）, L2 knowledge_graph（风险评估路径）, 外部设备自动化系统（EAP）/配方管理系统（RMS）接口, L0 decision_scorer |
| 阶段 | 阶段 6（新增，接在良率分析之后） |

**处理链详解（六步闭环）：**

```
① 接收改善候选
      ↑ 来自 良率分析与根因定位 Agent 的改善候选 或 人工输入
② 实验设计（DOE，Design of Experiments，实验设计：科学安排实验组合的方法）
      → 生成 DOE 实验矩阵（因子/水平/重复次数）
③ 实验执行 / 仿真验证
      → 跑实验或工艺仿真，得出验证结论（是否真的更优、增益多少）
④ 生成变更提案（change proposal）
      → 含：预期收益、风险评估（图谱风险路径）、回退预案（明确目标回退版本 `recipe_version`=上一已批准版；回退后须落库记录：回退原因/批准人/原版本→目标版本/执行结果/回退后设备状态与良率恢复情况）
⑤ 审批流程（human-in-the-loop，人在回路）
      → 状态 = "待审批"；Agent 只生成工单，绝不自动改机器
      → 工艺负责人 / 变更审批人在 UI 点"确认"后才进入下一步
⑥ 小批上线 + 收益验证
      → 审批工作流服务发布 `approval_granted` 后，由独立的设备执行服务调用设备自动化系统（EAP，Equipment Automation Program，管设备自动化的程序）或配方管理系统（RMS，Recipe Management System，管工艺配方版本的系统）写回新参数（先小批 pilot）；工艺改善 Agent 只提交命令，不持有设备写权限
      → 闭环：新参数上线 → 监控/良率分析 Agent 回流数据 → 验证良率是否提升（收益验证）
```

#### 3.4.0 工艺改善状态机（事件驱动长时流程，对应完善 #5）

工艺改善是**跨多天、多事件**的长时流程，无法用一次 `run()` 完成。因此本 Agent 内部维护一个显式状态机（state machine，状态机，把流程切成若干离散状态、事件触发状态迁移），状态随事件推进并落库，可随时查询"当前变更走到哪一步"。状态与事件映射如下：

| 状态 | 含义 | 进入触发（事件 / 动作） | 离场触发（事件 / 动作） |
|------|------|------------------------|------------------------|
| `PROPOSED` | 已接收改善候选，待实验设计 | 收到 `yield_anomaly_confirmed` 或人工输入改善候选（由 `on_event` 分发） | 实验设计 + 风险评估完成 → 进入 `RISK_ASSESSED` |
| `RISK_ASSESSED` | 实验方案 + 风险评估 + 回退预案就绪 | ③ 实验执行 / 仿真验证完成 | 发布 `improvement_proposed` → 等待审批 |
| `APPROVED` | 变更审批已通过（human-in-the-loop） | 审批工作流服务发布 `approval_granted` | 设备执行服务写参成功 → 发布 `pilot_run_started` → `SMALL_BATCH_RUNNING` |
| `SMALL_BATCH_RUNNING` | 小批 pilot 上线观察中 | 设备执行服务写参完成、小批启动 | 监控/良率回流数据 → 进入 `VALIDATING` |
| `VALIDATING` | 收益验证中（小批良率对比） | 良率分析 Agent 发布 `effect_evaluated` | 工艺工程师批准 `effect_evaluation_approved` 后，`result=passed` → `RELEASED`；`result=failed` → 提交 `change_rollback_requested`，获回退批准后进入 `ROLLED_BACK` |
| `RELEASED` | 正式发布、全量生效（终态） | `effect_evaluation_approved` 且设备执行服务成功发布 `recipe_released` | —（闭环结束） |
| `ROLLED_BACK` | 回退至上一已批准版本（终态） | `effect_evaluation_approved` 且变更审批人批准回退、设备执行服务成功发布 `change_rolled_back` | —（恢复稳态，未放量） |
| `REJECTED` | 提案被驳回，尚未执行变更（终态或重新起草） | 审批工作流服务发布 `approval_rejected` | 重新提交改善候选 → `PROPOSED` |

> 状态迁移严格由事件驱动：例如 `APPROVED` 只能由 `approval_granted`（审批工作流服务发布，见 §四 4.4）进入，Agent 不能自裁；`VALIDATING → RELEASED/ROLLED_BACK` 必须先有 `effect_evaluated`，再由工艺工程师批准并由设备执行服务实际完成，不能仅凭模型结果改变状态。审批未执行的提案进入 `REJECTED`，不得伪装成回退。回退动作按 §3.4 回退确认要求完整落库（回退原因/批准人/版本映射/执行结果/回退后状态）。

> **安全红线**：机器变更必须人工二次确认（审批流程）。Agent 在任何情况下都**不直接下发设备写指令**，只产出"待确认变更工单"；确认动作由人工在授权 UI 完成。这是芯片产线的硬性安全规范。

**安全闭环措施（参考评审第6点，变更落库前必须全部满足）：**
- **权限分离（separation of duties，把"提方案"和"批方案"和"执行"分给不同的人/账号）**：变更提案人 ≠ 审批人 ≠ 执行人；EAP/RMS 写参数所需的账号与 Agent 运行账号隔离，Agent 本身无直接写权限，只能调起经授权的执行通道。
- **参数白名单（parameter whitelist，只允许改清单里列出来的参数）**：只有白名单内的工艺参数（如温度/压力/功率范围）可被写回，且取值必须在安全阈值区间内，超出区间一律拒绝。
- **配方版本控制（recipe version control，每次改配方都留版本号）**：每次写回生成新 `recipe_version`（见 §4.1 标准字段），并将上一版本标记为"已批准可回退"，禁止覆盖式无版本写入；回退时**恢复到该已批准版本**（而非"撤销、不落库"）。
- **仿真 / 小批 / 放量流程（simulate → pilot → ramp，先仿真、再小批、最后放量）**：新参数须先过工艺仿真，再小批 pilot（pilot run，小批量试产）验证，达标后才放量（ramp-up，逐步扩大产量）全量上线。
- **互锁机制（interlock，多个条件不满足就锁死不让改）**：设备处于生产/报警/保养状态时禁止写参数；与上位监控系统（制程与设备健康监控 Agent）状态互锁，异常未清除不得变更。
- **回退确认（rollback confirmation，改坏了要确认能退回去）**：每次变更前强制生成回退预案（目标版本=上一已批准 `recipe_version`）并落库；变更后若 `effect_evaluated` 结果为 `failed`，先发布 `change_rollback_requested`，由变更审批人通过审批工作流批准，最后由设备执行服务完成回退并发布 `change_rolled_back`，**恢复到上一已批准配方版本**；回退动作本身须完整落库记录：回退原因 / 批准人 / 原版本→目标版本 / 执行结果（成功/失败） / 回退后设备状态与良率恢复情况，否则不放量。
- **审计日志（audit log，把每一步操作记下来备查）**：提案、审批、写参数、小批、放量、回退每一步都带 `trace_id`/`event_id` 落审计表，不可篡改，供合规追溯（参见 §4.4 事件持久化）。
- **外部接口不可用时的停止策略（fail-safe，接口挂了就停下别乱动）**：EAP/RMS 断连或超时 → 设备执行服务立即终止写参数流程、保持现状、发布 `change_execution_failed` 或 `equipment_interface_unavailable` 事件，绝不本地缓存后"偷偷补发"，避免无人确认就改机器。

#### 3.4.1 禁止事项（本 Agent 绝对不能做的操作）
- 禁止在未获 `approval_granted`（审批通过）前让设备执行服务调用 EAP/RMS 写参数（安全红线，§3.4 安全红线）。
- 禁止绕过权限审批、参数白名单、互锁机制直接写参。
- 禁止覆盖式无版本写入（每次写回须生成新 `recipe_version`）。
- 禁止小批（pilot）未达标就放量（ramp-up）——必须 `effect_evaluated=result:passed` 且收到 `effect_evaluation_approved`，并由设备执行服务发布 `recipe_released` 后才放量。
- 禁止在 EAP/RMS 不可用时本地缓存后"偷偷补发"写参（fail-safe，接口挂了就停）。
- 禁止自行裁定变更是否通过（审批权归变更审批人，Agent 只生成工单）。

#### 3.4.2 人工接管条件（必须暂停自动动作并通知人工）
- 审批被驳回（`ChangeRejectedError`）→ 停止流程，记录驳回原因，通知提案人。
- 写参前互锁不满足（设备忙 / 报警 / 保养中）→ 暂停写参，通知设备工程师。
- 参数不在白名单或超安全阈值区间 → 拒绝写参并告警。
- 小批效果验证未达标（`effect_evaluated` 结果为 `failed`）→ 触发回退确认，通知变更审批人。
- EAP/RMS 断连 / 超时 → 立即终止写参、保持现状、发 `change_execution_failed` 或 `equipment_interface_unavailable` 事件告警。
- 实验数据缺失（`ExperimentDataError`）→ 暂停，通知工艺负责人补数据。

### 3.5 生产流转与追溯 Agent（trace）

| 项 | 内容 |
|----|------|
| 意图 | `trace` |
| 输入 | MES（制造执行系统，Manufacturing Execution System，管理生产现场的电脑系统）批次信息、WIP（在制品，Work In Process，正在生产线上、尚未完工的货）状态、物料清单（BOM，Bill of Materials，做这颗芯片需要哪些物料的清单）、调度工单 |
| 处理链 | 来料登记 → 批次建档 → 在制品（WIP）跟踪 → 调度建议 → 接收 `quality_hold_requested` 后冻结批次并发布 `lot_hold_applied`、接收 `quality_release_approved` 后解冻并发布 `lot_released` → 出货追溯 |
| 输出 | 批次台账 + 在制状态 + **调度建议** + **`lot_hold_applied` / `lot_released` 事件** + **追溯报告（任意批次的全链路来源 / 去向）** |
| 唯一业务责任 | 来料登记、批次建档、在制品跟踪、调度建议、批次冻结/解冻执行（接收质量请求）、出货追溯 |
| 明确不负责 | **不诊断缺陷**、**不修改工艺参数**、**不做良率根因分析**（分别归 diagnosis / improve / 知识图谱根因能力） |
| 决策指标算法 | `model_confidence`=规则命中强度（如超规格即触发扣留）；`data_completeness`=MES / WIP / BOM 字段齐全度；`risk_level`=按流转冲突严重度定级；`auto_execution_eligible`=综合前三项（涉及自动解冻必为 false，须人工确认） |
| 失败处理 | MES 断连→降级为"流转信息不可用"提示；必填批次号缺失→`InvalidInputError` |
| 依赖 | L0 mysql（`batch` / `wip` / `bom` 表）、L1 data_ingestion、MES 接口、L0 decision_scorer |
| 阶段 | 阶段 4（承接生产现场流转数据） |
| 主要决策批准人 | 生产计划员、物流人员、生产管理人员 |

> **职责边界**：本 Agent 负责**执行**批次冻结（`lot_hold_applied`）/ 解冻（`lot_released`），依据质量 Agent 发布的 `quality_hold_requested` / `quality_release_approved`——**判断与执行分离**：质量合格判定与请求发布归检测测试与质量处置 Agent，批次冻结/解冻的执行归本 Agent；本 Agent 不碰"工艺与缺陷"、也不做质量合格判定。最终放行仍需人工在授权 UI 确认（与工艺改善的"审批流程"同理，均为安全兜底）。

#### 3.5.1 禁止事项（本 Agent 绝对不能做的操作）
- 禁止诊断缺陷或做质量合格判定（归检测测试与质量处置 Agent）。
- 禁止修改任何工艺参数（归工艺改善与受控变更 Agent）。
- 禁止做良率根因分析（归良率分析与根因定位 Agent / 知识图谱根因能力）。
- 禁止在未经人工确认时自动解冻被扣留批次——须收到 `quality_release_approved`（质量工程师确认）后才发布 `lot_released`；最终放行须人工在授权 UI 确认。
- 禁止删除批次台账 / 追溯记录（审计留痕，只可追加状态变更）。

#### 3.5.2 人工接管条件（必须暂停自动动作并通知人工）
- MES 断连 → 降级"流转信息不可用"，通知生产计划员，不自动调度 / 建档。
- 批次号缺失 / 必填字段不全（`InvalidInputError`）→ 暂停建档，通知生产计划员补录。
- 收到 `quality_hold_requested` 但质量判定未明 → 先冻结批次状态，通知质量工程师确认。
- 调度建议与设备负载严重冲突 → 通知生产管理人员人工裁决，不强制调度。
- 收到 `quality_release_approved` 但检测判定仍为不合格 → 触发互锁，强制人工确认后方可解冻。

---

## 四、交互与编排层（Orchestration & Interaction）

> **产线智能问答（qa）：统一自然语言入口**。它**不再作为业务 Agent**，而是交互与编排层的"门面"：负责**接收用户提问**，将其**路由到下游 5 个业务 Agent**（检测测试与质量处置 / 制程与设备健康监控 / 良率分析与根因定位 / 工艺改善与受控变更 / 生产流转与追溯）并**汇总结果**返回；自身**不拥有独立生产决策权**，所有生产动作仍由对应业务 Agent 闭环完成。

负责"听懂人话 → 分给对的 Agent → 汇总"。

### 4.1 intent_detector（意图识别）
- 输入：自然语言
- 输出：意图标签 ∈ {defect(检测测试与质量处置), yield(良率分析与根因定位), anomaly(制程与设备健康监控), improve(工艺改善与受控变更), trace(生产流转与追溯), qa, chat}
- 实现：规则（关键词）+ 可选小模型分类
- 对应 `nl2api/intent_detector.py`

### 4.2 nl2sql（自然语言转 SQL）
- 输入：自然语言查询（如"上周 3 号线良率"）
- 输出：SQL 语句 → 查 MySQL
- 实现：模板匹配 + LLM（大语言模型）生成，白名单防注入（只允许 SELECT，禁止 DROP/DELETE）
- 对应 `nl2api/nl2sql.py`

### 4.3 router（路由）
- 输入：意图 + 原始请求
- 处理：`agent = registry[意图]` → 对**查询类**请求同步调用 `output = agent.run(input)` → 包装返回（注：生产类业务事件不由路由直接调用 `run()`，而是由对应 Agent 的 `on_event(event)` 异步处理，见 §二 事件驱动）
- 对应 `orchestrator/router.py`
- **关键**：router 是唯一知会所有 Agent 的地方，新增 Agent 只需注册，不改主流程（开闭原则）。
- 当前注册表：`defect→diagnosis`(检测测试与质量处置), `anomaly→monitor`(制程与设备健康监控), `yield→yield`(良率分析与根因定位), `improve→improve`(工艺改善与受控变更), `trace→trace`(生产流转与追溯)；问答入口 `qa` 由交互与编排层统一受理，经意图识别后路由到上述 5 个业务 Agent。

### 4.4 审批工作流服务（Approval Workflow Service，归编排层）

> **定位**：审批工作流服务是编排层下**独立**的服务组件，专门负责**接收人工审批动作并发布审批结果事件**。它**不是**智能问答入口（qa）——问答入口只做自然语言查询、展示与路由（见 §四 开头与 4.3），**不代为发布审批或生产状态事件**（对应完善 #8：查询与决策发布分离）。来料接收、客户投诉等外部事实应由专门接入服务发布，不能由问答入口代发。

- **输入**：授权 UI（approval UI，专门的审批界面，与问答入口分离）传来的人工"确认 / 驳回"动作。
- **处理**：根据 `approval_target` 校验对应业务状态（变更提案、质量放行、良率异常确认、效果评估或回退申请），记录审批人、审批意见、时间戳，写入审批台账（audit，审计）。
- **输出事件**（发布到事件总线，供 Agent 订阅）：
  - `approval_granted`（审批通过）→ 对应业务 Agent 订阅；变更提案驱动 `PROPOSED → APPROVED`，质量放行驱动 `quality_release_approved`，效果评估驱动 `effect_evaluation_approved`，回退申请驱动设备执行服务进入回退流程。
  - `approval_rejected`（审批驳回）→ 对应业务 Agent 订阅；尚未执行的提案进入 `REJECTED`，允许重新起草后再回到 `PROPOSED`，不得直接伪装成 `ROLLED_BACK`。
- **与问答入口的边界**：用户在问答入口问"某变更批了吗？"，问答入口只**查询**审批台账 / 事件并返回结果，**不代为审批、也不发布 `approval_granted` / `approval_rejected`**。所有审批结果事件一律由审批工作流服务发布，确保"查询"与"决策发布"彻底分离。
- **订阅关系**：工艺改善与受控变更 Agent（improve）订阅 `approval_granted` / `approval_rejected`，**而非**订阅问答入口；其余 Agent 不直接参与审批，但可订阅以感知变更状态。

---

## 五、跨 Agent 协作

| 场景 | 协作方式 |
|------|---------|
| 检测测试 → 监控 | 检测测试与质量处置产出的缺陷模式可订阅进监控基线，制程与设备健康监控 Agent 对新批次自动比对 |
| 良率分析 → 工艺改善 | 良率分析与根因定位 Agent 发布 `yield_anomaly_candidate`；良率工程师批准后由审批工作流服务发布 `yield_anomaly_confirmed`；工艺改善与受控变更 Agent 订阅确认事件，据此生成 `improvement_proposed`——**经事件发布-订阅，而非直接读表调用**（对齐 §4.2） |
| 工艺改善 → 健康监控/良率分析 | 变更后的新参数回流，制程与设备健康监控 Agent 验证告警是否减少、良率分析与根因定位 Agent 验证良率是否提升 |
| 问答入口 → 其余 | 交互与编排层（qa）可只读汇总 5 个业务 Agent 产出（如"上次变更后良率涨了多少"） |
| 流转追溯 → 其余 | trace 提供批次 / WIP 上下文（batch/wip 表），供检测测试 / 监控 / 良率分析按批次关联数据 |

> 协作通过**共享数据（MySQL/Neo4j/Redis）+ orchestrator 串联**，Agent 之间**不直接 import 对方**（解耦）。

---

## 六、决策指标体系落地（取代单一 confidence）

`decision_scorer.py` 统一实现，输出**四项决策指标**（取代单一 `confidence`，对应完善 #3）：
```
model_confidence  = calibrated(model_score, evidence_quality) # 模型置信度：经校准的预测/判定把握
data_completeness = required_fields_present / required_fields_total
risk_level        = classify(impact, safety, reversibility)    # 风险等级：low / medium / high
auto_execution_eligible = metric_thresholds_passed and approval_status == "approved"
```
- 各 Agent 只负责收集证据分，打分交给 scorer，避免各算各的。
- 前端必须展示上述四项与 `evidence`；当 `auto_execution_eligible=false`（或 `model_confidence`/`data_completeness` 低、`risk_level=high`）时显式提示"建议人工复核 / 必须人工接管"。
- **`auto_execution_eligible=false` 的硬性规则**：任何 Agent 在判定 `auto_execution_eligible=false` 时**必须暂停自动动作并转人工**（见各 Agent「人工接管条件」）；不允许"低置信度仍自动放行/自动写参"。

---

## 七、错误处理约定

| 异常 | 含义 | 处理 |
|------|------|------|
| `InvalidInputError` | 入参不合法 | 返回 400 + 明确字段错误 |
| `ModelNotReadyError` | 模型权重未训练 | 提示先跑 train |
| `NL2SQLError` | 自然语言转 SQL 失败 | 提示换说法 |
| `GraphEmptyError` | 图谱无数据 | 提示先建图谱（根因字段降级） |
| `ExperimentDataError` | 实验数据缺失 | 提示补充实验数据 |
| `ChangeRejectedError` | 人工驳回尚未执行的变更 | 记录驳回原因，进入 `REJECTED`；重新起草后才回到 `PROPOSED`，不把未执行的提案称为回退 |
| 兜底 | 未知错误 | 记日志 + 返回 500 + 错误 ID |

所有异常经 `common/exceptions.py` 统一捕获，`api/` 层转 `ApiResponse` 错误体。

---

## 八、附件：工序—业务动作—负责人矩阵（验收用）

本矩阵用于**量化验证"设计范围覆盖且职责可区分"**：覆盖从「原材料来料」到「客户投诉闭环」的全部工序；每一行至少有一个负责监测的 Agent，且**每一种具体决策类型**都有唯一批准或执行责任。一个工序行可以包含多个动作，但必须在决策类型矩阵中分别列明。交互与编排层（问答入口）只做路由/查询，**不出现在任何一行的决策列**。

| # | 工序名称 | 业务动作 | 负责监测的 Agent | 最终决策负责 Agent | 负责人（人工角色） |
|---|----------|----------|------------------|--------------------|--------------------|
| 1 | 原材料 / 化学品 / 气体 / 掩模版来料检验 | 来料登记、批次建档（流转 Agent）；合格 / 不合格判定（检测 Agent）；不合格冻结执行（流转 Agent 接收 `quality_hold_requested` 后发布 `lot_hold_applied`） | 生产流转与追溯 Agent、检测测试与质量处置 Agent | 检测测试与质量处置 Agent（合格 / 不合格判定，发布 `quality_hold_requested`）；生产流转与追溯 Agent 仅执行冻结 | 生产管理人员 / 质量工程师 |
| 2 | 晶圆来料检验与批次建档 | 首件 / 抽检晶圆图认缺陷、批次建档 | 检测测试与质量处置 Agent、生产流转与追溯 Agent | 检测测试与质量处置 Agent（缺陷判定） | 检测工程师 / 质量工程师 |
| 3 | 在制品调度与瓶颈分析 | WIP（在制品，Work In Process，正在生产线上、尚未完工的货）跟踪、调度建议、瓶颈预警 | 生产流转与追溯 Agent | 生产流转与追溯 Agent | 生产计划员 / 生产管理人员 |
| 4 | 前道制程（光刻 / 刻蚀 / 沉积 / 离子注入 / CMP / 金属化） | 设备参数监测、工艺稳定性判断、异常报警 | 制程与设备健康监控 Agent | 制程与设备健康监控 Agent | 设备工程师 / 产线操作员 |
| 5 | 设备预测性维护与腔体匹配 | 劣化趋势监测、维护建议、腔体匹配 | 制程与设备健康监控 Agent | 制程与设备健康监控 Agent | 设备工程师 |
| 6 | 制程中 inline（在线）良率量测 | 工序后量测、良率损失分析、根因候选 | 良率分析与根因定位 Agent | 良率分析与根因定位 Agent | 良率工程师 / 工艺工程师 |
| 7 | 晶圆缺陷图检测与合格判定 | 缺陷识别、合格判定、发布 `quality_hold_requested` | 检测测试与质量处置 Agent | 检测测试与质量处置 Agent（质量判定与请求） | 检测工程师 / 质量工程师 |
| 8 | 晶圆测试（CP，Chip Probing，晶圆测试） | 测试良率复盘、失效图诊断 | 良率分析与根因定位 Agent、检测测试与质量处置 Agent | 良率分析与根因定位 Agent（良率损失） | 良率工程师 / 检测工程师 |
| 9 | 后道封装（切割 / 贴片 / 焊线 / 外观 / X 光 / 声学扫描） | 封装检测、缺陷识别、合格判定 | 检测测试与质量处置 Agent | 检测测试与质量处置 Agent | 检测工程师 / 质量工程师 |
| 10 | 终测（FT，Final Test，终测）分档与电性失效 | 分档判定、电性失效识别、发布 `quality_hold_requested` | 检测测试与质量处置 Agent | 检测测试与质量处置 Agent（质量判定与请求） | 检测工程师 / 质量工程师 |
| 11 | 可靠性试验（HTOL，高温工作寿命试验 / TC，温度循环） | 可靠性监测、数据回流、根因更新 | 检测测试与质量处置 Agent → 良率分析与根因定位 Agent（协作） | 良率分析与根因定位 Agent（根因更新） | 良率工程师 / 质量工程师 |
| 12 | 工程改善（DOE，实验设计 / 变更闭环） | 实验设计、风险评估、审批、小批、回退、收益验证 | 工艺改善与受控变更 Agent | 工艺改善与受控变更 Agent（变更决策，需人工审批） | 工艺负责人 / 变更审批人 |
| 13 | 质量合格判定与放行 | 合格判定、发布 `quality_release_requested`（放行申请）/ `quality_hold_requested`（扣留请求）；审批工作流服务发布 `quality_release_approved` | 检测测试与质量处置 Agent | 检测测试与质量处置 Agent（质量判定与申请）；审批工作流服务（人工批准） | 质量工程师 |
| 14 | 流转批次扣留 / 放行 | 接收 `quality_hold_requested` 冻结批次并发布 `lot_hold_applied`；接收 `quality_release_approved` 解冻并发布 `lot_released` | 生产流转与追溯 Agent | 生产流转与追溯 Agent（执行冻结/解冻） | 生产管理人员 |
| 15 | 出货追溯与发运 | 出货追溯报告（`shipment_created`，物流人员）；实际发运确认（`shipment_dispatched`，生产管理人员） | 生产流转与追溯 Agent | 生产流转与追溯 Agent（按动作分别执行） | 物流人员 / 生产管理人员 |
| 16 | 客户投诉与失效分析 | 客诉关联、根因更新、闭环改善 | 良率分析与根因定位 Agent | 良率分析与根因定位 Agent | 良率工程师 / 工艺工程师 |

**验证结论（对照本文档前序章节）：**
- **设计范围覆盖**：16 道工序贯穿「原材料来料 → 晶圆来料 → 在制品 → 前道制程 → 设备维护 → 量测 → 缺陷 → CP → 封装 → FT → 可靠性 → 工程改善 → 质量放行 → 流转扣留 → 出货 → 客诉」。这证明职责和事件设计有归属，不等于现场已经完成数据接入；仍需接口联调和验收确认是否存在盲区。
- **每道工序至少一个监测 Agent**：第 2、8、11 行虽有多 Agent 协作，但均至少列明 1 个主监测 Agent，满足"至少一个"。
- **每个决策类型唯一**：第 13 / 14 行已将质量申请、人工批准和流转执行拆开；唯一批准角色以“决策类型矩阵”为准，不能把一个包含多个动作的工序行误读为只有一个 Agent。
- **与步骤4 评审表 / 步骤5 角色对应一致**：决策 Agent 的归属、负责人（人工角色）完全对齐"主要决策批准人"口径（如工艺改善→工艺负责人/变更审批人；良率分析→良率工程师/工艺工程师）。
- **交互与编排层零决策**：问答入口不持有任何生产决策权，故未出现在「最终决策负责 Agent」列。

## 九、附件：端到端验收案例（事件流转路径，异常五阶段：发现→诊断→处置→验证→关闭）

本附件针对 5 类典型场景，给出**从异常发生到最终闭环**的完整流转路径。所有流转均基于 §4「统一业务事件」：Agent 之间通过**事件发布-订阅**协作（不直接调用），事件均携带 `object_type`+`object_id`（**必填**，定位业务主体）+ 其余可选标准字段（`lot_id` / `wafer_id` / `equipment_id` / `chamber_id` / `process_step` / `recipe_version` 涉及时必填，否则留空，见 §4.1）；涉及设备写参的均遵循 §3.4 安全闭环（EAP/RMS + 权限审批 + 8 项措施）。交互与编排层仅做路由/查询，不持有决策权，故案例中不充当决策方。

> **异常生命周期五阶段与"关闭"语义（步骤11 修正）**：所有异常事件均遵循 **发现（Detection）→ 诊断（Diagnosis）→ 处置（Containment/Action）→ 验证（Verification）→ 关闭（Closure）** 五阶段。前四阶段由对应业务 Agent 通过事件驱动推进；**只有进入"验证"阶段且最终验证（如良率回稳、复检合格、回退后观察期达标）通过、并经人工确认后，才由编排层发布 `incident_closed`（见 §4.2），整条异常事件才算真正关闭**。任一子流程（设备保养完成、批次扣留冻结、配方发布、变更回退等）的结束**仅代表该环节完成，不等于整条异常事件关闭**——只要尚未完成"最终验证 + 人工确认"，异常事件始终保持在跟踪状态，可继续触发后续处置或改善链路。下文各案例第 6/7/10 步统一以"子流程完成 / 异常仍在跟踪"表述，不再使用"事件关闭"。

### 9.1 案例一：设备参数漂移（制程稳定类）

- **场景**：光刻机 LITHO-01 腔体 CH-2 的焦距参数缓慢漂移，超出 SPC（统计过程控制，Statistical Process Control，用统计方法看工艺稳不稳）控制限。
- **触发事件**：`equipment_anomaly`（设备异常）
- **事件流转路径**：
  1. **监测发现**：制程与设备健康监控 Agent（monitor）实时订阅 Redis `rt:param:*` 流，SPC 判断焦距偏移 > 3σ → 发布 `equipment_anomaly`（字段：equipment_id=LITHO-01, chamber_id=CH-2, process_step=光刻, recipe_version=v3.2, trace_id=T-1001）。
  2. **中间判定**：monitor 做工艺稳定性判断，给出**预测性维护建议 + 腔体匹配建议**；**不决定良率根因、不设计实验**（职责边界见步骤4）。
  3. **订阅扩散**：`equipment_anomaly` 被良率分析与根因定位 Agent（yield）、工艺改善与受控变更 Agent（improve）订阅，分别记录"潜在良率风险"与"备用改善线索"。
  4. **人工介入点①**：设备工程师在 dashboard（看板）收到报警，确认是否停机保养——预测性维护建议**必须人工确认**才执行。
  5. **（如需参数写回）人工介入点②**：若保养涉及配方微调，须走 §3.4 安全闭环：由独立的**设备执行服务**调用设备自动化系统（EAP）/配方管理系统（RMS）写参，须经过**权限审批（authorization，授权）**，并满足参数白名单、互锁（设备空闲/无报警）等；工艺改善 Agent 仅提交命令，不持设备写权限。
  6. **子流程完成 / 异常仍在跟踪**：设备工程师确认保养工单 → 腔体 CH-2 维护完成 → monitor 校验参数回归正常、良率未受影响。至此"设备保养"子流程完成；但整条异常事件仍保持在"验证"阶段跟踪中，直到参数持续稳定、最终验证通过且人工确认，才由编排层发布 `incident_closed`（本案例未变更配方，故无 `recipe_released` / `change_rolled_back`）。
- **验收标注表**：

| 要素 | 内容 |
|------|------|
| 涉及 Agent | 制程与设备健康监控 Agent（主，monitor）；良率分析 / 工艺改善（订阅） |
| 触发事件 | `equipment_anomaly`（monitor 发布） |
| 中间判定 | SPC 超限 → 预测性维护建议 + 腔体匹配；不决根因、不设计实验 |
| 人工介入点 | 设备工程师确认保养；参数写回需权限审批 |
| 最终结果 | 腔体保养完成、参数回归、良率未受影响；"设备保养"子流程完成，整条异常事件仍在验证跟踪中，待最终验证通过且人工确认后发 `incident_closed` |

### 9.2 案例二：晶圆缺陷超标（质量处置类）

- **场景**：批次 LOT-77 晶圆 W12 缺陷密度超阈值。
- **触发事件**：`inspection_done`（检测完成）+ `quality_hold_requested`（质量扣留请求）
- **事件流转路径**：
  1. **监测发现**：检测测试与质量处置 Agent（diagnosis）接收晶圆图 → defect_cnn（缺陷识别模型）识别缺陷模式（如 Edge-Ring，边缘环缺陷）→ 合格判定：密度超阈值 → 发布 **`quality_hold_requested`**（lot_id=LOT-77, wafer_id=W12, trace_id=T-1002）。
  2. 同时发布 `inspection_done`（携带缺陷类型、process_step=前道缺陷检测）。
  3. **订阅扩散**：良率分析 Agent（yield）订阅 `inspection_done` → 关联知识图谱输出**根因候选及贡献度**（如"工序 B 离子注入贡献 42%"）；生产流转与追溯 Agent（trace）订阅 `quality_hold_requested` → **执行冻结并发布 `lot_hold_applied`**，批次状态字段置为冻结。
  4. **中间判定**：diagnosis **只做缺陷识别 + 合格判定，并发布 `quality_hold_requested`**；冻结执行由 trace 完成（判断与执行分离）；完整跨环节根因归良率分析（职责边界见步骤4）。
  5. **人工介入点**：质量工程师在授权 UI 确认扣留、查看根因候选，决定复检或触发改善。
  6. **子流程完成 / 异常仍在跟踪**：批次 LOT-77 经 `lot_hold_applied` 冻结、根因候选移交工艺改善。本"质量扣留"子流程完成，但整条异常事件仍在跟踪中（已流转至诊断/处置后续链路），直到最终验证通过且人工确认才发 `incident_closed`；本案例以"扣留 + 根因移交"作为阶段性结论，后续进入案例三/五链路。
- **验收标注表**：

| 要素 | 内容 |
|------|------|
| 涉及 Agent | 检测测试与质量处置 Agent（主，diagnosis）；良率分析（根因）、生产流转（冻结） |
| 触发事件 | `inspection_done` + `quality_hold_requested`（diagnosis 发布），`lot_hold_applied`（trace 执行后发布） |
| 中间判定 | 缺陷模式识别 + 合格判定不合格 + 发布 `quality_hold_requested`；冻结执行交 trace |
| 人工介入点 | 质量工程师确认扣留请求、查看根因、决定后续 |
| 最终结果 | 批次经 `lot_hold_applied` 冻结、根因候选移交工艺改善；"质量扣留"子流程完成，整条异常事件仍在跟踪，待最终验证通过且人工确认后发 `incident_closed` |

### 9.3 案例三：终测良率骤降（良率根因类）

- **场景**：FT（Final Test，终测）良率从 98% 骤降到 85%。
- **触发事件**：`inspection_done`（终测分档）+ `yield_anomaly_candidate`（良率异常候选）
- **事件流转路径**：
  1. **监测发现**：diagnosis Agent 做 FT 分档 → 识别电性失效 → 发布 `inspection_done`（process_step=FT, lot_id=LOT-88）。
  2. **根因分析**：良率分析 Agent（yield）订阅 → 跨设备/工序/缺陷/测试数据综合 → 良率损失分析 → 发布 `yield_anomaly_candidate`（根因候选："封装贴片参数 X 贡献 60%"）。
  3. **中间判定**：yield **只提出改善候选，不执行变更**（职责边界见步骤4）。
  4. **人工介入点①**：审批工作流服务接收良率工程师确认，发布 `yield_anomaly_confirmed`；工艺改善 Agent 订阅确认事件并起草改善方案。
  5. **人工介入点②**：工艺工程师批准 `effect_evaluated` 结果，审批工作流服务发布 `effect_evaluation_approved`。
  6. **改善闭环**：improve 提 `improvement_proposed` → `human_approval`（变更审批人权限审批）→ 设备执行服务写参并发布 `pilot_run_started` → 良率分析发 `effect_evaluated`（result=passed，良率回 97%）→ 工艺工程师批准后设备执行服务发布 `recipe_released`（正式发布新配方 v_new）。
  7. **子流程完成 / 异常仍在跟踪**：新配方经 `recipe_released` 放量，yield 持续监测确认良率稳定。本"良率根因改善"子流程完成，但整条异常事件仍保持在"验证"阶段，直到一段观察期后最终验证通过且人工确认才发 `incident_closed`。
- **验收标注表**：

| 要素 | 内容 |
|------|------|
| 涉及 Agent | 检测测试与质量处置（diagnosis，FT）、良率分析与根因定位（yield，主根因）、工艺改善与受控变更（improve，落地） |
| 触发事件 | `inspection_done` → `yield_anomaly_candidate`（yield 发布）→ `yield_anomaly_confirmed`（审批工作流服务发布） |
| 中间判定 | 良率损失分析 + 根因候选贡献度；只提改善候选不执行变更 |
| 人工介入点 | 良率/工艺工程师确认根因；变更审批人批改善方案 |
| 最终结果 | 根因定位贴片参数，小批验证良率回 97%，正式发布新配方；"良率根因改善"子流程完成，整条异常事件待最终验证通过且人工确认后发 `incident_closed` |

### 9.4 案例四：封装异常（焊线断裂，封装质量类）

- **场景**：X 光 / C-SAM（声学扫描，C-SAM，用声波看芯片内部结构的检测）检测发现 LOT-90 焊线断裂。
- **触发事件**：`inspection_done`（封装检测）+ `quality_hold_requested`
- **事件流转路径**：
  1. **监测发现**：diagnosis Agent 调 X光 / C-SAM 检测 → 识别焊线断裂缺陷 → 合格判定不合格 → 发布 **`quality_hold_requested`**（lot_id=LOT-90, process_step=封装焊线, trace_id=T-1004）。
  2. 发布 `inspection_done`（封装外观/焊线/X光）。
  3. **订阅扩散**：良率分析 Agent（yield）订阅 → 若为**系统性**（多批次同缺陷）则输出根因候选（如贴片温度/压力）；生产流转 Agent（trace）订阅 `quality_hold_requested` → 执行冻结并发布 `lot_hold_applied`。
  4. **中间判定**：diagnosis 判定不合格 + 发布 `quality_hold_requested`；冻结执行交 trace；**单批偶发**→仅复检，**系统性**→根因归良率分析（职责边界见步骤4）。
  5. **人工介入点**：质量工程师确认扣留、检测工程师复检确认；若系统性，工艺工程师确认触发改善（转入案例三/五链路）。
  6. **子流程完成 / 异常仍在跟踪**：LOT-90 经 `lot_hold_applied` 扣留复检；偶发则质量工程师确认复检合格后放行解冻（仍属处置阶段），系统性则工艺改善 Agent 接手（贴片参数 DOE，实验设计）。本"封装质量处置"子流程完成，但整条异常事件仍在跟踪中，直到最终验证通过且人工确认才发 `incident_closed`；本案例以"扣留 + 定性"作为阶段性结论。
- **验收标注表**：

| 要素 | 内容 |
|------|------|
| 涉及 Agent | 检测测试与质量处置 Agent（主，diagnosis）；良率分析（系统性根因）、生产流转（冻结） |
| 触发事件 | `inspection_done` + `quality_hold_requested`（diagnosis 发布），`lot_hold_applied`（trace 执行后发布） |
| 中间判定 | 焊线断裂识别 + 合格判定不合格 + 发布 `quality_hold_requested`；冻结执行交 trace |
| 人工介入点 | 质量工程师确认扣留请求、检测工程师复检；系统性时工艺工程师确认改善 |
| 最终结果 | 批次经 `lot_hold_applied` 冻结复检；偶发经质量放行后解冻、系统性转改善；"封装质量处置"子流程完成，整条异常事件待最终验证通过且人工确认后发 `incident_closed` |

### 9.5 案例五：工艺变更失败回退（变更闭环类）

- **场景**：基于根因候选的小批上线后良率未升反降 2%，触发回退。
- **触发事件**：`improvement_proposed` → `human_approval` → `pilot_run_started` → `effect_evaluated`（result=failed）→ `effect_evaluation_approved` → `change_rollback_requested` → `approval_granted` → `change_rolled_back`（回退）
- **事件流转路径**：
  1. **提案**：工艺改善与受控变更 Agent（improve）基于审批工作流服务发布的 `yield_anomaly_confirmed` 提 `improvement_proposed`（含 DOE 矩阵、风险评估、回退预案）。
  2. **人工介入点①（权限分离）**：变更审批人在授权 UI 点 `human_approval`——**提案人 ≠ 审批人 ≠ 执行人**（权限分离措施）。
  3. **小批写参（安全闭环）**：工艺改善 Agent **只提交已审批的变更命令**；由独立的、受授权的**设备执行服务（device execution service）**负责调用设备自动化系统（EAP）/配方管理系统（RMS）写回新参数，需**权限审批**，并满足：参数白名单校验、配方版本控制生成 `recipe_version=v_new`、互锁检查（设备空闲/无报警）。**Agent 账号本身不持有设备写权限**。
  4. 发布 `pilot_run_started`（小批 pilot，pilot run，小批量试产）。
  5. **监测小批**：制程与设备健康监控 Agent（monitor）+ 良率分析 Agent（yield）订阅，监测小批。
  6. **效果验证（负面）**：yield 发布 `effect_evaluated`（result=failed）：小批良率降 2%，未达预期 → 判定**失败**。
  7. **人工介入点②（回退确认）**：变更审批人确认**回退**（回退确认措施），先发布回退批准，再由设备执行服务完成回退并发布 `change_rolled_back`（回退，恢复到上一已批准配方版本）。
  8. **回退写参**：由设备执行服务调用 EAP/RMS 回退到 `recipe_version=v_prev`（配方版本控制保障上一已批准版本可恢复），互锁解除；该回退动作按 §3.4 回退确认要求完整落库记录（回退原因/批准人/原版本→目标版本/执行结果/回退后设备状态与良率恢复情况）。
  9. **审计**：提案/审批/写参/小批/验证/回退每步带 `trace_id`/`event_id` 落审计表（审计日志措施），不可篡改。
  10. **子流程完成 / 异常仍在跟踪**：配方经 `change_rolled_back` 回退至上一稳定版，产线恢复正常，失败经验写入知识库（**未放量**，ramp-up）。本"变更回退"子流程完成，但整条异常事件仍保持在"验证"阶段，直到回退后观察期最终验证通过且人工确认才发 `incident_closed`。
- **验收标注表**：

| 要素 | 内容 |
|------|------|
| 涉及 Agent | 工艺改善与受控变更 Agent（主，improve，仅提交命令）；良率分析（effect_evaluated）、设备执行服务（写参/回退）、制程与设备健康监控（监测小批） |
| 触发事件 | `improvement_proposed` → `human_approval` → `pilot_run_started` → `effect_evaluated`（result=failed）→ `effect_evaluation_approved` → `change_rollback_requested` → `approval_granted` → `change_rolled_back`（回退） |
| 中间判定 | 小批效果验证未达标 → 判定变更失败 → 回退 |
| 人工介入点 | 变更审批人批提案（权限分离）；变更审批人确认回退（回退确认） |
| 最终结果 | 配方经 `change_rolled_back` 回退至上一已批准版本、产线恢复、未放量、失败经验入库；"变更回退"子流程完成，整条异常事件待最终验证通过且人工确认后发 `incident_closed` |

> **验收小结**：5 个案例分别覆盖「设备稳定 / 质量处置 / 良率根因 / 封装质量 / 变更闭环」五类，贯穿 §2-B 补全的工序与 §8 矩阵；每个案例均体现"事件发布-订阅协作 + 标准字段 + 人工介入点 + 安全闭环"，且**每个决策类型只有一个批准或执行责任**、**交互与编排层零决策**；各案例均已体现"子流程完成 ≠ 异常关闭"，整条异常事件须最终验证 + 人工确认后才由编排层发布 `incident_closed`。

> 下接：`API接口设计.md`（五大业务 Agent 如何通过 endpoint 对外暴露）、`架构设计.md`。
