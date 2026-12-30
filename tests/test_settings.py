import warnings

import pytest

from django_unicorn.settings import (
    get_cache_alias,
    get_minify_html_enabled,
    get_morpher_settings,
    get_script_location,
)


def test_settings_cache_alias(settings):
    settings.UNICORN = {**settings.UNICORN, "CACHE_ALIAS": "unicorn_cache"}

    expected = "unicorn_cache"
    actual = get_cache_alias()
    assert expected == actual


def test_settings_legacy(settings):
    settings.DJANGO_UNICORN = {}
    settings.DJANGO_UNICORN["CACHE_ALIAS"] = "unicorn_cache"

    expected = "unicorn_cache"
    actual = get_cache_alias()
    assert expected == actual


def test_settings_minify_html_false(settings):
    settings.UNICORN = {**settings.UNICORN, "MINIFY_HTML": False}

    with warnings.catch_warnings():
        warnings.simplefilter("error")

        assert get_minify_html_enabled() is False


def test_settings_minify_html_true(settings):
    settings.UNICORN = {**settings.UNICORN, "MINIFY_HTML": True}

    with pytest.warns(DeprecationWarning, match="`MINIFY_HTML` setting is deprecated"):
        assert get_minify_html_enabled() is True

    settings.UNICORN = {**settings.UNICORN, "MINIFY_HTML": False}


def test_get_script_location(settings):
    assert get_script_location() == "after"

    settings.UNICORN = {**settings.UNICORN, "SCRIPT_LOCATION": "append"}

    assert get_script_location() == "append"

    settings.UNICORN = {**settings.UNICORN}
    if "SCRIPT_LOCATION" in settings.UNICORN:
        del settings.UNICORN["SCRIPT_LOCATION"]

    assert get_script_location() == "after"


def test_get_morpher_settings(settings):
    assert get_morpher_settings() == {"NAME": "morphdom"}

    settings.UNICORN = {**settings.UNICORN, "MORPHER": {"NAME": "alpine"}}
    assert get_morpher_settings()["NAME"] == "alpine"

    settings.UNICORN = {**settings.UNICORN, "MORPHER": {"NAME": "blob"}}

    with pytest.raises(AssertionError) as e:
        get_morpher_settings()

    assert e.type is AssertionError
    assert e.exconly() == "AssertionError: Unknown morpher name: blob"

    settings.UNICORN = {**settings.UNICORN}
    if "MORPHER" in settings.UNICORN:
        del settings.UNICORN["MORPHER"]
