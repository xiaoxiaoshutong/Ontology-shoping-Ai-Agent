# 企业级电商 Agent 产品分析（PM 归纳）

> 来源：`/Users/hu/Documents/从0到1构建企业Agent.pdf`（共 23 页）
> 整理日期：2026-11-26
> 说明：本文从产品经理视角归纳原文的核心观点、业务需求、能力拆解、技术架构、交付流程与评估体系；附录 A 为 PDF 中 7 张图片的识别原文。

---

## 1. 项目概述

### 1.1 一句话定义

构建一个从电商售后场景起步、能查询真实业务数据、按规则执行操作、异常可人工接管的**企业级电商 AI Agent**，并逐步扩展为覆盖商品、营销、库存、订单、物流的运营智能体系统。

### 1.2 项目背景

- 企业的业务数据分散在订单中心、商品中心、物流系统、支付系统和售后系统，各系统字段、编码、业务口径不一致。
- 传统客服大量处理订单查询、退货判断、退款进度等重复问题，人力成本高、响应慢。
- 单个大模型无法直接读懂企业业务语义，也不能独自保证资金操作、权限审批与异常恢复的安全。

### 1.3 核心价值

| 维度 | 价值 |
|---|---|
| 业务语义统一 | 用 Ontology 统一商品、订单、库存、支付、物流、售后的对象与关系，消除系统差异 |
| 任务自动执行 | Agent 理解意图、调用工具、组织流程，从“人找货”变为“货找人” |
| 安全可控 | 查询与资金操作分离，敏感操作有权限校验、规则判断、人工审批与审计记录 |
| 持续迭代 | 以 Evaluation 度量业务结果，以灰度发布和监控驱动优化 |

### 1.4 产品目标（建议作为 OKR 起点）

1. 用户用自然语言提出订单/售后问题，Agent 能准确定位业务对象并返回真实数据。
2. 用户申请退货/退款，Agent 能按政策规则判断资格并执行，异常场景转人工。
3. 建立可复用的 Ontology、工具层与 Harness，支撑从售后 Agent 扩展到 Multi-Agent 运营系统。
4. 上线后具备完整评估、灰度、回滚、人工接管与审计能力。

### 1.5 非目标（边界）

- 不追求让模型自行推测业务政策；`is_returnable`、`is_expired` 等必须由正式业务规则/政策服务实现。
- 不假定一个订单只对应一个 SKU、一条物流或一笔退款；需支持拆单、部分发货、部分退款、多包裹、多仓库。
- 不用内部规则排除法定消费者权益。

---

## 2. 目标用户与角色

| 角色 | 典型诉求 |
|---|---|
| 终端消费者 | 查询订单/物流/退款进度，申请退货退款，异常时转人工 |
| 客服人员 | 减少重复问答，获得结构化上下文，处理争议与升级工单 |
| 运营人员 | “看本周可能缺货的重点商品，并给补货建议”等跨领域复杂任务 |
| FDE / 实施团队 | 快速调研、原型、开发、评估、上线，交付可用可运营的系统 |
| 业务/合规负责人 | 权限、审批、退款金额、消费者权益与审计可追溯 |

---

## 3. 核心业务场景与流程

### 3.1 MVP 场景：电商售后 Agent

原文给出的业务需求拆解（Agent 需完成的 8 步）：

1. 根据用户身份找到对应订单；
2. 检查订单是否已经完成支付；
3. 查询商品和 SKU 信息；
4. 获取物流签收记录；
5. 查询该商品适用的退货政策；
6. 检查是否已经存在售后申请；
7. 按规则判断能不能退；
8. 创建售后申请，必要时转人工审核。

### 3.2 退货判定示例（订单 A1024）

演示数据：`order_status=COMPLETED`、`payment_status=PAID`、`sku_id=SKU-1001`、`delivery_status=SIGNED`、`return_status=NOT_APPLIED`、`refund_status=NONE`。

Agent 执行链路：

```
用户提问 → 意图识别 → 选择业务查询工具 → Ontology Query Service
→ 查询 Customer/Order/SKU → 获取支付、物流、售后信息 → 业务规则引擎
→ 返回判断结果 → Agent 组织回答 → 必要时创建售后申请
```

规则伪代码（由业务政策服务实现，不由模型推测）：

