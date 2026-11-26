# 电商 AI Agent — 技术架构方案（项目基准版）

| 项目 | 内容 |
|---|---|
| 文档版本 | v2.1（2026-11-26 补充用户确认的技术实现要求） |
| 架构基准 | **七层链路架构**（用户 → Agent 应用层 → Runtime+Harness → Ontology → 数据系统 → Evaluation → 迭代） |
| 关键决策 | 起步即 3 个专业 Agent；Harness 三项最小实现；Ontology 的 Rules 含 OWL + 动态业务规则；Agent 编排用 langgraph 或自定义实现 |
| 关联文档 | `PRD.md`、`Roadmap.md`、`PM.md`（方法论）、`资料包/`（SDD/TDD 资料） |

---

## 1. 架构总览

### 1.1 七层链路架构（项目基准）

```
用户 / 运营人员
        │
        ▼
AI Agent 应用层
   Supervisor Agent
   ┌──────────────┼──────────────┐
   ▼              ▼              ▼
商品 Agent     订单 Agent     售后 Agent
   │              │              │
   └──────────────┼──────────────┘
                  ▼
Agent Runtime + Harness Layer
   ┌──────────────┼──────────────┐
   ▼              ▼              ▼
Context         Tools          Safety
业务上下文      API / MCP      权限与审批
   │              │              │
   └──────────────┼──────────────┘
                  ▼
Ontology
   ┌────────────┼────────────┐
   ▼            ▼            ▼
Objects    Relationships    Rules
   │            │            │
   └────────────┼────────────┘
                  ▼
数据与业务系统
   ┌──────────────┼──────────────┐
   ▼              ▼              ▼
商品中心       订单中心       库存中心
   ▼              ▼              ▼
支付中心       物流中心       售后中心
                  │
                  ▼
Evaluation / Monitoring
                  │
                  ▼
持续迭代与优化
```

### 1.2 与 PDF 原架构的关系

原 PDF 有两张图：

| 图 | 结构 | 本项选用 |
|---|---|---|
| 全景架构图 | 用户层 / 应用层 / 能力层 / 业务层 / 基础设施层 | ❌ 不作为基准 |
| 完整参考架构（本文七层链路） | Supervisor + 专业 Agent → Runtime+Harness → Ontology → 数据系统 → Evaluation | ✅ **项目基准** |

> v1.0 用的是全景架构图，本版已按用户决策替换为七层链路。

### 1.3 三项关键架构决策（用户 2026-11-26 确认）

| 编号 | 决策 | 含义 | 影响 |
|---|---|---|---|
| AD-01 | 起步即 3 个专业 Agent | Supervisor + 商品/订单/售后 Agent 在 MVP 阶段就建立，不是先单售后再扩 | Roadmap 阶段 2 范围扩大；任务表新增 Supervisor 与商品/订单 Agent |
| AD-02 | Harness 三项最小实现 | 只做 Context / Tools / Safety，不展开 10 模块 | 简化实现；Verification/Recovery 能力需在 Tools 或 Runtime 兜底（见 2.3 风险） |
| AD-03 | Ontology 的 Rules 含 OWL + 动态业务规则 | 语义约束与退货/退款动态规则统一放在 Ontology 层 | **与 PDF 原文"两类规则分开设计"不同，属主动偏离**（见 2.5 风险） |

---

## 2. 核心模块设计

### 2.1 AI Agent 应用层

#### 2.1.1 Supervisor Agent（起步即建）

| 职责 | 说明 |
|---|---|
| 意图识别 | 判断用户/运营人员任务属于哪个业务域 |
| 任务拆解 | 把跨领域任务拆成子任务（如"本周可能缺货的重点商品 + 补货建议"） |
| 分派 | 把子任务分给商品 / 订单 / 售后 Agent |
| 结果汇总 | 汇总各 Agent 结果，组织成统一回答 |
| 冲突仲裁 | 多 Agent 结论冲突时按规则裁决或转人工 |

#### 2.1.2 三个专业 Agent

