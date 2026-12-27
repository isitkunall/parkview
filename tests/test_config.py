import pytest

from parking.config import ConfigError, load_config

GOOD = {
    "mode": 'mode = "test"',
    "server": '[server]\nport = 8000\nallowed_hosts = ["localhost", "192.168.1.20"]',
    "security": f'[security]\nsecret_key = "{"s" * 40}"\noperator_passphrase_hash = "scrypt:x"',
}


def write(tmp_path, **changes):
    path = tmp_path / "config.toml"
    path.write_text("\n".join({**GOOD, **changes}.values()), encoding="utf-8")
    return path


def test_good_settings(tmp_path):
    config = load_config(write(tmp_path))
    assert config.db_path == tmp_path / "data" / "test" / "parking.db"
    assert "ssss" not in repr(config)


def test_missing_file_says_what_to_do(tmp_path):
    with pytest.raises(ConfigError, match="init-config"):
        load_config(tmp_path / "config.toml")


@pytest.mark.parametrize(
    ("changes", "message"),
    [
        ({"mode": ""}, "mode"),
        ({"mode": 'mode = "production"'}, "mode"),
        ({"security": ""}, "secret_key"),
        ({"security": '[security]\nsecret_key = "short"'}, "secret_key"),
        ({"security": f'[security]\nsecret_key = "{"s" * 40}"'}, "passphrase"),
        ({"server": "[server]\nport = 8000"}, "allowed_hosts"),
        ({"server": '[server]\nallowed_hosts = ["*"]'}, "wildcards"),
        ({"server": '[server]\nport = 0\nallowed_hosts = ["localhost"]'}, "port"),
        ({"server": '[server]\nport = true\nallowed_hosts = ["localhost"]'}, "port"),
        (
            {
                "server": '[server]\nallowed_hosts = ["localhost"]\n'
                'public_base_url = "http://evil.example"'
            },
            "allowed_hosts",
        ),
        ({"devices": '[devices]\ncam = "short"'}, "cam"),
        ({"mode": "mode = "}, "not valid TOML"),
    ],
)
def test_bad_settings_are_refused(tmp_path, changes, message):
    with pytest.raises(ConfigError, match=message):
        load_config(write(tmp_path, **changes))


def test_address_for_the_start_script(tmp_path, capsys):
    from parking.config import address

    assert address(tmp_path / "none.toml") == 1
    assert "init-config" in capsys.readouterr().out
    assert address(write(tmp_path)) == 0
    assert capsys.readouterr().out.strip() == "http://127.0.0.1:8000"


def test_example_file_is_not_usable_as_it_is(tmp_path):
    from pathlib import Path

    example = Path(__file__).parents[1] / "config.example.toml"
    with pytest.raises(ConfigError, match="init-config"):
        load_config(example)
