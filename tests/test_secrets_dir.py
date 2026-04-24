"""보안 파일 경로가 OneDrive 밖으로 이전됐는지 검증."""
from __future__ import annotations

import importlib
import os
from pathlib import Path


def test_secrets_dir_default_is_outside_project():
    """기본 SECRETS_DIR은 프로젝트 폴더(OneDrive) 밖이어야 한다."""
    import config as cfg
    importlib.reload(cfg)
    assert cfg.PROJECT_ROOT not in cfg.SECRETS_DIR.parents
    assert cfg.SECRETS_DIR.name == "nias"


def test_secrets_dir_honors_env_override(monkeypatch, tmp_path):
    """NIAS_SECRETS_DIR 환경변수로 위치를 바꿀 수 있어야 한다."""
    custom = tmp_path / "custom_secrets"
    custom.mkdir()
    monkeypatch.setenv("NIAS_SECRETS_DIR", str(custom))

    import config as cfg
    importlib.reload(cfg)
    assert cfg.SECRETS_DIR == custom


def test_gmail_notifier_resolves_to_secrets_dir(monkeypatch, tmp_path):
    """credentials/token이 SECRETS_DIR에 있으면 그 경로를 써야 한다."""
    monkeypatch.setenv("NIAS_SECRETS_DIR", str(tmp_path))
    import config as cfg
    importlib.reload(cfg)
    # SECRETS_DIR에 더미 파일 배치
    (tmp_path / "credentials.json").write_text("{}")
    (tmp_path / "gmail_token.json").write_text("{}")

    from notifiers import email_notifier
    importlib.reload(email_notifier)
    n = email_notifier.GmailNotifier()
    assert str(tmp_path) in n.credentials_path
    assert str(tmp_path) in n.token_path
