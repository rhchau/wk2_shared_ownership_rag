from types import SimpleNamespace
from unittest.mock import MagicMock

import httpx
import pytest
from openai import APIStatusError

import smoke
from shared_ownership import provider


@pytest.fixture
def client(monkeypatch):
    monkeypatch.setattr(provider, "load_dotenv", lambda path: None)
    monkeypatch.setenv("OPENROUTER_API_KEY", "test-only")
    monkeypatch.setenv("OPENROUTER_BASE_URL", provider.BASE_URL)
    monkeypatch.setenv("LLM_MODEL", "")
    factory = MagicMock()
    monkeypatch.setattr(provider, "OpenAI", factory)
    api = factory.return_value.__enter__.return_value
    api.embeddings.create.return_value.data = [
        SimpleNamespace(embedding=[1, 2]), SimpleNamespace(embedding=[2, 1])
    ]
    api.chat.completions.create.return_value.choices = [
        SimpleNamespace(message=SimpleNamespace(content="OK"))
    ]
    return api


def test_missing_key(client, monkeypatch, capsys):
    monkeypatch.delenv("OPENROUTER_API_KEY")
    assert smoke.main() == 1
    provider.OpenAI.assert_not_called()
    assert "OPENROUTER_API_KEY" in capsys.readouterr().out


def test_success(client, capsys):
    assert smoke.main() == 0
    assert "2 dimensions" in capsys.readouterr().out
    assert client.chat.completions.create.call_args.kwargs["model"] == provider.CHAT


def test_mismatched_dimensions(client):
    client.embeddings.create.return_value.data[1].embedding = [1]
    assert smoke.main() == 1
    client.chat.completions.create.assert_called_once()


def test_empty_chat(client):
    client.chat.completions.create.return_value.choices = []
    assert smoke.main() == 1


@pytest.mark.parametrize("status,hint", [(401, "key"), (402, "credits"), (429, "rate limited")])
def test_provider_error(client, capsys, status, hint):
    response = httpx.Response(status, request=httpx.Request("POST", provider.BASE_URL))
    client.embeddings.create.side_effect = APIStatusError("test-only", response=response, body=None)
    assert smoke.main() == 1
    output = capsys.readouterr().out
    assert hint in output and "test-only" not in output
