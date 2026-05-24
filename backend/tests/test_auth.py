import asyncio
import pytest
from datetime import timedelta
from jose import jwt
from backend.config.settings import settings
from backend.api.auth import (
    hash_password,
    verify_password,
    create_access_token,
    create_refresh_token,
    verify_token,
    generate_raw_api_key,
    hash_api_key,
    get_current_user,
)
from backend.api.database import Base
from backend.api.models import User, ApiKey
from fastapi import HTTPException
from fastapi.security import HTTPAuthorizationCredentials
import conftest


def run_async(coro):
    loop = asyncio.new_event_loop()
    try:
        return loop.run_until_complete(coro)
    finally:
        loop.close()


def run_db(coro):
    async def _inner():
        async with conftest.test_engine.begin() as conn:
            await conn.run_sync(Base.metadata.create_all)

        try:
            async with conftest.test_async_session_maker() as session:
                return await coro(session)
        finally:
            async with conftest.test_engine.begin() as conn:
                await conn.run_sync(Base.metadata.drop_all)

    return run_async(_inner())


def test_password_hashing():
    password = "SuperSecretPassword123"
    hashed = hash_password(password)
    assert hashed != password
    assert verify_password(password, hashed) is True
    assert verify_password("wrong_password", hashed) is False

def test_token_creation_and_verification():
    email = "test@example.com"
    token = create_access_token(email, expires_delta=timedelta(minutes=5))
    
    # Check payload structure
    payload = jwt.decode(token, settings.SECRET_KEY, algorithms=[settings.JWT_ALGORITHM])
    assert payload["sub"] == email
    
    # Verify token utility
    verified_email = verify_token(token)
    assert verified_email == email

def test_expired_token_verification():
    email = "expired@example.com"
    token = create_access_token(email, expires_delta=timedelta(seconds=-1))
    
    verified_email = verify_token(token)
    assert verified_email is None

def test_invalid_token_verification():
    assert verify_token("invalid_token_format") is None

def test_api_key_utilities():
    raw_key = generate_raw_api_key()
    assert raw_key.startswith("ir_")
    assert len(raw_key) > 10
    
    hashed = hash_api_key(raw_key)
    assert len(hashed) == 64  # SHA256 hex length
    assert hash_api_key(raw_key) == hashed


def test_get_current_user_jwt_success():
    raw_token_holder = {}

    async def auth_check(session):
        user = User(email="active@example.com", hashed_password=hash_password("pw123"))
        session.add(user)
        await session.commit()
        await session.refresh(user)

        token = create_access_token(user.email)
        creds = HTTPAuthorizationCredentials(scheme="Bearer", credentials=token)
        result_user = await get_current_user(credentials=creds, api_key=None, db=session)
        return result_user

    result_user = run_db(auth_check)
    assert result_user.email == "active@example.com"


def test_get_current_user_api_key_success():
    raw_key = generate_raw_api_key()
    hashed = hash_api_key(raw_key)

    async def auth_check(session):
        user = User(email="apikey@example.com", hashed_password=hash_password("pw123"))
        session.add(user)
        await session.commit()
        await session.refresh(user)
        api_key_record = ApiKey(user_id=user.id, key_hash=hashed, name="CLI Token")
        session.add(api_key_record)
        await session.commit()

        result_user = await get_current_user(credentials=None, api_key=raw_key, db=session)
        return result_user

    result_user = run_db(auth_check)
    assert result_user.email == "apikey@example.com"


def test_get_current_user_missing_credentials():
    def auth_check(session):
        return get_current_user(credentials=None, api_key=None, db=session)

    with pytest.raises(HTTPException) as exc_info:
        run_db(auth_check)
    assert exc_info.value.status_code == 401