| Agent | 核心职责 | 典型问题 | 工具权限边界 |
|---|---|---|---|
| 商品 Agent | 商品信息、SKU 属性、类目与质量检查 | "SKU-1001 是哪个商品？" | 只读商品中心；无退款/支付权限 |
| 订单 Agent | 订单查询、销售趋势、履约异常 | "订单 A1024 什么状态？" | 只读订单中心；无资金操作权限 |
| 售后 Agent | 退货判定、退款执行、客户投诉 | "A1024 可以退货吗？" | 可调用售后写工具；资金操作受 Safety 约束 |

**权限原则**：每个 Agent 有明确职责与工具权限。商品 Agent 不需要退款权限，订单 Agent 不动支付系统。Ontology 提供统一 SKU 标识，确保跨 Agent 语义一致。

### 2.2 Agent Runtime

管理 Agent 运行环境与任务生命周期：

- Agent 实例创建与销毁；
- 任务状态机：创建 → 运行 → 等待审批 → 完成 / 失败 / 转人工；
- 工具调用调度与资源分配；
- 状态持久化（PostgreSQL）；
- **兜底职责（因 AD-02）**：任务超时/重试的 Recovery、执行结果的 Verification、异常转人工——这些虽不在 Harness 三项内，但必须有归属，否则资金操作会缺安全约束。

### 2.3 Harness Layer（三项最小实现，AD-02）

| 模块 | 职责 | 实现要点 |
|---|---|---|
| Context | 提供订单、商品、客户等业务上下文 | 统一查询接口 `get_order_context`；跨 Agent 共享会话上下文 |
| Tools | 管理业务 API、MCP 工具；执行任务；获取返回结果 | 工具调用登记、幂等控制、结果校验（原 Execution/Observation/Verification 的能力在此兜底） |
| Safety | 权限校验、风险控制与审批；异常恢复与转人工 | 写操作前置校验；越权拦截；异常分类处理（原 Recovery 的能力在此兜底） |

**Runtime 与 Harness 的分工**：Runtime 管"跑起来"（实例、状态、调度）；Harness 管"按预期做完"（上下文、工具、权限）。

> **风险标注（AD-02）**：PDF 的 10 模块中，Goal/Planning/Execution/Observation/Verification/Recovery/Evaluation 未独立成层。若 Tools 与 Safety 不承担兜底，会丢失：执行结果复查、幂等恢复、动态规则校验。建议至少在 Tools 内实现 Verification + Recovery 的最小闭环。

### 2.4 Ontology（Objects / Relationships / Rules，AD-03）

#### 2.4.1 Objects（业务对象）

10 类核心对象：Customer、Product、SKU、Order、OrderItem、Payment、Inventory、Shipment、Return、Refund。字段级定义见 `资料包/02-数据字典与字段映射.md`。

#### 2.4.2 Relationships（关系）

```
Customer ──owns──> Order ──hasItem──> OrderItem ──referencesSKU──> SKU ──belongsTo──> Product
                     │                     └── SKU ──对应──> Inventory
                     ├──hasPayment──> Payment
                     ├──hasShipment──> Shipment
                     └──hasReturn──> Return ──hasRefund──> Refund
```

#### 2.4.3 Rules（含 OWL + 动态业务规则，AD-03）

| 规则类型 | 内容 | 示例 |
|---|---|---|
| OWL 语义约束 | 类、对象属性、类型约束、逻辑语义 | `Order hasItem some SKU`；`SKU belongsTo Product` |
| 动态业务规则 | 退货资格、退款金额、期限、审批阈值 | R-RET-01~10、R-REF-01~07、R-ESC-01~05（见 `资料包/03-状态机与业务规则.md`） |

统一查询服务示例：

```python
def get_order_context(order_id: str):
    return {
        "order":    order_service.get_order(order_id),
        "items":    order_service.get_order_items(order_id),
        "shipment": logistics_service.get_shipments(order_id),
        "payment":  payment_service.get_payments(order_id),
        "returns":  aftersale_service.get_returns(order_id),
        "rules":    rule_service.get_applicable_rules(order_id),
    }
```

