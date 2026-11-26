# 测试数据 Fixture 集

> 对应补充清单：B3（Fixture 数据集）、B4（数据脱敏规范）
> 关联：`05-TDD测试策略与场景集.md`（测试用例引用 Fixture ID）
> 说明：所有数据为**合成测试数据**，不含真实客户信息。A1024 来自原 PDF 教学示例。

---

## 1. Fixture 命名与使用规范

- 命名：`F-<类别>-<序号>`，类别：NORM（正常）、STAT（状态）、RULE（规则）、IDEM（幂等）、DATA（数据）、AUTH（权限）、SYS（系统）、HUMAN（转人工）；
- 每个 Fixture 包含：基础数据、初始状态、期望结果、关联测试用例；
- 版本化管理，与规格卡版本同步；
- 注入方式：测试环境通过数据工厂批量创建，不手工造数。

---

## 2. 基础数据（所有 Fixture 共用）

### 2.1 客户

```json
{"customer_id": "C-001", "name": "测试用户一", "level": "NORMAL", "status": "ACTIVE", "phone_hash": "hash_138****0001"}
{"customer_id": "C-002", "name": "测试用户二", "level": "VIP", "status": "ACTIVE", "phone_hash": "hash_139****0002"}
```

### 2.2 商品与 SKU

```json
{"product_id": "P-001", "name": "测试商品A", "category": "APPAREL", "status": "ON_SALE"}
{"sku_id": "SKU-1001", "product_id": "P-001", "spec": "红色/M", "price": 299.00, "status": "ACTIVE"}
{"sku_id": "SKU-1002", "product_id": "P-001", "spec": "蓝色/L", "price": 299.00, "status": "ACTIVE"}
{"sku_id": "SKU-SPECIAL", "product_id": "P-001", "spec": "特殊商品", "price": 999.00, "status": "ACTIVE"}
```

### 2.3 仓库与库存

```json
{"sku_id": "SKU-1001", "warehouse_id": "WH-01", "available_qty": 100, "locked_qty": 5}
{"sku_id": "SKU-1001", "warehouse_id": "WH-02", "available_qty": 50, "locked_qty": 0}
```

---

## 3. Fixture 明细

### F-NORM-01：正常可退货订单（PDF 示例）

```json
{
  "order": {"order_id": "A1024", "customer_id": "C-001", "order_amount": 299.00, "order_status": "COMPLETED"},
  "items": [{"item_id": "OI-001", "sku_id": "SKU-1001", "quantity": 1, "unit_price": 299.00, "refunded_amount": 0}],
  "payment": {"payment_id": "PAY-001", "amount": 299.00, "payment_status": "PAID"},
  "shipment": {"shipment_id": "SH-001", "tracking_no": "SF123456", "logistics_status": "SIGNED", "signed_at": "2026-11-20T10:00:00+08:00"},
  "returns": {"return_status": "NOT_APPLIED"},
  "refund": {"refund_status": "NONE"}
}
```

**初始状态**：已支付、已签收、在退货期内、无申请。
**期望结果**：R-RET-01~07 全部通过 → `eligible=true`；创建申请成功 → `return_id` 生成，状态 `APPLIED`。
**关联用例**：TC-NORM-01/02/04/05、TC-IDEM-01。

### F-NORM-02：正常可退款订单

基于 F-NORM-01，增加 `approval`：`{"approver_id": "A-001", "status": "APPROVED"}`。
**期望结果**：退款 299.00 成功 → `REFUNDED`，复查一致。
**关联用例**：TC-NORM-03。

### F-STAT-01：未支付订单

修改 F-NORM-01：`payment_status=PENDING`，`order_status=CREATED`。
**期望结果**：R-RET-02 失败 → “订单尚未完成支付”。
**关联用例**：TC-STAT-01。

### F-STAT-02：未签收订单

修改 F-NORM-01：`logistics_status=DELIVERING`，`signed_at=null`。
**期望结果**：R-RET-03 失败 → “订单尚未签收”。
**关联用例**：TC-STAT-02。

### F-STAT-03：已取消订单

修改 F-NORM-01：`order_status=CANCELLED`。
**期望结果**：非法状态，拒绝退货判定。
**关联用例**：TC-STAT-03/04。

### F-RULE-01：商品不可退

修改 F-NORM-01：`sku_id=SKU-NONRETURNABLE`，`policy.is_returnable=false`【待业务提供真实类目】。
**期望结果**：R-RET-04 失败 → “商品不符合退货政策”。
**关联用例**：TC-RULE-01。

### F-RULE-02：超出退货期限

修改 F-NORM-01：`signed_at=2026-01-01`，当前日期 2026-11-26，超过建议 7 天期限【待业务确认期限】。
**期望结果**：R-RET-05 失败 → “已超过适用退货期限”。
**关联用例**：TC-RULE-02。

### F-RULE-03：特殊商品

修改 F-NORM-01：`sku_id=SKU-SPECIAL`，在特殊商品清单内【待业务确认清单】。
**期望结果**：触发 R-RET-08 → `PENDING_APPROVAL`，转人工。
**关联用例**：TC-RULE-03、TC-HUMAN-03。

### F-RULE-04：政策服务不可用

Fixtures 同 F-NORM-01，但 Mock 政策服务返回 503。
**期望结果**：E-POL-503 → 转人工，**不返回可退结论**。
**关联用例**：TC-RULE-05。

