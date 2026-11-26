"""LLM 客户端：OpenAI 兼容接口，支持 Qwen / DeepSeek。

无 API Key 时自动降级为关键词规则路由，保证脚手架开箱可跑。
"""
import json
import re
from typing import Any

from app.config import get_settings

settings = get_settings()

SYSTEM_PROMPT = """你是电商 Agent 系统的意图分类器。请把用户问题分类为严格 JSON。

【intent 可选值】
- query_order：查询订单状态或详情
- query_logistics：查询物流、快递、签收、发货
- query_product：查询商品信息、价格、库存
- query_refund：查询退款进度或到账情况
- return_request：咨询能否退货、申请退货
- refund_request：申请退款、退钱
- handoff：明确要求转人工客服
- cross_domain：必须两个及以上领域协作才能回答（如“库存+销售趋势+补货建议”）
- chitchat：与电商业务无关

【domain 判定规则 —— 严格遵守】
- 只能从 product / order / aftersales 中选，绝大多数问题只选 1 个：
  * 退货、退款 → 只选 ["aftersales"]，即使提到商品或订单号，也绝不追加 product / order
  * 订单状态、物流 → 只选 ["order"]
  * 商品信息、库存 → 只选 ["product"]
- 只有用户明确要求跨领域信息时才选多个，例如：
  * “SKU-1001 的库存和销售趋势，要不要补货” → ["product", "order"]
  * “这个商品卖得好不好，能退吗” → ["product", "aftersales"]
- 不确定时宁可选 1 个，不要多选。

【字段提取】
- order_id：仅提取用户明确说出的订单号（A+数字，如 A1024）；没说就填 null，禁止猜测
- sku_id：仅提取用户明确说出的 SKU 号；没说就填 null，禁止猜测
- confidence：0~1 之间的数字

输出格式（严格 JSON，不要多余文字）：
{"intent":"...","domains":["..."],"order_id":"A1024或null","sku_id":"SKU-1001或null","confidence":0.9}
"""


class LLMClient:
    def __init__(self) -> None:
        self.enabled = bool(settings.llm_api_key)
        self._client = None
        if self.enabled:
            from openai import OpenAI

            self._client = OpenAI(
                base_url=settings.llm_base_url,
                api_key=settings.llm_api_key,
                timeout=settings.llm_timeout,
            )

    def classify_intent(self, text: str) -> dict[str, Any]:
        if self.enabled:
            try:
                return self._classify_by_llm(text)
            except Exception:
                # 模型不可用时降级，不让整条链路挂掉
                return self._classify_by_rules(text)
        return self._classify_by_rules(text)

    def _classify_by_llm(self, text: str) -> dict[str, Any]:
        assert self._client is not None
        resp = self._client.chat.completions.create(
            model=settings.llm_model,
            temperature=settings.llm_temperature,
            response_format={"type": "json_object"},
            messages=[
                {"role": "system", "content": SYSTEM_PROMPT},
                {"role": "user", "content": text},
            ],
        )
        data = json.loads(resp.choices[0].message.content or "{}")
        return {
            "intent": data.get("intent", "chitchat"),
            "domains": data.get("domains") or ["aftersales"],
            "order_id": data.get("order_id"),
            "sku_id": data.get("sku_id"),
            "confidence": float(data.get("confidence", 0.8)),
        }

    @staticmethod
    def _classify_by_rules(text: str) -> dict[str, Any]:
        """关键词规则兜底。生产环境应替换为真实模型。"""
        t = text.strip()
        order_id = re.search(r"\bA\d{3,5}\b", t, re.I)
        sku_id = re.search(r"\bSKU[-\w]*\d+\b", t, re.I)

        has_product = any(k in t for k in ("商品", "SKU", "规格", "库存", "补货", "货号"))
        has_order = any(k in t for k in ("订单", "查单", "下单", "状态", "物流", "快递", "签收", "发货"))
        has_refund = any(k in t for k in ("退款", "退钱", "到账"))
        has_return = any(k in t for k in ("退货", "能退", "可退", "退吗", "退掉", "申请退"))
        has_handoff = any(k in t for k in ("人工", "客服", "转接"))

        if has_handoff:
            return _result("handoff", ["aftersales"], order_id, sku_id)
        if has_product and (has_order or "补货" in t):
            return _result("cross_domain", ["product", "order"], order_id, sku_id)
        if has_return:
            return _result("return_request", ["aftersales"], order_id, sku_id)
        if has_refund:
            return _result("refund_request", ["aftersales"], order_id, sku_id)
        if any(k in t for k in ("物流", "快递", "签收", "发货")):
            return _result("query_logistics", ["order"], order_id, sku_id)
        if has_order:
            return _result("query_order", ["order"], order_id, sku_id)
        if has_product:
            return _result("query_product", ["product"], order_id, sku_id)
        return _result("chitchat", [], order_id, sku_id)


def _result(
    intent: str, domains: list[str], order_id: re.Match | None, sku_id: re.Match | None
) -> dict[str, Any]:
    return {
        "intent": intent,
        "domains": domains,
        "order_id": order_id.group(0).upper() if order_id else None,
        "sku_id": sku_id.group(0).upper() if sku_id else None,
        "confidence": 0.6,  # 规则兜底置信度较低
    }
