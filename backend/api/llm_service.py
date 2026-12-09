"""User LLM-provider configuration service (BYOK).

Owns the row lifecycle for ``LlmConfig``: validation through the shared
provider presets, Fernet encryption of keys at rest, single-default
invariant, owner scoping on every query, and resolution of the configured
runtime client config. Serializers never expose key material — only
``has_api_key`` and a last-4 mask.
"""

from __future__ import annotations

import logging
from typing import Any

from sqlalchemy import select, update
from sqlalchemy.ext.asyncio import AsyncSession

from backend.api.llm_crypto import decrypt_key, encrypt_key, mask_key
from backend.api.models import LlmConfig as LlmConfigRow
from backend.ml_models.llm_client import PROVIDER_PRESETS, LlmConfig, resolve_config

logger = logging.getLogger(__name__)


def serialize(row: LlmConfigRow) -> dict[str, Any]:
    masked: str | None = None
    if row.api_key_enc:
        try:
            masked = mask_key(decrypt_key(row.api_key_enc))
        except ValueError:
            masked = None  # undecryptable (secret rotated): key exists, mask unknown
    return {
        "id": row.id,
        "label": row.label,
        "provider": row.provider,
        "base_url": row.base_url,
        "model_id": row.model_id,
        "is_default": bool(row.is_default),
        "has_api_key": bool(row.api_key_enc),
        "masked_key": masked,
        "created_at": row.created_at.isoformat() if row.created_at else None,
        "updated_at": row.updated_at.isoformat() if row.updated_at else None,
    }


def _validate(provider: str, base_url: str | None, model: str | None, api_key: str | None) -> LlmConfig:
    config = resolve_config(provider, base_url, model, api_key, source="user")
    preset = PROVIDER_PRESETS[config.provider]
    if preset.key_required and not config.api_key:
        raise ValueError(f"API key is required for provider '{config.provider}'")
    return config


async def _clear_defaults(db: AsyncSession, user_id: int) -> None:
    await db.execute(
        update(LlmConfigRow).where(LlmConfigRow.user_id == user_id).values(is_default=False)
    )


async def list_configs(db: AsyncSession, user_id: int) -> list[LlmConfigRow]:
    stmt = (
        select(LlmConfigRow)
        .where(LlmConfigRow.user_id == user_id)
        .order_by(LlmConfigRow.is_default.desc(), LlmConfigRow.created_at, LlmConfigRow.id)
    )
    return list((await db.execute(stmt)).scalars().all())


async def get_owned(db: AsyncSession, user_id: int, config_id: int) -> LlmConfigRow | None:
    stmt = select(LlmConfigRow).where(
        LlmConfigRow.user_id == user_id, LlmConfigRow.id == config_id
    )
    return (await db.execute(stmt)).scalar_one_or_none()


async def create_config(
    db: AsyncSession,
    user_id: int,
    *,
    label: str | None,
    provider: str,
    base_url: str | None,
    model: str | None,
    api_key: str | None,
    make_default: bool = False,
) -> LlmConfigRow:
    config = _validate(provider, base_url, model, api_key)
    existing = await list_configs(db, user_id)
    is_default = make_default or not existing
    if is_default:
        await _clear_defaults(db, user_id)
    row = LlmConfigRow(
        user_id=user_id,
        label=(label or "").strip() or PROVIDER_PRESETS[config.provider].label,
        provider=config.provider,
        base_url=config.base_url,
        model_id=config.model,
        api_key_enc=encrypt_key(config.api_key) if config.api_key else None,
        is_default=is_default,
    )
    db.add(row)
    await db.commit()
    await db.refresh(row)
    return row


async def update_config(
    db: AsyncSession,
    user_id: int,
    config_id: int,
    *,
    label: str | None = None,
    provider: str | None = None,
    base_url: str | None = None,
    model: str | None = None,
    api_key: str | None = None,
    clear_api_key: bool = False,
    make_default: bool = False,
) -> LlmConfigRow | None:
    row = await get_owned(db, user_id, config_id)
    if row is None:
        return None
    provider_changed = bool(provider) and provider.strip().lower() != row.provider
    effective_provider = provider.strip().lower() if provider else row.provider
    effective_base = base_url
    if effective_base is None and provider_changed:
        effective_base = PROVIDER_PRESETS.get(effective_provider).default_base_url if effective_provider in PROVIDER_PRESETS else row.base_url  # type: ignore[union-attr]
    effective_model = model
    if effective_model is None and provider_changed and effective_provider in PROVIDER_PRESETS:
        effective_model = PROVIDER_PRESETS[effective_provider].default_model

    stored_key: str | None = None
    if row.api_key_enc and not clear_api_key:
        try:
            stored_key = decrypt_key(row.api_key_enc)
        except ValueError:
            stored_key = None
    effective_key = api_key if api_key else stored_key
    if clear_api_key:
        effective_key = None
    config = _validate(effective_provider, effective_base or row.base_url, effective_model or row.model_id, effective_key)

    if label and label.strip():
        row.label = label.strip()
    row.provider = config.provider
    row.base_url = config.base_url
    row.model_id = config.model
    row.api_key_enc = encrypt_key(config.api_key) if config.api_key else None
    if make_default and not row.is_default:
        await _clear_defaults(db, user_id)
        row.is_default = True
    await db.commit()
    await db.refresh(row)
    return row


async def delete_config(db: AsyncSession, user_id: int, config_id: int) -> bool:
    row = await get_owned(db, user_id, config_id)
    if row is None:
        return False
    was_default = bool(row.is_default)
    await db.delete(row)
    await db.flush()
    if was_default:
        remaining = await list_configs(db, user_id)
        if remaining:
            remaining[0].is_default = True
    await db.commit()
    return True


async def set_default(db: AsyncSession, user_id: int, config_id: int) -> LlmConfigRow | None:
    row = await get_owned(db, user_id, config_id)
    if row is None:
        return None
    await _clear_defaults(db, user_id)
    row.is_default = True
    await db.commit()
    await db.refresh(row)
    return row


def runtime_config_from_row(row: LlmConfigRow) -> LlmConfig | None:
    """Decrypted runtime config for one row (None if key undecryptable)."""
    api_key: str | None = None
    if row.api_key_enc:
        try:
            api_key = decrypt_key(row.api_key_enc)
        except ValueError:
            logger.warning("Stored LLM key for config %s cannot be decrypted; ignoring that config", row.id)
            return None
    try:
        return resolve_config(row.provider, row.base_url, row.model_id, api_key, source="user")
    except ValueError:
        logger.warning("Stored LLM config %s failed validation; ignoring it", row.id, exc_info=True)
        return None


async def resolve_default_runtime_config(db: AsyncSession, user_id: int) -> LlmConfig | None:
    """The user's default LLM config as a runtime client config, if any."""
    stmt = select(LlmConfigRow).where(
        LlmConfigRow.user_id == user_id, LlmConfigRow.is_default.is_(True)
    )
    row = (await db.execute(stmt)).scalar_one_or_none()
    if row is None:
        return None
    return runtime_config_from_row(row)


def build_test_config(
    *,
    provider: str,
    base_url: str | None,
    model: str | None,
    api_key: str | None,
    stored: LlmConfigRow | None,
) -> LlmConfig:
    """Config for a connection test: supplied key wins, else stored key."""
    effective_key = api_key or None
    if not effective_key and stored is not None and stored.api_key_enc:
        try:
            effective_key = decrypt_key(stored.api_key_enc)
        except ValueError as exc:
            raise ValueError("Stored API key cannot be decrypted. Re-enter it to test.") from exc
    return _validate(provider, base_url, model, effective_key)
