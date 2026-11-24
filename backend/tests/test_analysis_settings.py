import pytest

from app.services import analysis_settings as settings

# (function name, env var, default, minimum, maximum or None)
CASES = [
    ("get_analysis_max_repositories", "ANALYSIS_MAX_REPOSITORIES", 10, 1, None),
    (
        "get_evidence_strong_min_repositories",
        "EVIDENCE_STRONG_MIN_REPOSITORIES",
        2,
        1,
        None,
    ),
    (
        "get_evidence_recent_activity_months",
        "EVIDENCE_RECENT_ACTIVITY_MONTHS",
        12,
        1,
        None,
    ),
    ("get_evidence_language_min_share", "EVIDENCE_LANGUAGE_MIN_SHARE", 10, 1, 100),
    ("get_github_rate_limit_reserve", "GITHUB_RATE_LIMIT_RESERVE", 1000, 0, None),
]
IDS = [case[1] for case in CASES]


@pytest.mark.parametrize("fn_name,env,default,low,high", CASES, ids=IDS)
def test_setting_defaults_when_unset(monkeypatch, fn_name, env, default, low, high):
    # spec 003 §10.1
    monkeypatch.delenv(env, raising=False)
    assert getattr(settings, fn_name)() == default


@pytest.mark.parametrize("fn_name,env,default,low,high", CASES, ids=IDS)
def test_setting_defaults_when_empty_string(
    monkeypatch, fn_name, env, default, low, high
):
    # spec 003 §10.1: .env.example leaves it empty
    monkeypatch.setenv(env, "")
    assert getattr(settings, fn_name)() == default


@pytest.mark.parametrize("fn_name,env,default,low,high", CASES, ids=IDS)
def test_setting_reads_integer_value_as_int(
    monkeypatch, fn_name, env, default, low, high
):
    # spec 003 §10.1
    monkeypatch.setenv(env, "7")
    value = getattr(settings, fn_name)()
    assert value == 7
    assert type(value) is int


@pytest.mark.parametrize("fn_name,env,default,low,high", CASES, ids=IDS)
def test_setting_accepts_the_minimum(monkeypatch, fn_name, env, default, low, high):
    # spec 003 §10.1 / CA-API-41 (0 is valid for the rate limit reserve)
    monkeypatch.setenv(env, str(low))
    value = getattr(settings, fn_name)()
    assert value == low
    assert type(value) is int


@pytest.mark.parametrize("fn_name,env,default,low,high", CASES, ids=IDS)
def test_setting_rejects_below_minimum(monkeypatch, fn_name, env, default, low, high):
    # CA-API-41
    monkeypatch.setenv(env, str(low - 1))
    with pytest.raises(RuntimeError):
        getattr(settings, fn_name)()


@pytest.mark.parametrize("fn_name,env,default,low,high", CASES, ids=IDS)
@pytest.mark.parametrize("raw", ["abc", "1.5", "1e2", "nan", "0x10", "-1"])
def test_setting_rejects_non_integer_or_negative(
    monkeypatch, fn_name, env, default, low, high, raw
):
    # CA-API-41
    monkeypatch.setenv(env, raw)
    with pytest.raises(RuntimeError):
        getattr(settings, fn_name)()


@pytest.mark.parametrize("fn_name,env,default,low,high", CASES, ids=IDS)
@pytest.mark.parametrize("raw", [" ", "\t", "\n"])
def test_setting_whitespace_only_raises_like_the_timeout_precedent(
    monkeypatch, fn_name, env, default, low, high, raw
):
    # CA-API-41. Precedent get_verify_timeout_seconds: `if not raw` only
    # catches "", so whitespace-only reaches the parser and raises.
    monkeypatch.setenv(env, raw)
    with pytest.raises(RuntimeError):
        getattr(settings, fn_name)()


@pytest.mark.parametrize("fn_name,env,default,low,high", CASES, ids=IDS)
def test_setting_accepts_value_padded_with_whitespace(
    monkeypatch, fn_name, env, default, low, high
):
    # Precedent: float(" 0.2 ") parses, so int(" 7 ") is accepted too.
    monkeypatch.setenv(env, " 7\n")
    assert getattr(settings, fn_name)() == 7


@pytest.mark.parametrize("fn_name,env,default,low,high", CASES, ids=IDS)
def test_setting_is_read_on_every_call_without_cache(
    monkeypatch, fn_name, env, default, low, high
):
    # spec 003 §10.1: read on each use
    fn = getattr(settings, fn_name)
    monkeypatch.setenv(env, "5")
    assert fn() == 5
    monkeypatch.setenv(env, "6")
    assert fn() == 6
    monkeypatch.delenv(env)
    assert fn() == default


@pytest.mark.parametrize(
    "fn_name,env,default,low,high",
    [c for c in CASES if c[4]],
    ids=[c[1] for c in CASES if c[4]],
)
def test_language_min_share_accepts_100_and_rejects_101(
    monkeypatch, fn_name, env, default, low, high
):
    # spec 003 §10.1: percentage 1..100
    monkeypatch.setenv(env, "100")
    assert getattr(settings, fn_name)() == 100
    monkeypatch.setenv(env, "101")
    with pytest.raises(RuntimeError):
        getattr(settings, fn_name)()


def test_zero_rate_limit_reserve_is_valid_while_zero_elsewhere_is_not(monkeypatch):
    # CA-API-41
    monkeypatch.setenv("GITHUB_RATE_LIMIT_RESERVE", "0")
    assert settings.get_github_rate_limit_reserve() == 0
    monkeypatch.setenv("ANALYSIS_MAX_REPOSITORIES", "0")
    with pytest.raises(RuntimeError):
        settings.get_analysis_max_repositories()
