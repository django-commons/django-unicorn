from django.core.cache import InvalidCacheBackendError, caches
from django.core.cache.backends.dummy import DummyCache
from django.core.cache.backends.locmem import LocMemCache
from django.core.checks import Tags, Warning, register  # noqa: A004

from django_unicorn.settings import get_cache_alias


@register(Tags.caches, deploy=True)
def check_cache_is_shared(app_configs, **kwargs):  # noqa: ARG001
    """
    Component state is lost when a request goes to a process that can't read the cache of another process.
    """

    cache_alias = get_cache_alias()

    try:
        cache = caches[cache_alias]
    except InvalidCacheBackendError:
        # Not a problem with the type of the cache, and using the cache already raises a clear error
        return []

    if not isinstance(cache, LocMemCache | DummyCache):
        return []

    return [
        Warning(
            f"Unicorn stores components in the '{cache_alias}' cache, but {type(cache).__name__} is not shared "
            "between processes.",
            hint=(
                "Components can lose their state when there is more than one server or worker process. Use a shared "
                "cache, e.g. Django's database cache or Redis, and set `UNICORN['CACHE_ALIAS']` if it is not the "
                "default cache. See https://www.django-unicorn.com/docs/caching/."
            ),
            id="django_unicorn.W001",
        )
    ]
