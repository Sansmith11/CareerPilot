"""Authentication schema and token safety checks."""

import jwt
import pytest
from pydantic import SecretStr, ValidationError

from app.auth import create_access_token
from app.config import settings
from app.schemas.auth import UserCreate


def test_registration_normalizes_email_and_requires_long_password():
    user = UserCreate(email="  Person@Example.COM ", password="long-enough-password")
    assert user.email == "person@example.com"
    with pytest.raises(ValidationError):
        UserCreate(email="person@example.com", password="short")


def test_access_token_contains_user_id_and_expiration(monkeypatch):
    monkeypatch.setattr(settings, "jwt_secret_key", SecretStr("careerpilot-test-secret-1234567890"))
    token = create_access_token(42)
    decoded = jwt.decode(token, "careerpilot-test-secret-1234567890", algorithms=["HS256"])
    assert decoded["sub"] == "42"
    assert decoded["type"] == "access"
    assert "exp" in decoded


def test_access_token_refuses_short_or_known_development_secret(monkeypatch):
    monkeypatch.setattr(settings, "jwt_secret_key", SecretStr("short"))
    with pytest.raises(RuntimeError, match="JWT_SECRET_KEY"):
        create_access_token(1)
