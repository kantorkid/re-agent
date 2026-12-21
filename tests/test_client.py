import pytest
from anthropic import WorkloadIdentityCredentials
from src import config
from pathlib import Path

WIF = {"ANTHROPIC_FEDERATION_RULE_ID": "fdrl_test",
       "ANTHROPIC_ORGANIZATION_ID": "00000000-0000-0000-0000-000000000000",
       "ANTHROPIC_SERVICE_ACCOUNT_ID": "svac_test",
       "ANTHROPIC_WORKSPACE_ID": "wrkspc_test"}
FAKE_KEY = "sk-ant-test-not-a-real-key"

@pytest.fixture(autouse=True)
def clean(monkeypatch):
    for k in [*WIF, "AWS_LAMBDA_FUNCTION_NAME", "ANTHROPIC_API_KEY"]:
        monkeypatch.delenv(k, raising=False)
    monkeypatch.setattr(config, "load_dotenv", lambda: None)   # never read the real .env

@pytest.fixture
def built(monkeypatch):
    calls = []
    monkeypatch.setattr(config, "Anthropic", lambda **kw: calls.append(kw) or "client")
    return calls

def set_wif(monkeypatch, skip=None):
    for k, v in WIF.items():
        if k != skip:
            monkeypatch.setenv(k, v)

def test_local_uses_api_key(monkeypatch, built):
    monkeypatch.setenv("ANTHROPIC_API_KEY", FAKE_KEY)
    config.make_client()
    assert built == [{"api_key": FAKE_KEY}]

def test_wif_uses_federated_credentials(monkeypatch, built):
    set_wif(monkeypatch)
    config.make_client()
    assert "api_key" not in built[0]
    assert isinstance(built[0]["credentials"], WorkloadIdentityCredentials)

@pytest.mark.parametrize("missing", list(WIF)[1:])
def test_wif_missing_id_fails_closed(monkeypatch, built, missing):
    set_wif(monkeypatch, skip=missing)
    with pytest.raises(RuntimeError, match=missing):
        config.make_client()
    assert built == []

def test_lambda_refuses_static_key(monkeypatch, built):
    monkeypatch.setenv("AWS_LAMBDA_FUNCTION_NAME", "re-agent")
    monkeypatch.setenv("ANTHROPIC_API_KEY", FAKE_KEY)
    with pytest.raises(RuntimeError):
        config.make_client()
    assert built == []

def test_lambda_refuses_static_key_even_with_wif(monkeypatch, built):
    monkeypatch.setenv("AWS_LAMBDA_FUNCTION_NAME", "re-agent")
    monkeypatch.setenv("ANTHROPIC_API_KEY", FAKE_KEY)
    set_wif(monkeypatch)
    with pytest.raises(RuntimeError):
        config.make_client()

def test_sts_token_request(monkeypatch):
    seen = {}
    class FakeSTS:
        def get_web_identity_token(self, **kw):
            seen.update(kw)
            return {"WebIdentityToken": "jwt-test-not-real"}
    monkeypatch.setattr(config.boto3, "client",
                        lambda svc, region_name=None: seen.update(svc=svc, region=region_name) or FakeSTS())
    assert config.sts_identity_token() == "jwt-test-not-real"
    assert seen["svc"] == "sts" and seen["region"] == "us-east-1"
    assert seen["Audience"] == ["https://api.anthropic.com"]


def test_only_config_builds_clients():
    src = Path(__file__).parent.parent / "src"
    offenders = [p.name for p in src.glob("*.py")
                 if p.name != "config.py" and "Anthropic(" in p.read_text()]
    assert offenders == []