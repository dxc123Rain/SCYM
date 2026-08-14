# 智能芯片良率分析平台 · 开发 TODO 清单

> 本清单依据 `智能芯片良率分析平台_开发计划.md` 生成，与对话内任务系统（任务面板）中的 **#1–#18** 一一对应。
> 生成日期：2026-08-13（已重排：原 #7–#33 历史任务清除，重新从 #1 编号）
> 配套文档：`智能芯片良率分析平台_开发计划.md`（同目录）

---

## 进度总览

| 状态 | 数量 | 说明 |
|------|------|------|
| 🟡 进行中 | 1 | #1 安装阶段1依赖（当前唯一阻塞点） |
| ⚪ 待办 | 17 | 阶段1剩余 5 项 + 阶段2~6 + 文档对齐 + 推广 |
| ✅ 已完成 | 0 | 芯片项目任务尚未交付 |

**推进顺序**：阶段1（缺陷诊断 MVP）→ 阶段2（诊断接入根因+图谱）→ 阶段3（良率预测与优化）→ 阶段4（产线问答+NL2SQL+三层记忆）→ 阶段5（实时监控含根因）→ 阶段6（工艺改进落地闭环）；文档对齐与 GitHub 引流为跨阶段常驻项。

---

## 阶段1 · 缺陷识别 MVP（当前重点）

### #1 安装阶段1运行依赖到 venv（🟡 in_progress）
- **目标**：解锁当前最大阻塞。代码能编译但跑不起来，因为 `venv`（虚拟环境，隔离的 Python 运行小房间）里依赖根本没装上（`import torch` 直接报错）。
- **关键动作**：用 `venv/Scripts/pip` 安装 `requirements.txt`，包含 torch（深度学习框架，CPU 版）、FastAPI（Python 网页接口框架）、uvicorn（ASGI 服务器，让接口跑起来）、Streamlit（快速搭网页看板的 Python 库）、Plotly（交互式画图库）、numpy/pandas（数据处理库）、Pillow（图片处理库）、matplotlib（画图库）。走代理 `http://127.0.0.1:7897` 加速 torch 下载（约 190MB）。
- **验收**：`venv/Scripts/python.exe -c "import torch, fastapi, streamlit"` 不报错。

### #3 合成数据跑通 CNN 训练
- **目标**：让缺陷识别模型在合成数据上先跑通，拿到可用权重。
- **关键动作**：运行 `src/models/defect_cnn/train.py`，调用 `wafer_loader.generate_dataset()`（合成晶圆图生成器，没真数据时造同格式 9 类缺陷图）训练 `DefectCNN`（卷积神经网络，专门认图的 AI），保存 `best_model.pt`（模型权重文件）。
- **验收**：训练脚本跑完并打印 train/val 准确率（合成数据下应很快到高准确率）。

### #4 跑通缺陷推理链路
- **目标**：把"晶圆图 → 缺陷类别 + 置信度"这条线打通。
 - **关键动作**：运行 `src/models/defect_cnn/infer.py` 载入权重；`agents/diagnosis/agent.py`（兼容旧 `defect_detection`）调 infer 返回 `AgentOutput`，包含四项决策指标、审批状态和证据链，统一经 `common/response.py` 包装成标准响应。
- **验收**：输入一张晶圆图矩阵 → 输出 9 类概率 + 最高类 + 四项决策指标（model_confidence）。

### #7 conhost 启动 FastAPI 验证接口
- **目标**：把模型包成网页接口，能用 HTTP 请求调用。
- **关键动作**：用 **conhost**（Windows 控制台宿主，普通系统程序，能弹出真实命令窗口）真实窗口启动 `uvicorn src.api.main:app --reload`（任务栏可见图标，禁止后台静默）。验证 `POST /defect/classify`（分类接口）接收晶圆图矩阵返回缺陷类型 + 置信度。
- **验收**：用 curl 或前端发图 → 接口返回正确 JSON。

### #2 conhost 启动 Streamlit 看板
- **目标**：做出人能直接看的网页 demo。
- **关键动作**：用 conhost 真实窗口启动 `streamlit run src/frontend/app.py`。验证：生成/上传晶圆图 → Plotly 热力图（把晶圆像素画成彩色热图）+ 分类结果 + 置信度可视化。
- **验收**：网页打开，上传图后能看见热力图与分类结论。

