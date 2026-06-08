from __future__ import annotations

import json
import sys
from pathlib import Path


ROOT = Path(__file__).resolve().parents[1]
SRC = ROOT / "src"
if str(SRC) not in sys.path:
    sys.path.insert(0, str(SRC))

from assistant_core.auxiliary_router import train_auxiliary_router_model
from assistant_core.settings import load_settings
from assistant_core.training_store import TrainingExampleStore


def main() -> int:
    settings = load_settings(ROOT)
    if not settings.training_enabled:
        print("Treinamento auxiliar esta desativado em config/app.json.")
        return 2

    store = TrainingExampleStore(settings.training_db_path)
    records = store.get_training_examples(curated_only=settings.training_curated_only)
    try:
        result = train_auxiliary_router_model(records, settings.training_model_path)
    except ValueError as exc:
        print(str(exc))
        return 1
    print(json.dumps(result, ensure_ascii=False, indent=2))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
