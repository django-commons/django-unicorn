import logging
from warnings import warn

from django.conf import settings

logger = logging.getLogger(__name__)


SETTINGS_KEY = "UNICORN"
LEGACY_SETTINGS_KEY = f"DJANGO_{SETTINGS_KEY}"

DEFAULT_MORPHER_NAME = "morphdom"
MORPHER_NAMES = (
    "morphdom",
    "alpine",
)


def get_settings():
    unicorn_settings = {}

    if hasattr(settings, LEGACY_SETTINGS_KEY):
        # TODO: Log deprecation message here
        unicorn_settings = getattr(settings, LEGACY_SETTINGS_KEY)
    elif hasattr(settings, SETTINGS_KEY):
        unicorn_settings = getattr(settings, SETTINGS_KEY)

    return unicorn_settings


def get_setting(key, default=None):
    unicorn_settings = get_settings()

    return unicorn_settings.get(key, default)


def get_cache_alias():
    return get_setting("CACHE_ALIAS", "default")


def get_morpher_settings():
    options = get_setting("MORPHER", {"NAME": DEFAULT_MORPHER_NAME})

    # Legacy `RELOAD_SCRIPT_ELEMENTS` setting that needs to go to `MORPHER.RELOAD_SCRIPT_ELEMENTS`
    reload_script_elements = get_setting("RELOAD_SCRIPT_ELEMENTS")

    if reload_script_elements:
        msg = 'The `RELOAD_SCRIPT_ELEMENTS` setting is deprecated. Use \
`MORPHER["RELOAD_SCRIPT_ELEMENTS"]` instead.'
        warn(msg, DeprecationWarning, stacklevel=1)

        options["RELOAD_SCRIPT_ELEMENTS"] = reload_script_elements

    if not options.get("NAME"):
        options["NAME"] = DEFAULT_MORPHER_NAME

    morpher_name = options["NAME"]

    if not morpher_name or morpher_name not in MORPHER_NAMES:
        raise AssertionError(f"Unknown morpher name: {morpher_name}")

    return options


def get_script_location():
    """
    Valid choices: "append", "after". Default is "after".
    """

    return get_setting("SCRIPT_LOCATION", "after")


def get_minify_html_enabled():
    minify_html_enabled = get_setting("MINIFY_HTML", False)

    if minify_html_enabled:
        msg = (
            "The `MINIFY_HTML` setting is deprecated and will be removed in the next version. "
            "Compress responses instead."
        )
        warn(msg, DeprecationWarning, stacklevel=1)

        try:
            import htmlmin  # type: ignore # noqa: F401, PLC0415
        except ModuleNotFoundError:
            logger.error(
                "MINIFY_HTML is `True`, but minify extra could not be imported. Install with `django-unicorn[minify]`."
            )

            return False

    return minify_html_enabled