> **风险标注（AD-03）**：PDF 原文明确"OWL 擅长表达概念关系、类型约束和逻辑语义；订单是否超退款期、退款金额有没有超过实付金额这类动态业务判断，通常还得靠业务规则引擎或应用程序来执行。这两类规则应该分开设计。"
>
> 本项目选择把两类规则统一放在 Ontology 层，是**主动偏离**。需注意：
> 1. 动态规则变更频繁，语义约束稳定，同层管理要保证版本隔离；
> 2. 动态规则执行必须有确定性实现（程序/rule engine），不能交给 LLM 推断；
> 3. 规则版本要随审计记录一起持久化，便于追溯。
>
> 若后续出现规则冲突或版本管理困难，可拆出独立规则服务（退回 PDF 建议）。

### 2.5 Evaluation / Monitoring

- 业务指标：AI 独立解决率、订单查询准确率、退货规则准确率、退款处理准确率、人工接管率；
- 系统指标：Tool Calling 成功率、端到端成功率（核心）、P95 延迟、异常恢复率、权限拦截准确率；
- 以**端到端成功率**为准：工具都调成功但没办成退货申请，任务仍算失败；
- 监控看板 + 告警 + 灰度达标判断。

---

## 3. 关键数据流

### 3.1 退货判定与申请

```
用户提问
  → Supervisor 识别为售后域，分派售后 Agent
  → 售后 Agent Context 拉取订单上下文（Ontology Objects/Relationships）
  → Ontology Rules 判定退货资格（R-RET 系列 + OWL 约束）
  → Tools 调用退货工具
  → Safety 校验权限、审批要求
  → 创建退货申请
  → Evaluation 记录结果
```

### 3.2 跨 Agent 任务：补货建议

```
运营人员："本周可能缺货的重点商品 + 补货建议"
  → Supervisor 拆解任务
  ├→ 商品 Agent：查 SKU 属性与商品质量
  ├→ 订单 Agent：查销售趋势
  └→ 售后 Agent / 库存查询：查退货与库存异动
  → Ontology 统一 SKU 标识，确保三个 Agent 说的是同一个商品规格
  → Supervisor 汇总 → 生成建议 → Safety 校验预算与规则 → 人工审批 → 采购系统
```

### 3.3 退款任务执行链（Tools + Safety 兜底）

```
Goal（Runtime 任务实例）
  → Context：获取客户和订单上下文
  → Tools：查询支付和售后记录（Observation 兜底）
  → Ontology Rules：规则判定
  → Safety：权限校验、金额与状态检查（Verification 兜底）
  → Tools：调用退款接口（幂等）
  → Safety：复查执行结果；超时先查原请求状态（Recovery 兜底）
  → Runtime：Finish，记录结果并反馈用户
```

---

## 4. 数据与业务系统

| 系统 | 提供能力 | 主要消费 Agent |
|---|---|---|
| 商品中心 | 商品、SKU、类目 | 商品 Agent |
| 订单中心 | 订单、明细、状态 | 订单 Agent、售后 Agent |
| 库存中心 | 可用/锁定库存、仓库 | 商品 Agent（补货场景） |
| 支付中心 | 支付状态、退款接口 | 售后 Agent |
| 物流中心 | 运单、签收状态 | 售后 Agent、订单 Agent |
| 售后中心 | 退货申请、退款记录 | 售后 Agent |

跨系统 ID 映射（如 `sku_id` ↔ `sku_code`）由 Ontology 统一处理，见 `资料包/02`。

---

## 5. 技术实现要求（硬性约束，用户 2026-11-26 确认）

以下 8 项为项目**指定技术栈**，实现时不得随意替换；如需变更须走 ADR 记录。

| 技术模块 | 推荐技术 | 作用 |
|---|---|---|
| 前端 | React + Vite | 用户交互界面 |
| UI | Tailwind CSS | 页面样式 |
| 后端 | Python + FastAPI | 业务服务 |
| 实时通信 | WebSocket | 对话与任务状态更新 |
| 大模型 | Qwen / DeepSeek | 意图理解和任务规划 |
| Agent | **langgraph 或自定义实现** | 工具调用与任务组织 |
| 数据库 | PostgreSQL | 会话、任务及业务记录 |
| AI Coding | Claude Code / Codex | 辅助开发与测试 |

### 5.1 与 PDF 技术选型的差异