```python
def check_return_eligibility(order, product, policy):
    if order.payment_status != "PAID":        return False, "订单尚未完成支付"
    if order.delivery_status != "SIGNED":     return False, "订单尚未签收"
    if not policy.is_returnable(product):     return False, "商品不符合退货政策"
    if policy.is_expired(order):              return False, "已超过适用退货期限"
    if order.has_pending_return:              return False, "订单已有退货申请"
    return True, "满足当前退货申请条件"
```

检查通过后调用 `create_return`；若涉及退款金额、特殊商品或争议订单，按企业审批规则继续流转。

---

## 4. 需求拆解：业务功能 → Agent 任务 → 工具

| 业务功能 | Agent 要完成的任务 | 对应业务工具 |
|---|---|---|
| 订单查询 | 查询订单金额、状态和明细 | `query_order` |
| 物流查询 | 查询包裹和签收状态 | `query_logistics` |
| 商品查询 | 获取商品和 SKU 信息 | `query_product` |
| 退款查询 | 查询退款金额和进度 | `query_refund` |
| 退货申请 | 检查条件并创建退货申请 | `create_return` |
| 人工转接 | 整理上下文并创建客服工单 | `create_ticket` |

工程设计要求（原文）：

1. 前后端分离；
2. 业务工具独立封装；
3. 查询操作与资金操作分离；
4. 所有敏感操作必须经过权限检查；
5. 退款操作支持幂等控制；
6. 为核心业务流程编写测试；
7. 记录工具调用、执行状态和异常信息。

---

## 5. 产品架构与技术选型

### 5.1 开发技术组合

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

> **项目技术约束（用户 2026-11-26 确认）**：Agent 层采用 **langgraph 或自定义实现**，替代 PDF 原文的 LangChain。理由是本项目为 Supervisor + 3 专业 Agent 的有状态编排，LangGraph 更贴合。详见 `Architecture.md` 第 5 节与 AD-05。此处为项目口径，附录 A 图片 2 保留 PDF 原文。

### 5.2 全景架构（五层）

1. **用户层（多渠道触达）**：APP/小程序、电商官网、社交媒体、内容平台、线下门店、智能硬件。
2. **Agent 应用层（智能体矩阵）**：购物助手、营销助手、客服助手、店铺运营助手。
3. **Agent 能力层（核心能力中台）**：
   - 感知与理解：多模态理解（文本/图像/语音）、意图识别（问题/目的/行为）；
   - 决策与规划：任务规划（复杂任务拆解）、策略决策（个性化策略选择）；
   - 执行与行动：工具调用（搜索/推荐/下单）、流程执行（多系统协同）；
   - 记忆与学习：用户记忆（偏好/历史/生命周期）、持续学习（效果优化/策略迭代）。
4. **电商业务层（业务底座）**：商品中心、交易中心、营销中心、服务中心、内容中心。
5. **基础设施层（技术底座）**：大模型、数据平台、云计算、MLOps、安全合规。

### 5.3 统一查询服务示例

```python
def get_order_context(order_id: str):
    order    = order_service.get_order(order_id)
    items    = order_service.get_order_items(order_id)
    shipment = logistics_service.get_shipments(order_id)
    payment  = payment_service.get_payments(order_id)
    returns  = aftersale_service.get_returns(order_id)
    return {"order": order, "items": items, "shipment": shipment,
            "payment": payment, "returns": returns}
```

生产环境可进一步抽象为 Ontology 查询层，统一对象访问与关系遍历，Agent 只调一个工具即可拿到订单上下文。

---

## 6. Ontology 业务知识模型

### 6.1 电商核心业务本体

| Ontology Object | 核心属性 | 业务关系 |
|---|---|---|
| Customer | customer_id、等级、状态 | 拥有订单 |
| Product | product_id、名称、类目 | 包含 SKU |
| SKU | sku_id、规格、价格 | 对应商品、库存 |
| Order | order_id、金额、状态 | 包含订单明细 |
| OrderItem | 数量、成交价 | 关联 SKU |
| Payment | 支付金额、支付状态 | 对应订单 |
| Inventory | 可用库存、锁定库存 | 对应 SKU、仓库 |
| Shipment | 运单号、物流状态 | 对应订单 |
| Return | 退货原因、申请状态 | 关联订单明细 |
| Refund | 退款金额、退款状态 | 关联订单及售后记录 |

关系示意（核心链路）：

