from types import SimpleNamespace

import pytest
from pydantic import ValidationError

from src.application.use_cases.user.commands.registration import (
    GetOrCreateUser,
    GetOrCreateUserDto,
)
from src.core.enums import Locale
from src.core.utils.validators import is_valid_email
from src.web.schemas.auth import ChangeEmailRequest, LoginRequest


@pytest.mark.parametrize(
    "email",
    ["user@gmail.com", "first.last+tag@mail.co.uk", "a_b-c@xn--e1afmkfd.com", "User1@Ya.ru"],
)
def test_normal_emails_are_accepted(email: str) -> None:
    assert is_valid_email(email)
    assert ChangeEmailRequest(email=email).email == email.lower()


@pytest.mark.parametrize(
    "email",
    [
        "user@gmail.com,",
        "user@gmail.com.",
        "user@gmail.com\n",
        "<user@gmail.com>",
        "a..b@gmail.com",
        ".a@gmail.com",
        "user@gmail,com",
        "user@gmail",
        "юзер@gmail.com",
    ],
)
def test_emails_the_panel_rejects_are_refused(email: str) -> None:
    assert not is_valid_email(email)


def test_web_refuses_trailing_comma_but_login_stays_open() -> None:
    with pytest.raises(ValidationError):
        ChangeEmailRequest(email="user@gmail.com,")
    assert LoginRequest(email="user@gmail.com,", password="x")


def test_new_user_name_is_safe_for_admin_notification() -> None:
    interactor = SimpleNamespace(
        config=SimpleNamespace(locales=[Locale.RU], default_locale=Locale.RU)
    )
    data = GetOrCreateUserDto(
        telegram_id=1, username=None, full_name="lifonova<𝟑 & co", language_code="ru"
    )
    user = GetOrCreateUser._create_user_dto(interactor, data, referral_code="abc")  # type: ignore[arg-type]
    assert user.name == "lifonova3 co"
