from __future__ import annotations

from pathlib import Path

from main import DEFAULT_OUTPUT, parse_args


def test_state_defaults_next_to_output() -> None:
    args = parse_args([])
    assert args.output == DEFAULT_OUTPUT
    assert args.state == DEFAULT_OUTPUT.parent / "state.json"


def test_state_follows_custom_output_dir(tmp_path: Path) -> None:
    args = parse_args(["--output", str(tmp_path / "out" / "reviews.csv")])
    assert args.state == tmp_path / "out" / "state.json"


def test_state_flag_overrides_default(tmp_path: Path) -> None:
    state = tmp_path / "committed" / "state.json"
    args = parse_args(["--state", str(state)])
    assert args.state == state
    assert args.output == DEFAULT_OUTPUT


def test_since_defaults_to_last() -> None:
    assert parse_args([]).since == "last"
