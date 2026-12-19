"""Startup security guard: public-default JWT secret, DEBUG, and the production refusal. Never prints or asserts on real secret values from .env."""
import pytest

from app.core.config import PUBLIC_DEFAULT_SECRET_KEY, Settings, enforce_security, security_findings


def make(**kw):
    base = dict(SECRET_KEY="k" * 48, DEBUG=False, APP_ENV="development")
    base.update(kw)
    return Settings(**base)


def test_safe_configuration_has_no_findings():
    assert security_findings(make()) == []


def test_public_default_secret_is_flagged_but_does_not_stop_development():
    s = make(SECRET_KEY=PUBLIC_DEFAULT_SECRET_KEY)
    f = enforce_security(s)
    assert any("public default" in x for x in f)


@pytest.mark.parametrize("env", ["production", "PROD", " Production "])
def test_production_refuses_public_or_short_secret(env):
    with pytest.raises(RuntimeError, match="Refusing to start in production"):
        enforce_security(make(SECRET_KEY=PUBLIC_DEFAULT_SECRET_KEY, APP_ENV=env))
    with pytest.raises(RuntimeError):
        enforce_security(make(SECRET_KEY="short", APP_ENV=env))


def test_production_with_private_secret_starts():
    assert enforce_security(make(APP_ENV="production")) == []


def test_debug_is_flagged_and_code_default_is_off():
    assert any("DEBUG" in x for x in security_findings(make(DEBUG=True)))
    assert Settings.model_fields["DEBUG"].default is False


def test_findings_never_contain_the_secret_value():
    s = make(SECRET_KEY="SUPER-UNIQUE-VALUE-1234567890-ABCDEFGHIJKLMNOP", DEBUG=True)
    assert "SUPER-UNIQUE" not in " ".join(security_findings(s))
