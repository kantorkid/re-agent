import boto3
import pytest
from src import apikey

FAKE_KEY = "sk-ant-test-not-a-real-key"
SECRET_ID = "re-agent/demo/anthropic"

@pytest.fixture
def clean_env(monkeypatch):
    monkeypatch.delenv("ANTHROPIC_SECRET_ID", raising=False)
    monkeypatch.delenv("ANTHROPIC_API_KEY", raising=False)  # monkeypatch restores it after the test

@pytest.fixture
def secret(fake_aws, clean_env, monkeypatch):
    boto3.client("secretsmanager").create_secret(Name=SECRET_ID, SecretString=FAKE_KEY)
    monkeypatch.setenv("ANTHROPIC_SECRET_ID", SECRET_ID)

def test_local_mode_does_nothing(clean_env):
    assert apikey.load_anthropic_key() is False
    assert "ANTHROPIC_API_KEY" not in apikey.os.environ

def test_key_loaded_from_secrets_manager(secret):
    assert apikey.load_anthropic_key() is True
    assert apikey.os.environ["ANTHROPIC_API_KEY"] == FAKE_KEY

def test_missing_secret_fails_closed(fake_aws, clean_env, monkeypatch):
    monkeypatch.setenv("ANTHROPIC_SECRET_ID", "re-agent/does-not-exist")
    with pytest.raises(RuntimeError):
        apikey.load_anthropic_key()
    assert "ANTHROPIC_API_KEY" not in apikey.os.environ

def test_empty_secret_fails_closed(fake_aws, clean_env, monkeypatch):
    boto3.client("secretsmanager").create_secret(Name=SECRET_ID, SecretString="   ")
    monkeypatch.setenv("ANTHROPIC_SECRET_ID", SECRET_ID)
    with pytest.raises(RuntimeError):
        apikey.load_anthropic_key()

def test_key_never_printed_or_in_errors(fake_aws, clean_env, monkeypatch, capsys):
    boto3.client("secretsmanager").create_secret(Name=SECRET_ID, SecretString=FAKE_KEY)
    monkeypatch.setenv("ANTHROPIC_SECRET_ID", SECRET_ID)
    apikey.load_anthropic_key()
    out = capsys.readouterr()
    assert FAKE_KEY not in out.out + out.err