```
Customer ──owns──> Order ──hasItem──> OrderItem ──referencesSKU──> SKU ──belongsTo──> Product
                     │                     └── SKU ──对应──> Inventory
                     ├──hasPayment──> Payment
                     ├──hasShipment──> Shipment
                     └──hasReturn──> Return ──hasRefund──> Refund
```

### 6.2 三类技术的分工

| 技术 | 职责 | 说明 |
|---|---|---|
| RDF | 用三元组（主语/谓语/宾语）描述业务事实 | 如 `Customer-001 owns Order-A1024`；标准化数据表达、连接多源数据 |
| OWL | 定义业务概念、关系和逻辑语义 | Class / ObjectProperty / DataProperty / Restriction；建立语义约束 |
| SPARQL | 查询和操作 RDF 图数据 | 沿关系图做复杂联结查询，如查订单的 SKU 与物流 |

关键边界：**OWL 处理概念关系与类型约束，动态业务判断（是否超退款期、金额是否超限）交给规则引擎或应用程序**。

Turtle 示例：

```turtle
@prefix ex: <http://example.org/> .
ex:Customer001 a ex:Customer ; ex:ownsOrder ex:OrderA1024 .
ex:OrderA1024 a ex:Order ; ex:hasItem ex:OrderItem001 ; ex:hasShipment ex:Shipment001 .
ex:OrderItem001 a ex:OrderItem ; ex:referencesSKU ex:SKU1001 .
ex:SKU1001 a ex:SKU ; ex:belongsTo ex:Product001 .
```

### 6.3 Ontology 建模五步法

1. **明确业务问题**：如“订单 A1024 是否符合退货条件”；
2. **识别业务对象**：Customer、Order、OrderItem、SKU、Shipment、Return 等；
3. **建立对象关系**：订单如何关联客户、商品、物流、售后记录；
4. **映射真实数据**：把 ERP/订单中心/商品中心/售后系统数据映射到统一对象，重点解决跨系统 ID 不一致，靠业务主键、映射表和数据治理建立统一身份；
5. **验证本体**：用 Competency Questions（业务能力问题）检查覆盖度，如“哪些客户买过 SKU-1001”“订单 A1024 包含哪些商品”“订单是否已签收”“是否已有退货申请”等。

工具建议：先用 Python RDFLib，再按规模考虑 Apache Jena、Fuseki 或图数据平台；AI 可辅助草拟模型、字段映射与关系检查，业务定义必须由业务人员拍板。

---

## 7. 从单 Agent 到 Multi-Agent

当 AI 扩展到商品、营销、库存、订单管理时，引入 Supervisor Agent 拆解跨领域任务，分派给专业 Agent。

| Agent | 主要职责 |
|---|---|
| Product Agent | 商品信息、SKU 属性、商品质量检查 |
| Marketing Agent | 活动策划、优惠券和促销规则 |
| Inventory Agent | 库存监控、缺货预警和补货建议 |
| Order Agent | 订单查询、销售趋势和履约异常 |
| Logistics Agent | 物流状态和配送异常 |
| After-Sales Agent | 退货、退款和客户投诉 |

补货建议流程示例：

```
运营任务 → Supervisor Agent 拆解 → 商品/订单/库存 Agent 并行取数
→ 综合分析 → 生成补货建议 → 预算与规则校验 → 人工审批 → 采购系统
```

设计原则：**每个 Agent 有明确业务职责和工具权限**（商品 Agent 不需要退款权限，库存 Agent 不应操作支付系统）；Ontology 提供统一业务对象与关系（如统一 SKU 标识），Supervisor 负责分配与汇总；该不该拆 Agent 取决于任务复杂度与协调成本。

---

## 8. Harness Engineering 与 Agent Runtime

### 8.1 职责划分

- **Agent Runtime**：Agent 的运行环境，管理实例、任务生命周期、状态、工具调用与运行资源——“让 Agent 跑起来”。
- **Harness**：约束与组织 Agent 的执行过程，让执行有边界、有状态、有验证——“让 Agent 按预期把任务做完”。

| Harness 模块 | 核心职责 |
|---|---|
| Goal | 定义任务目标和完成条件 |
| Context | 提供订单、商品、客户等业务上下文 |
| Planning | 拆解任务和安排执行顺序 |
| Tools | 管理业务 API、MCP 工具 |
| Execution | 管理任务执行和工具调用 |
| Observation | 获取业务系统返回结果 |
| Verification | 验证业务结果是否符合要求 |
| Recovery | 处理超时、重试和异常恢复 |
| Safety | 权限校验、风险控制和审批 |
| Evaluation | 评估任务成功率和业务效果 |

