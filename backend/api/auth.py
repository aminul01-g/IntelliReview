import hashlib
import secrets
from datetime import UTC, datetime, timedelta

import bcrypt
from fastapi import Depends, HTTPException, status
from fastapi.security import APIKeyHeader, HTTPAuthorizationCredentials, HTTPBearer
from jose import JWTError, jwt
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from backend.api.database import get_async_db
from backend.api.models import ApiKey, User
from backend.config.settings import settings

security_bearer = HTTPBearer(auto_error=False)
api_key_header = APIKeyHeader(name="X-API-Key", auto_error=False)


def hash_password(password: str) -> str:
    pw_bytes = password.encode("utf-8")
    salt = bcrypt.gensalt()
    hashed = bcrypt.hashpw(pw_bytes, salt)
    return hashed.decode("utf-8")


def verify_password(plain_password: str, hashed_password: str) -> bool:
    try:
        pw_bytes = plain_password.encode("utf-8")
        hashed_bytes = hashed_password.encode("utf-8")
        return bcrypt.checkpw(pw_bytes, hashed_bytes)
    except (ValueError, TypeError):
        # bcrypt raises ValueError on a malformed stored hash; wrong types
        # raise TypeError. Either way the password does not verify.
        return False


def create_access_token(email: str, expires_delta: timedelta | None = None) -> str:
    if expires_delta:
        expire = datetime.now(UTC) + expires_delta
    else:
        expire = datetime.now(UTC) + timedelta(hours=settings.JWT_EXPIRY_HOURS)

    to_encode = {"sub": email, "exp": expire.timestamp(), "type": "access"}
    encoded_jwt = jwt.encode(to_encode, settings.SECRET_KEY, algorithm=settings.JWT_ALGORITHM)
    return encoded_jwt


def create_refresh_token(email: str) -> str:
    expire = datetime.now(UTC) + timedelta(days=settings.REFRESH_TOKEN_EXPIRY_DAYS)
    to_encode = {"sub": email, "exp": expire.timestamp(), "refresh": True, "type": "refresh"}
    encoded_jwt = jwt.encode(to_encode, settings.SECRET_KEY, algorithm=settings.JWT_ALGORITHM)
    return encoded_jwt


def verify_token(token: str) -> str | None:
    """Verify an *access* token and return the email if valid.

    Refresh tokens are deliberately rejected here: they are long-lived and
    may only be exchanged at /auth/refresh.
    """
    try:
        payload = jwt.decode(token, settings.SECRET_KEY, algorithms=[settings.JWT_ALGORITHM])
        if payload.get("refresh") or payload.get("type") == "refresh":
            return None
        if "type" in payload and payload.get("type") != "access":
            return None
        email: str | None = payload.get("sub")
        if email is None:
            return None
        return email
    except JWTError:
        return None


def generate_raw_api_key() -> str:
    """Generates a random secure API Key prefixed with ir_."""
    return f"ir_{secrets.token_urlsafe(32)}"


def hash_api_key(api_key: str) -> str:
    """Hashes the API Key for secure database storage."""
    return hashlib.sha256(api_key.encode()).hexdigest()


async def get_current_user(
    credentials: HTTPAuthorizationCredentials | None = Depends(security_bearer),
    api_key: str | None = Depends(api_key_header),
    db: AsyncSession = Depends(get_async_db),
) -> User:
    """FastAPI dependency for authenticating incoming requests via JWT or API Key."""
    credentials_exception = HTTPException(
        status_code=status.HTTP_401_UNAUTHORIZED,
        detail="Could not validate credentials",
        headers={"WWW-Authenticate": "Bearer"},
    )

    # 1. Try Authenticating via CLI API Key
    if api_key:
        hashed_key = hash_api_key(api_key)
        stmt = select(ApiKey).where(ApiKey.key_hash == hashed_key)
        result = await db.execute(stmt)
        db_key = result.scalar_one_or_none()
        if db_key:
            user_stmt = select(User).where(User.id == db_key.user_id)
            user_result = await db.execute(user_stmt)
            user = user_result.scalar_one_or_none()
            if user and user.is_active:
                return user
        raise credentials_exception

    # 2. Try Authenticating via JWT Bearer Token
    if not credentials:
        raise credentials_exception

    token = credentials.credentials

    # API keys presented as Bearer tokens (the documented pre-commit hook
    # style) are accepted too: only the ir_ prefix routes here, then the
    # same hashed lookup as the X-API-Key path applies.
    if token.startswith("ir_"):
        key_stmt = select(ApiKey).where(ApiKey.key_hash == hash_api_key(token))
        key_result = await db.execute(key_stmt)
        db_key = key_result.scalar_one_or_none()
        if db_key:
            user_stmt = select(User).where(User.id == db_key.user_id)
            user = (await db.execute(user_stmt)).scalar_one_or_none()
            if user and user.is_active:
                return user
        raise credentials_exception

    email = verify_token(token)
    if email is None:
        raise credentials_exception

    stmt = select(User).where(User.email == email)
    result = await db.execute(stmt)
    user = result.scalar_one_or_none()
    if user is None or not user.is_active:
        raise credentials_exception

    return user
