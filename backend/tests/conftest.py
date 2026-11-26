"""测试夹具：每个用例前后重置 Mock 状态，避免用例间污染。"""
import copy

import pytest

from app.harness import mock_data


@pytest.fixture(autouse=True)
def reset_mock_state():
    snapshot = {
        "orders": copy.deepcopy(mock_data.ORDERS),
        "refunds": copy.deepcopy(mock_data.REFUND_RECORDS),
        "tickets": copy.deepcopy(mock_data.TICKETS),
        "keys": set(mock_data.SEEN_IDEMPOTENCY_KEYS),
    }
    yield
    mock_data.ORDERS.clear()
    mock_data.ORDERS.update(snapshot["orders"])
    mock_data.REFUND_RECORDS.clear()
    mock_data.REFUND_RECORDS.update(snapshot["refunds"])
    mock_data.TICKETS.clear()
    mock_data.TICKETS.update(snapshot["tickets"])
    mock_data.SEEN_IDEMPOTENCY_KEYS.clear()
    mock_data.SEEN_IDEMPOTENCY_KEYS.update(snapshot["keys"])
