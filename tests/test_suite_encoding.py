import pathlib
import sys

import pytest

from backend import main
from cli import agentbench

PROMPT = "Café, 東京, مرحبا"
YAML = f"name: Encoding fixture\nsystem_prompt: {PROMPT}\ntests: []\n"


@pytest.fixture
def ascii_default(monkeypatch):
    read_text = pathlib.Path.read_text

    def read_with_ascii_default(path, encoding=None, *args, **kwargs):
        if path.suffix == ".yaml" and encoding is None:
            encoding = "ascii"
        return read_text(path, encoding, *args, **kwargs)

    monkeypatch.setattr(pathlib.Path, "read_text", read_with_ascii_default)


def test_builtin_suite_loads_utf8(tmp_path, monkeypatch, ascii_default):
    suites = tmp_path / "suites"
    suites.mkdir()
    (suites / "encoding.yaml").write_text(YAML, encoding="utf-8")
    monkeypatch.setattr(main, "ROOT", tmp_path)
    monkeypatch.setattr(main, "SUITES", {})

    main._load_builtin_suites()

    assert main.SUITES["encoding"]["system_prompt"] == PROMPT


def test_cli_uploads_exact_utf8_yaml(tmp_path, monkeypatch, ascii_default):
    suite = tmp_path / "encoding.yaml"
    suite.write_text(YAML, encoding="utf-8")

    def fake_api(path, payload):
        if path == "/api/suites":
            assert payload == {"yaml_text": YAML}
            return {"suite_id": "encoding"}
        assert path == "/api/runs"
        assert payload["suite_id"] == "encoding"
        return {"summary": {"recommended": "test/model",
                            "per_model": [{"model": "test/model", "passed": 1, "total": 1}]}}

    fake_api.label = "stub"
    monkeypatch.setattr(agentbench, "HttpApi", lambda url: fake_api)
    monkeypatch.setattr(sys, "argv", ["agentbench", "run", str(suite), "--models", "test/model", "--json"])
    with pytest.raises(SystemExit) as exc:
        agentbench.main()
    assert exc.value.code == 0


def test_cli_reports_invalid_utf8_before_initializing_api(tmp_path, monkeypatch):
    suite = tmp_path / "bad.yaml"
    suite.write_bytes(b"name: invalid \xff\n")

    def unexpected_api():
        pytest.fail("invalid input should be rejected before loading the local API")

    monkeypatch.setattr(agentbench, "LocalApi", unexpected_api)
    monkeypatch.setattr(sys, "argv", ["agentbench", "run", str(suite), "--models", "test/model", "--local"])
    with pytest.raises(SystemExit, match="bad.yaml.*UTF-8"):
        agentbench.main()
