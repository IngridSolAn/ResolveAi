"""Kill switch persistente para suspender chamadas aos provedores de IA."""

from __future__ import annotations

import os
from pathlib import Path

from fastapi import HTTPException, status

KILLSWITCH_FILE = Path(
    os.getenv("KILLSWITCH_FILE_PATH", "data/KILLSWITCH_ACTIVE")
)
_TRUE_VALUES = {"1", "true", "yes", "on"}
KILLSWITCH_DETAIL = (
    "O assistente de IA está temporariamente suspenso por medida de segurança "
    "(Kill Switch ativo)."
)


def is_environment_killswitch_active() -> bool:
    return os.getenv("RESOLVEAI_KILLSWITCH", "false").strip().lower() in _TRUE_VALUES


def is_file_killswitch_active() -> bool:
    try:
        KILLSWITCH_FILE.stat()
    except FileNotFoundError:
        return False
    return True


def is_killswitch_active() -> bool:
    return is_environment_killswitch_active() or is_file_killswitch_active()


def killswitch_status() -> dict[str, bool]:
    environment_active = is_environment_killswitch_active()
    file_active = is_file_killswitch_active()
    return {
        "active": environment_active or file_active,
        "environment_active": environment_active,
        "file_active": file_active,
    }


def ativar_killswitch(
    motivo: str = "Acionado manualmente pelo administrador",
) -> None:
    KILLSWITCH_FILE.parent.mkdir(parents=True, exist_ok=True)
    KILLSWITCH_FILE.write_text(motivo, encoding="utf-8")


def desativar_killswitch() -> None:
    try:
        KILLSWITCH_FILE.unlink()
    except FileNotFoundError:
        pass


def verificar_killswitch_ou_abortar() -> None:
    if is_killswitch_active():
        raise HTTPException(
            status_code=status.HTTP_503_SERVICE_UNAVAILABLE,
            detail=KILLSWITCH_DETAIL,
        )