### #6 （可选）接入 WM-811K 真数据
- **目标**：用真实公开数据集替换合成数据，提升模型真实泛化能力。
- **关键动作**：写 `scripts/download_wm811k.py` 带断点续传放到 `data/wm811k/`；实现 `WaferWM811KLoader.load()` 读取 `.npz` 按 `DEFECT_CLASSES` 返回 `(images, labels)`，上层零改动切换。
- **验收**：真数据可加载并喂给同一套训练脚本。
- **注**：不阻塞 demo，阶段1 完成可先交付。

---

## 阶段2 · 诊断接入根因 + 因果图谱（GraphRAG）

### #10 安装 Neo4j + 编写 neo4j_client
- **目标**：搭好"关系网络"存储底座。
- **关键动作**：本地或 Docker 启动 **Neo4j**（图数据库，专门存"谁导致谁"的关系网）；编写 `src/db/neo4j_client.py` 封装 Driver（驱动，连接数据库的桥梁）连接与 **Cypher**（Neo4j 的查询语言）执行。
- **验收**：能连上 Neo4j 并创建/查询测试节点。

### #12 构建因果图谱（根因能力，被诊断/监控复用）
- **目标**：让 AI 能"顺藤摸瓜"找出缺陷根因，作为诊断/监控 Agent 的内部能力（不再独立成 Agent）。
- **关键动作**：`src/knowledge_graph/` 用芯片工艺经验建"工艺→设备→材料→缺陷"因果图谱（schema + builder + query）；根因查询被 `agents/diagnosis` 与 `agents/monitor` 内部复用（返回根因排序 + 置信度 + 证据链）。
- **验收**：诊断 Agent 输入"甜甜圈缺陷" → 输出最可能根因（如光刻对准偏移）+ 证据链。

---

## 阶段3 · 良率预测 + ML（回归）

### #9 编写工艺参数加载 + 模拟数据脚本
- **目标**：准备好回归模型要吃的"菜"（训练数据）。
- **关键动作**：`src/data_ingestion/param_loader.py` 加载工艺参数（CSV/MySQL）；用芯片工艺经验写模拟生成脚本，产出温度/压力/转速等参数 + 良率标签（范围合理、加噪声模拟真实波动）。
- **验收**：生成数据分布合理、可直接喂给回归模型。

### #11 训练良率回归模型 + 良率预测与优化 Agent
- **目标**：输入工艺参数，预测这条线能出多少良品，并给出优化方向。
 - **关键动作**：`src/models/yield_regressor/`（XGBoost / LightGBM / 神经网络三选一）训练；`src/agents/yield_agent/`（良率分析与根因定位 Agent）调模型输出预测良率% + 四项决策指标 + 关键影响因素排序 + **优化方向（如"降温 5°C 预计 +1.2% 良率"）**；`src/api/agents.py` + `src/frontend/app.py`。优化方向直接作为工艺改善与受控变更 Agent 的输入。
- **验收**：输入工艺参数 → 输出良率预测 + 四项决策指标 + 优化建议。

---

## 阶段4 · 产线问答 + NL2SQL（自然语言转 SQL 查询）+ 三层记忆

### #14 实现 NL2API 意图识别 + 路由编排
- **目标**：让一句话自动找到该交给哪个 Agent。
- **关键动作**：`src/nl2api/intent_detector.py`（把用户话分到 5 类业务 Agent 意图 defect/yield/anomaly/improve/qa + 闲聊）+ `nl2sql.py`（自然语言 → SQL 查 MySQL）；`src/orchestrator/router.py`（路由器，接收意图分发对应 Agent 并汇总置信度）。
- **验收**：给定一句问话 → 正确路由到目标 Agent。

### #13 搭建向量存储 + RAG + 三层记忆
- **目标**：给 AI 配"资料库"和长期记性，防止胡说、记住上下文。
- **关键动作**：`src/vector_store/`（embedder 文本/图像 → 向量（一串数字，用来比相似度）+ milvus_ops 增删查）存报告/晶圆特征；`src/rag/`（检索增强生成，先查资料再答）先检索再生成；`src/memory/` 三层记忆（会话存 Redis / 项目存 MySQL / 长期存 Milvus+Neo4j）。
- **验收**：能向量检索资料 + 跨轮次记住上下文。

