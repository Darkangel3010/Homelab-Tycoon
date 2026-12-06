import json
from pathlib import Path

from scripts.validate_locales import validate


def write_fixture(path: Path, text: str) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(text, encoding="utf-8")


def add_pack(root: Path, locale: str, content: dict[str, dict[str, str]]) -> None:
    pack = root / "content-packs" / "locales" / locale
    manifest = {
        "id": f"test-{locale}",
        "locale": locale,
        "name": locale,
        "version": "1.0.0",
        "author": "Test fixture",
        "canonical": locale == "en",
        "compatibility": {"api": "v1"},
    }
    write_fixture(pack / "manifest.json", json.dumps(manifest))
    write_fixture(pack / "common.json", json.dumps(content))


def test_missing_application_keys_fail_even_when_all_packs_omit_them(tmp_path: Path) -> None:
    write_fixture(tmp_path / "frontend/src/App.tsx", "<p>{t('app.title')}</p>")
    write_fixture(
        tmp_path / "backend/app/routes.py", "APIError(message_key='errors.api_unavailable')"
    )
    for locale in ("en", "de"):
        add_pack(tmp_path, locale, {"app": {"other": "Provided"}})

    assert validate(tmp_path) == [
        "en: missing application keys ['app.title', 'errors.api_unavailable']"
    ]


def test_partial_community_pack_can_fall_back_to_english(tmp_path: Path) -> None:
    write_fixture(tmp_path / "frontend/src/App.tsx", "<p>{t('app.title')}</p>")
    add_pack(tmp_path, "en", {"app": {"title": "Project title"}})
    add_pack(tmp_path, "de", {"app": {"title": "Projekttitel"}})
    add_pack(tmp_path, "fr", {})

    assert validate(tmp_path) == []


def test_mismatched_and_malformed_placeholders_fail(tmp_path: Path) -> None:
    add_pack(tmp_path, "en", {"app": {"status": "Ready ({{version}})"}})
    add_pack(tmp_path, "de", {"app": {"status": "Bereit ({{other}}) {{invalid-param}}"}})

    assert set(validate(tmp_path)) == {
        "de: invalid placeholder syntax for app.status",
        "de: placeholders differ for app.status",
    }