### 8.2 退款任务完整执行链

```
Goal 完成退款申请 → Context 获取客户与订单上下文 → Planning 制定计划
→ Tool Calling 查询支付和售后记录 → Observation 读取结果
→ Verification 检查订单状态、金额和规则 → Safety 校验权限和审批要求
→ Execution 调用退款业务接口 → Verification 再次查询执行结果 → Finish 反馈用户
```

异常处理策略：查询超时有限重试；订单不存在则终止并明确提示；权限不足直接拒绝；退款超时先查原请求状态（避免重复提交）；金额不符暂停转人工。必须结合事务、幂等和状态管理机制，安全约束由程序执行。

---

## 9. 交付路线图（FDE 四阶段）

| 阶段 | 关键动作 | 交付物 |
|---|---|---|
| 1. 需求分析与快速原型 | 业务调研与方案设计；明确 AI 独立处理/只读/人工审批边界；确认开放 API 与数据权限；用 Claude Code/Codex 快速原型并让业务尽早体验 | 业务需求文档、技术方案、可运行原型 |
| 2. SDD + TDD 立工程规范 | 规格驱动开发（如退款模块定义输入/前置条件/业务约束/输出）与测试驱动开发 | 完整代码、测试用例、测试文档 |
| 3. 三维评估 | 业务指标评估、系统指标评估、安全与合规检查 | 评估报告、测试结果、验收标准 |
| 4. 上线运营 | 灰度发布、监控运行状态、收集用户反馈 | 交付方案、监控看板、优化计划 |

SDD 规格示例（申请退款）：输入 `order_id / customer_id / refund_reason`；前置条件：订单存在、客户有访问权限、订单满足退款政策；业务约束：退款金额不超过可退金额、不能重复执行、特殊情况人工审批；输出：`refund_id / refund_status / refund_amount`。

TDD 场景示例：正常订单退款→进入处理；订单不存在→拒绝；无权限→拒绝访问；金额超限→阻止；重复请求→返回原结果或拒绝；支付接口超时→查询原请求状态后恢复。

---

## 10. 评估与验收体系

### 10.1 业务指标

| 指标 | 评估内容 |
|---|---|
| AI 独立解决率 | 用户问题是否由 AI 独立解决 |
| 订单查询准确率 | 是否查询到正确订单 |
| 退货规则准确率 | 是否正确判断退货条件 |
| 退款处理准确率 | 是否正确执行退款流程 |
| 人工接管率 | 有多少任务需要人工处理 |

### 10.2 系统指标

| 指标 | 评估内容 |
|---|---|
| Tool Calling 成功率 | 工具调用是否成功 |
| 端到端成功率 | 完整业务任务是否完成 |
| P95 延迟 | 绝大多数请求的响应耗时 |
| 异常恢复率 | 失败任务是否能够安全恢复 |
| 权限拦截准确率 | 越权操作是否被正确阻止 |

重点：**最看重端到端成功率**——工具都调成功但没办成退货申请，任务仍然算失败。测试集需覆盖正常/异常订单、重复申请、特殊商品、权限不足、接口超时等边界条件。

### 10.3 上线策略

- Canary Release：初始 95% 原客服流程 + 5% AI Agent，监控业务指标与系统指标；
- 达标后逐步扩量；出现错误退款、权限问题或业务指标明显下滑，立即暂停扩量并按预案回滚；
- 企业级上线必须保留**人工接管能力**和**完整审计记录**。

---

## 11. 技术模块速查

| 技术模块 | 核心作用 |
|---|---|
| LLM | 理解语言、分析问题和生成结果 |
| AI Agent | 根据目标规划任务并调用工具 |
| Ontology | 统一业务对象、关系和语义 |
| Tools / MCP | 连接外部业务能力 |
| Harness | 管理执行过程、验证和异常恢复 |
| Agent Runtime | 管理 Agent 生命周期和运行状态 |
| Multi-Agent | 按业务领域进行任务协作 |
| Evaluation | 评估业务效果和系统可靠性 |
| FDE | 连接业务需求、技术开发和最终交付 |

参考公式（原文作者归纳，非标准）：

```
Enterprise AI Agent = Model + Context + Tools + Ontology + Harness + Runtime + Evaluation
```