### #15 产线问答 Agent + 对话接口/页面
- **目标**：做出能答专业问题的聊天入口。
- **关键动作**：`orchestrator/qa.py`（**qa 门面，非独立 Agent**）调 nl2api+rag+memory 答专业问题并路由到业务 Agent；`api/chat.py`（统一对话入口 → orchestrator）+ `api/qa.py`；`frontend/pages/qa_page.py` 聊天界面 + 图表。
- **验收**：问"上周 3 号线良率趋势" → 返回自然语言答案 + 图表 + 四项决策指标。

---

## 阶段5 · 实时监控（含根因）+ 实时预警

### #16 安装 Redis + 异常检测模型 + 实时监控 Agent（含根因）
- **目标**：实时盯产线参数，异常立刻报警，并顺带追根因。
- **关键动作**：本地或 Docker 启动 **Redis**（缓存数据库，加速读取/存实时参数）；`src/models/anomaly_detector/`（Isolation Forest 孤立森林 / AutoEncoder 自编码器）训练推理；`src/agents/monitor/` 订阅 Redis 实时参数 → 调检测器 → 阈值判断 → 内部调 knowledge_graph 追根因；`api/monitor.py`。
- **验收**：输入实时参数 → Normal（正常）/Warning（警告）/Critical（严重）+ 异常参数列表 + 根因。

### #17 实时预警看板（dashboard）
- **目标**：阶段5 收尾大屏。
- **关键动作**：`frontend/dashboard.py`（或 `frontend/app.py` 总览页）实时刷新产线参数，异常参数红色标记，整合五大端到端 Agent 总览。
- **验收**：看板能实时显示参数与告警状态。

---

## 阶段6 · 工艺改进落地闭环（Experiment + ChangeEval 合并）

### #18 工艺改善与受控变更 Agent（实验+变更+机器控制）
- **目标**：把"实验室更优工艺"变成"机器真改参数、良率真提升"的完整闭环。
- **关键动作**：`src/agents/improve/`（工艺改善与受控变更 Agent，agent.py + doe.py 实验设计 + change_control.py 变更工单/人工确认/MES接口）；接收 Yield Agent 优化方向或人工输入 → DOE 实验设计 → 执行/仿真验证 → 生成变更提案（含风险路径+回退预案，状态=待人工确认）→ **人工检测确认**（manager/admin 权限）→ **控制机器变更工艺参数** → 闭环回流监控/预测验证良率提升；`api/improve_api.py` + `frontend/pages/improve_page.py`。
- **验收**：输入优化方向 → 输出实验方案 + 验证结论 + 变更工单；人工确认后机器参数变更成功，良率对比提升。
- **安全红线**：机器变更必须人工二次确认，Agent 只生成工单，绝不直接下发设备写指令。

---

## 跨阶段常驻项

### #5 每阶段完成推 GitHub + 引流
- **目标**：提升 GitHub 关注度（已固化规则，必须做）。
- **关键动作**：每完成一个阶段 → 更新 README 进度 → `git push` 到 `dxc123Rain/SCYM` → 补仓库 Description+Topics（⚙️ Settings）→ 发微博（weibo.com/u/7748142401）+ 领英（英文）引流，文案复用 `推广文案.md`。
- **验收**：阶段成果已 push 且外部平台已发。

### #8 对齐 PRD 目录结构 app/→src/
- **目标**：消除文档与代码的偏差。
- **关键动作**：PRD §四写的是 `app/` 布局，实际代码是 `src/`（用户曾确认建子目录）。把 PRD 目录结构节改为 `src/` 或加注"已改用 src/ 布局"；同时核对 MinIO 是否需纳入（阶段1 不需要）。
- **验收**：PRD 目录与真实代码一致。

---

## 备注
- 任务系统编号连续 #1–#18（#18 为本次新增的工艺改进落地 Agent；原 #7–#33 历史任务已清除）。
- 所有"启动应用"动作均用 conhost 真实窗口（任务栏可见图标），严禁后台静默进程绕过。
- 每完成一项，在任务系统勾掉对应编号，并在阶段收尾时 git push + 引流。
