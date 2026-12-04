"""Shop config loading and local override."""

from __future__ import annotations

import logging
import shutil
from pathlib import Path

import yaml

logger = logging.getLogger(__name__)

CONFIG_DIR = Path(__file__).resolve().parent.parent / "config"
DEFAULT_SHOPS_YAML = CONFIG_DIR / "shops.yaml"
LOCAL_SHOPS_YAML = CONFIG_DIR / "shops.local.yaml"


def resolve_config_path(config_path: Path | None) -> Path | None:
    """Prefer shops.local.yaml when using the default committed shops.yaml.

    First local run copies shops.yaml → shops.local.yaml if the local file
    is missing. An explicit --config pointing at any other file is used as-is.
    """
    if config_path is None:
        return None

    resolved = config_path.expanduser().resolve()
    if resolved != DEFAULT_SHOPS_YAML.resolve():
        return config_path

    if not LOCAL_SHOPS_YAML.exists() and DEFAULT_SHOPS_YAML.exists():
        shutil.copyfile(DEFAULT_SHOPS_YAML, LOCAL_SHOPS_YAML)
        logger.info(
            "Created %s from %s — edit the local copy; it is gitignored.",
            LOCAL_SHOPS_YAML,
            DEFAULT_SHOPS_YAML,
        )

    if LOCAL_SHOPS_YAML.exists():
        return LOCAL_SHOPS_YAML
    return config_path


def load_shop_names(config_path: Path | None, cli_names: list[str]) -> list[str]:
    names = list(cli_names)
    if config_path:
        with config_path.open(encoding="utf-8") as f:
            data = yaml.safe_load(f) or {}
        for entry in data.get("shops", []):
            if isinstance(entry, str):
                names.append(entry)
            elif isinstance(entry, dict) and "name" in entry:
                names.append(entry["name"])
    if not names:
        raise SystemExit("No shop names provided. Use --shop-name or --config.")
    return names
