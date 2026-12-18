import argparse
import json
from collections.abc import Sequence
from pathlib import Path
from typing import Any

from .models import DesignSystemSpec

SCHEMA_DRAFT = "https://json-schema.org/draft/2020-12/schema"
DEFAULT_SCHEMA_PATH = Path(__file__).resolve().parents[2] / "schema" / "design-system.schema.json"


def render_schema() -> dict[str, Any]:
    schema = DesignSystemSpec.model_json_schema(mode="validation")
    return {"$schema": SCHEMA_DRAFT, **schema}


def schema_json() -> str:
    return json.dumps(render_schema(), ensure_ascii=False, indent=2) + "\n"


def write_schema(output: Path | None = None) -> Path:
    target = output if output is not None else DEFAULT_SCHEMA_PATH
    target.parent.mkdir(parents=True, exist_ok=True)
    target.write_text(schema_json(), encoding="utf-8")
    return target


def main(argv: Sequence[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description="Генерация JSON Schema дизайн-системы")
    parser.add_argument("--output", type=Path, default=DEFAULT_SCHEMA_PATH)
    arguments = parser.parse_args(argv)
    target = write_schema(arguments.output)
    print(target)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
