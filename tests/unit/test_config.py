from pathlib import Path

from finance_collector.core.config import load_yaml


def test_load_yaml_mapping(tmp_path: Path):
    config = tmp_path / "config.yaml"
    config.write_text("app:\n  name: test\n", encoding="utf-8")
    assert load_yaml(config)["app"]["name"] == "test"
