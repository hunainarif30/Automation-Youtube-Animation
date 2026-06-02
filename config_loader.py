"""
Loads configuration from config.yaml
"""
import yaml
from pathlib import Path


def load_config() -> dict:
    config_path = Path(__file__).parent / "config.yaml"
    if not config_path.exists():
        raise FileNotFoundError(
            f"config.yaml not found at {config_path}\n"
            "Please copy config.yaml.example to config.yaml and fill in your keys."
        )
    with open(config_path, "r", encoding="utf-8") as f:
        return yaml.safe_load(f)
