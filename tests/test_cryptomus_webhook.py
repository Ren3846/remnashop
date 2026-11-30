import base64
import hashlib
import json
from types import SimpleNamespace
from unittest.mock import AsyncMock, MagicMock
from uuid import uuid4

import pytest
from pydantic import SecretStr

from src.application.dto.payment_gateway import CryptomusGatewaySettingsDto
from src.core.enums import TransactionStatus
from src.infrastructure.payment_gateways.cryptomus import CryptomusGateway

KEY = "test-api-key"


def _gateway() -> CryptomusGateway:
    gateway = object.__new__(CryptomusGateway)
    gateway.data = SimpleNamespace(  # type: ignore[assignment]
        settings=CryptomusGatewaySettingsDto(merchant_id="m", api_key=SecretStr(KEY))
    )
    return gateway


def _php_sign(data: dict) -> str:
    # json_encode($data, JSON_UNESCAPED_UNICODE): compact, unicode kept, "/" escaped.
    body = json.dumps(data, separators=(",", ":"), ensure_ascii=False).replace("/", "\\/")
    return hashlib.md5((base64.b64encode(body.encode()).decode() + KEY).encode()).hexdigest()


def _request(data: dict) -> MagicMock:
    request = MagicMock()
    request.headers = {"CF-Connecting-IP": "91.227.144.54"}
    request.json = AsyncMock(return_value=data)
    request.body = AsyncMock(return_value=json.dumps(data).encode())
    return request


def _payload(status: str, **extra: object) -> dict:
    data = {
        "type": "payment",
        "order_id": str(uuid4()),
        "status": status,
        "is_final": True,
        "additional_data": None,
        **extra,
    }
    data["sign"] = _php_sign(data)
    return data


def test_signature_with_slashes_and_cyrillic_is_accepted() -> None:
    data = _payload("paid", url="https://pay.cryptomus.com/pay/x", comment="Оплата")
    assert _gateway()._verify_webhook(_request(data), dict(data))


def test_forged_signature_is_rejected() -> None:
    data = _payload("paid")
    data["sign"] = "0" * 32
    assert not _gateway()._verify_webhook(_request(data), dict(data))


def test_untrusted_ip_is_rejected() -> None:
    data = _payload("paid")
    request = _request(data)
    request.headers = {"CF-Connecting-IP": "1.2.3.4"}
    assert not _gateway()._verify_webhook(request, dict(data))


@pytest.mark.parametrize(
    ("status", "expected"),
    [
        ("paid", TransactionStatus.COMPLETED),
        ("paid_over", TransactionStatus.COMPLETED),
        ("cancel", TransactionStatus.CANCELED),
        ("fail", TransactionStatus.CANCELED),
        ("wrong_amount", TransactionStatus.CANCELED),
        ("process", None),
        ("check", None),
        ("confirm_check", None),
    ],
)
async def test_statuses(status: str, expected: TransactionStatus | None) -> None:
    data = _payload(status)
    gateway = _gateway()
    gateway._get_webhook_data = AsyncMock(return_value=dict(data))  # type: ignore[method-assign]
    result = await gateway.handle_webhook(_request(data))
    if expected is None:
        assert result is None
    else:
        assert result is not None and result[1] == expected
