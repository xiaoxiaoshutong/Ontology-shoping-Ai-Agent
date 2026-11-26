# 电商 AI Agent · 项目脚手架

基于《从 0 到 1 构建企业 Agent》方法论落地的可运行工程骨架。当前版本 **v0.1.0（脚手架）**。

## 快速开始

### 1. 后端

```bash
cd backend
python3 -m venv .venv && source .venv/bin/activate
pip install -r requirements.txt
cp .env.example .env
uvicorn app.main:app --reload --port 8000
```

打开 <http://localhost:8000/health> 应返回 `{"status":"ok", ...}`。
默认 **不连数据库、不调模型**：工具层用 Mock 数据，LLM 无 Key 时自动降级为关键词路由。

### 2. 前端

```bash
cd frontend
npm install
npm run dev
```

打开 <http://localhost:5173>。Vite 已把 `/api` 与 `/ws` 代理到 8000 端口。

### 3. 试几个问题

| 输入 | 预期链路 |
|---|---|
| `订单 A1024 可以退货吗？` | Supervisor → 售后 Agent → 退货判定 → 创建退货申请 |
| `查一下订单 A1024 的状态` | Supervisor → 订单 Agent → query_order |
| `SKU-1001 的库存和销售趋势，要不要补货` | Supervisor → 商品 Agent + 订单 Agent（跨领域） |
| `我要转人工客服` | Supervisor → 售后 Agent → create_ticket |

其他边界订单：`A1025` 未签收、`A1026` 超期、`A1027` 特殊商品、`A1028` 大额审批、`A1029` 已有退货申请、`A1030` 法定权益转人工。

> Mock 模式每次请求前自动重置状态，所以 `A1024` 每次都是可退的干净场景。要观察 R-RET-06「已有退货申请」拦截，直接用 `A1029`（初始就带待处理申请）。真实系统接入后此重置逻辑不生效。

## 架构映射

七层链路架构 → 代码位置：

| 架构层 | 实现 |
|---|---|
| AI Agent 应用层 | `backend/app/agents/` — supervisor + product/order/aftersales 三个节点 |
| Agent Runtime | `backend/app/agents/graph.py` — LangGraph StateGraph、领域队列流转 |
| Harness · Context | `backend/app/harness/context.py` — 统一上下文查询 |
| Harness · Tools | `backend/app/harness/tools.py` — 6 个业务工具 + 幂等 |
| Harness · Safety | `backend/app/harness/safety.py` — 权限、审批、转人工 |
| Ontology · Objects | `backend/app/ontology/objects.py`、`backend/app/models/entities.py` |
| Ontology · Rules | `backend/app/ontology/rules.py` — R-RET/R-REF/R-ESC 确定性规则 |
| 数据与业务系统 | `backend/app/harness/mock_data.py`（Mock）→ 后续替换为真实 API/MCP |
| Evaluation | `backend/app/api/websocket.py` 的 trace 事件 → 后续接监控看板 |

## 技术栈

React + Vite · Tailwind CSS · Python + FastAPI · WebSocket · Qwen / DeepSeek · **LangGraph** · PostgreSQL · Claude Code / Codex。

Agent 编排采用 langgraph，是对 PDF 原文 LangChain 的主动偏离，理由见 `Architecture.md` AD-05。

## Mock 边界（重要）

脚手架里以下内容是**合成的**，不是真实业务数据：

- 订单 / 商品 / 库存 / 物流 / 退款数据（`mock_data.py`，以 A1024 为种子）；
- 退货政策期限 7 天、自动审批阈值 1000 元（建议值，待业务确认）；
- 退款执行写内存字典，幂等键用 `set` 模拟；
- 无 API Key 时的意图分类走关键词规则。

**接真实系统的改动点**：替换 `ContextLoader` 的数据源为商品/订单/物流中心的 API 或 MCP 调用，规则引擎与 Agent 代码不用改。填 `.env` 的 `LLM_API_KEY` 即切换到真实模型。真实政策、接口、账号见 `待确认问题清单.md` 与 `资料包/09-待确认项建议口径.md`。

## 测试

```bash
cd backend
pytest -q            # 完整测试（19 例）
python smoke_test.py # 无 pytest 依赖的直接验证（23 项断言，受限环境可用）
```

覆盖规则引擎、Agent 编排、API 冒烟；`smoke_test.py` 不需要临时目录，适合受限环境快速自检。

## 目录结构

```
backend/
  app/
    agents/     # Supervisor + 3 Agent + LangGraph 图
    harness/    # Context / Tools / Safety / Mock 数据
    ontology/   # Objects / Rules（确定性规则引擎）
    models/     # SQLAlchemy ORM 与数据库连接
    llm/        # OpenAI 兼容客户端（Qwen / DeepSeek）
    schemas/    # Pydantic 请求响应
    api/        # HTTP + WebSocket
  tests/
frontend/
  src/components/  # 聊天面板、消息气泡、任务状态
  src/hooks/       # WebSocket 客户端
```

## 关联文档

`PM.md`（方法论归纳）· `PRD.md`（需求）· `Roadmap.md`（分期）· `Architecture.md`（七层架构与 ADR）· `资料包/`（SDD 规格卡、数据字典、状态机与规则、TDD 场景与 Fixture、任务拆分表）。

## 下一步

1. 拍板 `待确认问题清单.md` 的 5 项决策；
2. 把 Mock 数据源替换为真实业务系统 API / MCP；
3. 填入真实退货政策与特殊商品清单，替换建议值；
4. 按 `资料包/05-TDD测试策略与场景集.md` 补齐 CI 门禁与真实系统复验。
