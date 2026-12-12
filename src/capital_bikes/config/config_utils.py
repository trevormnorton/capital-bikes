import json
from types import SimpleNamespace
from pathlib import Path

# Full path to the script file
CFG_DIR = Path(__file__).resolve().parent
CFG_FILE_NAME = "config.json"


def load_config() -> SimpleNamespace:
    cfg_path = CFG_DIR / CFG_FILE_NAME
    cfg = None

    with open(file=cfg_path, mode="r") as f:
        cfg = json.load(f, object_hook=lambda d: SimpleNamespace(**d))

    
    if cfg: return cfg

    raise ValueError("Config file not loaded.")
    