---

## 12. 完成标准（Definition of Done）

一个电商 AI Agent 至少要做到：

1. 用户提出订单问题，能找到正确的业务对象；
2. 用户申请退货，能查到真实业务数据并按规则判断；
3. 执行退款时，能检查权限、金额和业务状态；
4. 遇到异常，能停下错误操作、留下执行记录，并把问题交回给人。

---

## 13. 风险、依赖与待确认问题

### 风险与约束

- 跨系统 ID 不一致：需业务主键、映射表与数据治理，不能仅凭商品名称判定同一商品。
- 业务语义与动态规则混淆：OWL 与规则引擎必须分开设计。
- 资金操作风险：幂等、权限、审批、审计缺一不可；人工接管不可省略。
- 测试信任风险：AI 生成的测试通过后，仍需用真实业务系统复验。
- 法规风险：退货/退款规则须符合消费者权益保护法规。

### 待确认（建议 PM 推动）

1. 哪些问题允许 AI 独立处理、哪些只读、哪些必须人工审批？
2. 哪些业务系统愿意开放 API，哪些数据存在权限限制？
3. 退货政策的权威来源与更新机制是什么？特殊商品/争议订单清单谁维护？
4. 端到端成功率、AI 独立解决率等指标的达标阈值与观察周期？
5. 灰度比例、回滚触发条件与人工接管 SLA？

---

## 附录 A：PDF 图片内容识别结果

### 图片 1（第 1 页）——业务需求拆解表

| 业务功能 | Agent 要完成的任务 | 对应业务工具 |
|---|---|---|
| 订单查询 | 查询订单金额、状态和明细 | `query_order` |
| 物流查询 | 查询包裹和签收状态 | `query_logistics` |
| 商品查询 | 获取商品和 SKU 信息 | `query_product` |
| 退款查询 | 查询退款金额和进度 | `query_refund` |
| 退货申请 | 检查条件并创建退货申请 | `create_return` |
| 人工转接 | 整理上下文并创建客服工单 | `create_ticket` |

### 图片 2（第 2 页）——技术模块推荐表

| 技术模块 | 推荐技术 | 作用 |
|---|---|---|
| 前端 | React + Vite | 用户交互界面 |
| UI | Tailwind CSS | 页面样式 |
| 后端 | Python + FastAPI | 业务服务 |
| 实时通信 | WebSocket | 对话与任务状态更新 |
| 大模型 | Qwen / DeepSeek | 意图理解和任务规划 |
| Agent | LangChain 或自定义实现 | 工具调用与任务组织 |
| 数据库 | PostgreSQL | 会话、任务及业务记录 |
| AI Coding | Claude Code / Codex | 辅助开发与测试 |

> 注：本表为 PDF 原图识别原文。项目实际技术约束已将 Agent 层改为 **langgraph 或自定义实现**，见 5.1 与 `Architecture.md`。

### 图片 3（第 3 页）——电商 Ontology 核心知识模型图

标题：电商 Ontology 核心知识模型 / 统一业务语义，连接商品、订单、库存与售后。

- Product 商品（商品编号、名称、类目）→ 包含 → SKU 商品规格（SKU 编号、价格、属性）→ 对应 → Order 订单；
- SKU → 关联 → Inventory 库存（库存数量、仓库信息）→ 可用库存 → Order；
- Customer 客户（客户编号、等级、状态）→ 拥有 → Order；
- Order → 关联 → Payment 支付（支付方式、支付状态）、Shipment 物流（运单号、物流状态）；
- Order → 发起 → Return 退货（退货原因、申请状态）→ 关联 → Refund 退款（退款金额、退款状态）；
- 技术实现：RDF（描述业务事实，主语-谓语-宾语）、OWL（定义业务语义，类别/关系/约束）、SPARQL（查询业务关系，复杂联结查询）；
- 价值：统一数据语义、消除系统差异；支持复杂业务查询与推理；让 AI Agent 真正理解业务。

### 图片 4（第 4 页）——电商 Ontology 思维导图

中心节点“电商 Ontology”，子节点：Customer 客户、Product 商品、SKU 商品销售规格、Order 订单、OrderItem 订单明细、Payment 支付记录、Inventory 库存、Shipment 物流包裹、Return 退货申请、Refund 退款记录。

### 图片 5（第 6 页）——RDF / OWL / SPARQL 技术实现图

