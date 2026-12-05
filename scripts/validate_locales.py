"""Validate data-only locale packs against the canonical English resource."""

import json
import re
import sys
from pathlib import Path
from typing import Any

ROOT = Path(__file__).resolve().parents[1]
LOCALES = ROOT / "content-packs" / "locales"
PLACEHOLDER = re.compile(r"{{\s*([a-zA-Z_][a-zA-Z0-9_]*)\s*}}")


def flatten(value: dict[str, Any], prefix: str = "") -> dict[str, str]:
    flat: dict[str, str] = {}
    for key, child in value.items():
        path = f"{prefix}.{key}" if prefix else key
        if isinstance(child, dict):
            flat.update(flatten(child, path))
        elif isinstance(child, str):
            flat[path] = child
        else:
            raise ValueError(f"{path} must be a string or object")
    return flat


def read_json(path: Path) -> dict[str, Any]:
    with path.open(encoding="utf-8") as source:
        parsed = json.load(source)
    if not isinstance(parsed, dict):
        raise ValueError(f"{path} must contain an object")
    return parsed


def validate() -> list[str]:
    errors: list[str] = []
    canonical = flatten(read_json(LOCALES / "en" / "common.json"))
    for locale_dir in sorted(path for path in LOCALES.iterdir() if path.is_dir()):
        manifest = read_json(locale_dir / "manifest.json")
        content = flatten(read_json(locale_dir / "common.json"))
        if manifest.get("locale") != locale_dir.name or not re.fullmatch(
            r"[a-z]{2,3}(?:-[a-zA-Z0-9]{2,8})*", locale_dir.name
        ):
            errors.append(
                f"{locale_dir.name}: manifest locale does not match directory"
            )
        missing = canonical.keys() - content.keys()
        unexpected = content.keys() - canonical.keys()
        if (
            manifest.get("compatibility") != {"api": "v1"}
            or manifest.get("canonical") is not (locale_dir.name == "en")
            or not all(
                isinstance(manifest.get(field), str) and manifest[field].strip()
                for field in ("id", "name", "version", "author")
            )
        ):
            errors.append(f"{locale_dir.name}: invalid or incompatible manifest")
        if missing and locale_dir.name == "de":
            errors.append(f"{locale_dir.name}: missing keys {sorted(missing)}")
        if unexpected:
            errors.append(f"{locale_dir.name}: unexpected keys {sorted(unexpected)}")
        for key in canonical.keys() & content.keys():
            source = set(PLACEHOLDER.findall(canonical[key]))
            translated = set(PLACEHOLDER.findall(content[key]))
            if source != translated:
                errors.append(f"{locale_dir.name}: placeholders differ for {key}")
    return errors


if __name__ == "__main__":
    problems = validate()
    if problems:
        print("\n".join(problems), file=sys.stderr)
        raise SystemExit(1)
