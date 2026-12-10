import pytest
from fastapi import HTTPException

from app import killswitch


@pytest.fixture(autouse=True)
def isolate_killswitch_file(tmp_path, monkeypatch):
    monkeypatch.setattr(
        killswitch, "KILLSWITCH_FILE", tmp_path / "data" / "KILLSWITCH_ACTIVE"
    )
    monkeypatch.delenv("RESOLVEAI_KILLSWITCH", raising=False)


@pytest.mark.parametrize("value", ["1", "true", "yes", "on", " TRUE "])
def test_environment_can_activate_killswitch(value: str, monkeypatch) -> None:
    monkeypatch.setenv("RESOLVEAI_KILLSWITCH", value)

    assert killswitch.is_killswitch_active()
    assert killswitch.killswitch_status() == {
        "active": True,
        "environment_active": True,
        "file_active": False,
    }


def test_file_activation_persists_until_deactivated() -> None:
    killswitch.ativar_killswitch("Incidente em investigação")

    assert killswitch.is_killswitch_active()
    assert killswitch.KILLSWITCH_FILE.read_text(encoding="utf-8") == (
        "Incidente em investigação"
    )
    assert killswitch.killswitch_status()["file_active"] is True

    killswitch.desativar_killswitch()

    assert not killswitch.is_killswitch_active()
    assert killswitch.killswitch_status()["file_active"] is False


def test_environment_override_cannot_be_removed_with_file(
    monkeypatch,
) -> None:
    monkeypatch.setenv("RESOLVEAI_KILLSWITCH", "true")
    killswitch.ativar_killswitch()

    killswitch.desativar_killswitch()

    assert killswitch.killswitch_status() == {
        "active": True,
        "environment_active": True,
        "file_active": False,
    }


def test_active_killswitch_aborts_with_service_unavailable() -> None:
    killswitch.ativar_killswitch()

    with pytest.raises(HTTPException) as error:
        killswitch.verificar_killswitch_ou_abortar()

    assert error.value.status_code == 503