| 模块 | PDF 原文 | 本项目（用户指定） | 说明 |
|---|---|---|---|
| Agent 编排 | LangChain | **langgraph 或自定义实现** | 本项目是 Supervisor + 3 个专业 Agent 的**有状态编排**，LangGraph 的状态图 / 条件边 / Checkpoint 比 LangChain 的链式调用更贴合；用户明确指定，以本项目为准 |

> LangGraph 是 LangChain 团队出品的有状态多 Agent 编排库，与 LangChain 不是同一个东西。此处按用户要求以 **langgraph** 为准；PDF 中的 "LangChain" 保留在 `PM.md` 的图片识别原文里，不作为项目约束。

### 5.2 项目补充技术（不在上述 8 项内，为实现七层架构所需）

| 层次 | 技术 | 说明 |
|---|---|---|
| Ontology | RDFLib → Jena/Fuseki | Objects / Relationships / Rules（OWL + 动态） |
| 工具接入 | 业务 API / MCP | 连接六个业务系统 |
| 规则执行 | 确定性规则引擎 / 程序 | 动态规则不交给 LLM 推断（见 2.4.3 风险标注） |
| 任务状态与审计 | PostgreSQL | 在指定数据库内建表，不引入额外存储组件 |

---

## 6. 安全与合规

| 风险 | 机制 |
|---|---|
| 越权访问 | 用户身份绑定 + 数据隔离 + Safety 前置校验 |
| 重复资金操作 | 幂等键 + 状态机 + 超时先查原请求状态 |
| 错误退款 | 执行后复查（Tools/Safety 兜底 Verification） |
| 特殊/争议订单 | 强制转人工审批 |
| 规则合规 | 内部规则不得排除法定权利【需法务确认】 |
| 不可追溯 | 工具调用、状态、异常、审批、规则版本全量审计 |
| 模型臆测 | 动态规则由 Ontology Rules 确定性执行，不交给模型 |

> 企业级上线必须保留人工接管能力与完整审计记录。

---

## 7. 部署与运营

### 7.1 灰度发布

```
电商客服系统
  ├─ 95% 原有流程
  └─ 5%  AI Agent
       ↓ 监控业务 + 系统指标
       ↓ 达标判断
   逐步扩量 / 暂停回滚
```

### 7.2 监控重点

订单查询准确率、售后处理成功率、退款异常率、系统响应时间、端到端成功率、权限拦截率、人工接管率。

### 7.3 回滚触发

错误退款、权限问题、业务指标明显下滑 → 暂停扩量并按预案回滚。

---

## 8. 架构决策记录（ADR）

| 编号 | 决策 | 备选方案 | 理由 | 状态 |
|---|---|---|---|---|
| AD-01 | 起步即 3 个专业 Agent | 先单售后再扩 | 用户确认；目标态直接作为起步态 | 已确认 |
| AD-02 | Harness 三项最小实现 | 展开 PDF 的 10 模块 | 简化实现；Verification/Recovery 在 Tools/Safety 兜底 | 已确认（带风险） |
| AD-03 | Ontology Rules 含 OWL + 动态规则 | 两类规则分开 | 用户确认；统一在 Ontology 层管理 | 已确认（偏离 PDF，带风险） |
| AD-04 | 七层链路图替换五层全景图 | 两图并存 | 用户确认 | 已确认 |
| AD-05 | Agent 编排用 langgraph 或自定义实现 | LangChain（PDF 原文） | 用户明确指定；Supervisor + 3 Agent 的有状态编排更适配 LangGraph 状态图与 Checkpoint | 已确认（偏离 PDF 技术选型） |

---

## 9. 待落地的技术决策

以下仍需业务/技术拍板，见 `待确认问题清单.md` 与 `资料包/09-待确认项建议口径.md`：

1. 三个 Agent 的具体工具权限边界；
2. 业务系统开放 API 的范围与数据权限；
3. 退货政策权威来源、特殊商品清单、规则版本机制；
4. 评估指标阈值与观察周期；
5. 灰度比例、回滚条件与人工接管 SLA；
6. Agent 编排最终选 langgraph 还是完全自研（用户给定二选一，建议阶段 1 原型时拍板）。