标题：RDF / OWL / SPARQL 技术实现 / 构建可查询、可推理的电商业务知识图谱，让 AI Agent 真正理解业务。

- RDF：用三元组表达电商业务数据（`<Customer-001> owns <Order-A1024>`、`<Order-A1024> contains <OrderItem-001>`、`<SKU-1001> belongsTo <Product-001>`）——标准化数据表达、连接多源数据；
- OWL：定义业务概念、关系和约束规则（`Class: Order, Customer, Product...`；`ObjectProperty: ownsOrder, containsItem, referencesSKU...`；`Restriction: Order ≥ hasItem some SKU`）——建立语义规则、业务规则约束；
- SPARQL：支持复杂查询与推理（`SELECT ?order ?status WHERE { ?order hasShipment ?shipment . ?order orderStatus ?status }`）——多跳查询、业务推理；
- 三者汇入“电商知识图谱”：Customer 拥有 Order，Order 包含 Product，Order 关联 Shipment / Return，Return 关联 Refund；
- 价值：理解复杂业务关系、支持多维度查询、基于规则的推理决策、驱动 AI Agent 行动；
- 赋能 AI Agent：用户问题（如“订单能否退货？”）→ 查询知识图谱获取业务上下文 → 结合业务规则进行判断 → 返回结果（可退货/不可退货 + 原因）。

### 图片 6（第 17 页）——FDE 全链路工程交付图

标题：FDE 全链路工程交付：从需求到生产的完整闭环 / 深入业务现场，连接技术与业务，交付可用、可运营的企业级电商 AI Agent。

| 阶段 | 要点 | 交付物 |
|---|---|---|
| 1. 需求分析与原型（理解业务、快速验证） | 业务调研与方案设计：明确业务目标与场景、梳理用户流程与痛点、设计技术方向与架构 | 业务需求、技术方案、可运行原型 |
| 2. AI 协同开发（规范工程、质量可控） | SDD 规格驱动开发、TDD 测试驱动开发、遵循工程规范 | 完整代码、测试用例、测试文档（原文：测试报告） |
| 3. 三维评估（业务+系统、全面验证） | 评估验证：业务指标评估、系统指标评估、安全与合规检查 | 评估报告、测试结果、验收标准 |
| 4. 上线运营（小流量发布、持续迭代） | 灰度发布与运营：灰度发布上线、监控运行状态、收集用户反馈 | 交付方案、监控看板、优化计划 |

底层“企业级电商 AI Agent 技术栈”：应用层（智能客服/智能运营）、核心能力层（Agent Runtime + Harness，任务管理/执行）、业务知识层（Ontology + 知识图谱，语义/规则）、数据与工具层（业务系统 + MCP，商品/订单/物流等）、基础设施层（模型服务/云资源，弹性扩展/高可用）。

最终交付：一个安全、可靠、可持续迭代的企业级电商 AI Agent——真正解决业务问题，创造可衡量的业务价值（业务价值达成、系统稳定运行、持续优化迭代）。

### 图片 7（第 20 页）——电商 AI Agent 全景架构图

标题：电商 AI Agent 全景架构 / 从“人找货”到“货找人”，让 AI Agent 重构电商全链路。

- 用户层（多渠道触达）：APP/小程序、电商官网、社交媒体、内容平台、线下门店、智能硬件；
- Agent 应用层（智能体矩阵）：购物助手（需求理解、智能推荐）、营销助手（精准营销、活动策划）、客服助手（答疑解惑、售后处理）、店铺运营助手（数据分析、策略优化）；
- Agent 能力层（核心能力中台）：感知与理解（多模态理解：文本/图像/语音；意图识别：问题/目的/行为）、决策与规划（任务规划：复杂任务拆解；策略决策：个性化策略选择）、执行与行动（工具调用：搜索/推荐/下单；流程执行：多系统协同）、记忆与学习（用户记忆：偏好/历史/生命周期；持续学习：效果优化/策略迭代）；
- 电商业务层（业务底座）：商品中心（商品/库存/价格）、交易中心（下单/支付/物流）、营销中心（活动/内容/会员）、服务中心（售后/评价/投诉）、内容中心（图文/直播/短视频）；
- 基础设施层（技术底座）：大模型（多模态/推理）、数据平台（数据采集/治理/挖掘）、云计算（弹性计算/分布式）、MLOps（训练/部署/监控）、安全合规（隐私保护/风控）。
