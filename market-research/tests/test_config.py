from __future__ import annotations

from pathlib import Path

import pytest

from src.config import load_shop_names, resolve_config_path


def test_resolve_creates_local_copy_for_default_shops_yaml(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    import src.config as config

    default = tmp_path / "shops.yaml"
    local = tmp_path / "shops.local.yaml"
    default.write_text("shops:\n  - name: ExampleShop\n", encoding="utf-8")
    monkeypatch.setattr(config, "DEFAULT_SHOPS_YAML", default)
    monkeypatch.setattr(config, "LOCAL_SHOPS_YAML", local)

    resolved = config.resolve_config_path(default)
    assert resolved == local
    assert local.exists()
    assert "ExampleShop" in local.read_text(encoding="utf-8")


def test_resolve_uses_explicit_other_path_as_is(tmp_path: Path) -> None:
    other = tmp_path / "other.yaml"
    other.write_text("shops:\n  - name: Other\n", encoding="utf-8")
    assert resolve_config_path(other) == other
    assert not (tmp_path / "shops.local.yaml").exists()


def test_load_shop_names_from_yaml(tmp_path: Path) -> None:
    path = tmp_path / "shops.yaml"
    path.write_text(
        "shops:\n  - name: A\n  - name: B\n",
        encoding="utf-8",
    )
    assert load_shop_names(path, []) == ["A", "B"]