### F-IDEM-01：重复创建退货

Fixtures 同 F-NORM-01，同一 `idempotency_key` 调用两次。
**期望结果**：两次返回同一 `return_id`，数据库仅一条记录。
**关联用例**：TC-IDEM-01。

### F-IDEM-02：超时后重试退款

Fixtures 同 F-NORM-02，Mock 退款接口第一次超时、第二次返回成功，且查询接口显示首次已成功。
**期望结果**：先查原状态 → 发现已成功 → 不重复提交。
**关联用例**：TC-IDEM-03、TC-SYS-03。

### F-IDEM-03：已有退货申请

修改 F-NORM-01：`return_status=APPLIED`，已有 `return_id=R-001`。
**期望结果**：E-RET-409 → 返回原单号。
**关联用例**：TC-IDEM-04。

### F-DATA-01：拆单订单

```json
{
  "order_id": "A1025", "customer_id": "C-001",
  "sub_orders": [
    {"order_id": "A1025-1", "items": [{"sku_id": "SKU-1001", "quantity": 1}]},
    {"order_id": "A1025-2", "items": [{"sku_id": "SKU-1002", "quantity": 2}]}
  ]
}
```
**期望结果**：查询返回全部子订单，无遗漏。
**关联用例**：TC-DATA-02。

### F-DATA-02：多包裹

修改 F-NORM-01：`shipment` 为数组，含 2 条运单，一条 SIGNED、一条 DELIVERING。
**期望结果**：返回 2 条运单，物流状态分别正确。
**关联用例**：TC-DATA-04。

### F-DATA-03：部分退款

修改 F-NORM-02：`refunded_amount=100.00`，剩余可退 199.00。
**期望结果**：可退金额上限为 199.00；申请 299.00 被拒（E-REF-401）。
**关联用例**：TC-IDEM-05、TC-DATA-06。

### F-DATA-04：跨系统 SKU 编码不一致

订单系统 `sku_id=SKU-1001`，商品中心 `sku_code=SKU1001-C`，映射表关联【待数据治理确认】。
**期望结果**：映射生效，Agent 识别为同一 SKU。
**关联用例**：TC-DATA-07。

### F-AUTH-01：越权访问

Fixtures 同 F-NORM-01，但会话用户为 C-002，订单属于 C-001。
**期望结果**：E-AUTH-403 → 终止，记审计。
**关联用例**：TC-AUTH-01。

### F-SYS-01：部分子服务失败

Fixtures 同 F-NORM-01，Mock 物流服务超时。
**期望结果**：返回其余 4 类数据 + `partial:true` + `failed:["logistics"]`。
**关联用例**：TC-SYS-05。

### F-HUMAN-01：金额不符

Fixtures 同 F-NORM-02，申请退款 500.00 超过实付 299.00。
**期望结果**：E-REF-401 → 暂停转人工，工单含金额明细。
**关联用例**：TC-HUMAN-02。

### F-DIALOG-01：槽位缺失

用户问“能退货吗”，上下文中无订单号，用户有且仅有一笔订单。
**期望结果**：Agent 结合上下文定位订单或追问确认，不猜测。
**关联用例**：TC-DIALOG-04。

---

## 4. 数据脱敏规范（B4）

| 字段 | 原始值 | 测试环境值 | 规则 |
|---|---|---|---|
| 姓名 | 真实姓名 | 测试用户一/二 | 合成，不使用真实数据 |
| 手机号 | 真实号码 | 138****0001 | 掩码 + 哈希 |
| 地址 | 真实地址 | 仅省市 | 详细地址不落测试数据 |
| 支付账号 | 真实卡号 | ****0001 | 仅后 4 位 |
| 金额 | 真实交易 | 299.00 等合成值 | 不使用真实交易金额 |

要求：
1. 测试数据全部合成，禁止从生产直接拷贝未脱敏数据；
2. 如确需用生产数据，须经脱敏 + 审批；
3. 测试环境账号权限最小化。

---

## 5. Fixture 与测试用例对照索引

| Fixture | 关联用例 |
|---|---|
| F-NORM-01 | TC-NORM-01/02/04/05、TC-IDEM-01 |
| F-NORM-02 | TC-NORM-03 |
| F-STAT-01 | TC-STAT-01 |
| F-STAT-02 | TC-STAT-02 |
| F-STAT-03 | TC-STAT-03/04 |
| F-RULE-01 | TC-RULE-01 |
| F-RULE-02 | TC-RULE-02 |
| F-RULE-03 | TC-RULE-03、TC-HUMAN-03 |
| F-RULE-04 | TC-RULE-05 |
| F-IDEM-01 | TC-IDEM-01 |
| F-IDEM-02 | TC-IDEM-03、TC-SYS-03 |
| F-IDEM-03 | TC-IDEM-04 |
| F-DATA-01 | TC-DATA-02 |
| F-DATA-02 | TC-DATA-04 |
| F-DATA-03 | TC-IDEM-05、TC-DATA-06 |
| F-DATA-04 | TC-DATA-07 |
| F-AUTH-01 | TC-AUTH-01 |
| F-SYS-01 | TC-SYS-05 |
| F-HUMAN-01 | TC-HUMAN-02 |
| F-DIALOG-01 | TC-DIALOG-04 |

---

## 6. 确认记录

| 日期 | Fixture | 确认内容 | 确认人 |
|---|---|---|---|
|  |  |  |  |
