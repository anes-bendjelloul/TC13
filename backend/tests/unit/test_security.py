import uuid
from datetime import UTC, datetime, timedelta

import jwt
import pytest

from app.core.config import get_settings
from app.core.security import (
    create_access_token,
    decode_access_token,
    hash_password,
    unusable_password_hash,
    verify_password,
)


def test_argon2_hash_and_verify():
    h = hash_password("S3cret-pass")
    assert h.startswith("$argon2")
    assert "S3cret-pass" not in h
    assert verify_password("S3cret-pass", h)
    assert not verify_password("wrong", h)
    assert not verify_password("x", "not-a-hash")


def test_unusable_password_hash_is_random():
    assert unusable_password_hash() != unusable_password_hash()


def test_token_roundtrip():
    uid = uuid.uuid4()
    token, expires_in = create_access_token(uid, "HR")
    payload = decode_access_token(token)
    assert payload["sub"] == str(uid) and payload["role"] == "HR"
    assert expires_in == get_settings().access_token_expire_minutes * 60


def test_expired_token_rejected():
    s = get_settings()
    past = datetime.now(UTC) - timedelta(hours=2)
    token = jwt.encode({"sub": str(uuid.uuid4()), "iat": past, "exp": past + timedelta(minutes=1), "type": "access"},
                       s.jwt_secret_key, algorithm=s.jwt_algorithm)
    with pytest.raises(jwt.ExpiredSignatureError):
        decode_access_token(token)


def test_token_signed_with_other_key_rejected():
    now = datetime.now(UTC)
    token = jwt.encode({"sub": str(uuid.uuid4()), "iat": now, "exp": now + timedelta(minutes=5), "type": "access"},
                       "another-secret-key-that-is-long-enough", algorithm="HS256")
    with pytest.raises(jwt.InvalidSignatureError):
        decode_access_token(token)


def test_alg_none_rejected():
    token = jwt.encode({"sub": str(uuid.uuid4()), "type": "access"}, key=None, algorithm="none")
    with pytest.raises(jwt.PyJWTError):
        decode_access_token(token)
