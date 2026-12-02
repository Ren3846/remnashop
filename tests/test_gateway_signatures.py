import importlib
import inspect
import pkgutil

import src.infrastructure.payment_gateways as gateways_pkg
from src.infrastructure.payment_gateways.base import BasePaymentGateway


def _gateway_classes():
    for mod in pkgutil.iter_modules(gateways_pkg.__path__):
        module = importlib.import_module(f"{gateways_pkg.__name__}.{mod.name}")
        for _, cls in inspect.getmembers(module, inspect.isclass):
            if issubclass(cls, BasePaymentGateway) and cls is not BasePaymentGateway:
                yield cls


def test_every_gateway_accepts_email_on_create_payment():
    classes = set(_gateway_classes())
    assert len(classes) > 5
    for cls in classes:
        params = inspect.signature(cls.handle_create_payment).parameters
        assert "email" in params, f"{cls.__name__}.handle_create_payment has no 'email'"
