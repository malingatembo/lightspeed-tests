"""Tests for the installed test runner."""

import sys
from unittest.mock import patch

import pytest
import requests

from rhos_lightspeed_tests import main


def test_config_and_pytest_options(tmp_path, monkeypatch):
    monkeypatch.chdir(tmp_path)
    monkeypatch.delenv("RHOS_LIGHTSPEED_URL", raising=False)
    (tmp_path / "config.yaml").write_text(
        """\
rhos_lightspeed:
  base_url: https://example.org
  api_prefix: /v1
  timeout: 7
  verify_tls: true
query:
  default_question: Custom question
"""
    )
    monkeypatch.setattr(
        sys,
        "argv",
        [
            "lightspeed-tests",
            "--config",
            "config.yaml",
            "-k",
            "query_returns_response",
            "--junitxml=results.xml",
            "rhos_lightspeed_tests.lightspeed_tests.integration.test_query_endpoint",
        ],
    )
    with patch.object(requests.Session, "post") as post:
        post.return_value.status_code = 200
        post.return_value.json.return_value = {"response": "OK"}
        assert main() == pytest.ExitCode.OK

    post.assert_called_once_with(
        "https://example.org/v1/query", json={"query": "Custom question"}, timeout=7
    )
    assert (tmp_path / "results.xml").is_file()


@pytest.mark.parametrize("contents", [None, "", "query: [", "[]", "query: {}"])
def test_invalid_config(tmp_path, monkeypatch, capsys, contents):
    monkeypatch.chdir(tmp_path)
    if contents is not None:
        (tmp_path / "config.yaml").write_text(contents)
    monkeypatch.setattr(
        sys, "argv", ["lightspeed-tests", "--config", "config.yaml", "--collect-only"]
    )

    assert main() == pytest.ExitCode.USAGE_ERROR
    error = capsys.readouterr().err
    assert "config.yaml" in error
    assert "Traceback" not in error
