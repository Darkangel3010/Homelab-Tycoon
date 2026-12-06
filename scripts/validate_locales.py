"""Validate data-only locale packs against the canonical English resource."""

import ast
import json
import re
import sys
from pathlib import Path
from typing import Any

ROOT = Path(__file__).resolve().parents[1]
PLACEHOLDER = re.compile(r"{{\s*([a-zA-Z_][a-zA-Z0-9_]*)\s*}}")
TRANSLATION_CALL = re.compile(r"(?<![\w$])t\s*\(")
LITERAL_KEY = re.compile(r"""\s*(['"])([a-z][a-z0-9_.]*)\1\s*(?=[,)])""")


def application_keys(root: Path) -> set[str]:
    keys: set[str] = set()
    for path in (root / "frontend" / "src").rglob("*"):
        if path.suffix not in {".ts", ".tsx"}:
            continue
        source = path.read_text(encoding="utf-8")
        for call in TRANSLATION_CALL.finditer(source):
            literal = LITERAL_KEY.match(source, call.end())
            if literal is None:
                raise ValueError(f"{path}: translation calls must use literal keys")
            keys.add(literal[2])
    for path in (root / "backend" / "app").rglob("*.py"):
        tree = ast.parse(path.read_text(encoding="utf-8"))
        for node in ast.walk(tree):
            if not isinstance(node, ast.keyword) or node.arg != "message_key":
                continue
            if not isinstance(node.value, ast.Constant) or not isinstance(
                node.value.value, str
            ):
                raise ValueError(f"{path}: API message_key must be a string literal")
            keys.add(node.value.value)
    return keys


def flatten(value: dict[str, Any], prefix: str = "") -> dict[str, str]:
    flat: dict[str, str] = {}
    for key, child in value.items():
        path = f"{prefix}.{key}" if prefix else key
        if isinstance(child, dict):
            flat.update(flatten(child, path))
        elif isinstance(child, str) and child.strip():
            flat[path] = child
        else:
            raise ValueError(f"{path} must be a non-empty string or object")
    return flat


def read_json(path: Path) -> dict[str, Any]:
    with path.open(encoding="utf-8") as source:
        parsed = json.load(source)
    if not isinstance(parsed, dict):
        raise ValueError(f"{path} must contain an object")
    return parsed


def validate(root: Path = ROOT) -> list[str]:
    errors: list[str] = []
    locale_root = root / "content-packs" / "locales"
    canonical = flatten(read_json(locale_root / "en" / "common.json"))
    missing_english = application_keys(root) - canonical.keys()
    if missing_english:
        errors.append(f"en: missing application keys {sorted(missing_english)}")
    if not (locale_root / "de").is_dir():
        errors.append("de: missing official locale pack")
    for locale_dir in sorted(path for path in locale_root.iterdir() if path.is_dir()):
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
            remainder = PLACEHOLDER.sub("", content[key])
            if "{{" in remainder or "}}" in remainder:
                errors.append(
                    f"{locale_dir.name}: invalid placeholder syntax for {key}"
                )
            if source != translated:
                errors.append(f"{locale_dir.name}: placeholders differ for {key}")
    return errors


if __name__ == "__main__":
    problems = validate()
    if problems:
        print("\n".join(problems), file=sys.stderr)
        raise SystemExit(1)
