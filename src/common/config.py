"""Read the project's YAML settings."""
import os

import yaml


def load_config(config_path, name):
    """Return config/<name>.yml as a dictionary."""
    with open(os.path.join(config_path, f"{name}.yml"), encoding="utf-8") as file:
        return yaml.safe_load(file)
