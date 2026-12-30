# Caching

`Unicorn` stores each component in Django's [cache](https://docs.djangoproject.com/en/stable/topics/cache/) between requests. Public attributes are also sent to the browser and back, but these only exist in the cache:

- arguments passed into the component from the template
- attributes that are not sent to the browser, e.g. a name that starts with an underscore or is in [`Meta.javascript_exclude`](views.md#javascript_exclude)
- the relationship between [parent and child components](child-components.md)

If a component is not in the cache, `Unicorn` creates it again and calls `mount()` without the template arguments.

## More than one process

Django's default is [local memory caching](https://docs.djangoproject.com/en/stable/topics/cache/#local-memory-caching), which is separate for every process. That works for local development, but in production there is usually more than one server or worker process and the next request might go to a different one. Use a cache that all of them can reach.

`python manage.py check --deploy` shows the warning `django_unicorn.W001` when the cache is not shared.

### Database cache

Redis is not required. Django's [database cache](https://docs.djangoproject.com/en/stable/topics/cache/#database-caching) only needs the database that the site already has.

```python
# settings.py
CACHES = {
    "default": {
        "BACKEND": "django.core.cache.backends.locmem.LocMemCache",
    },
    "unicorn": {
        "BACKEND": "django.core.cache.backends.db.DatabaseCache",
        "LOCATION": "unicorn_cache",
        "TIMEOUT": 60 * 60 * 24,
        "OPTIONS": {"MAX_ENTRIES": 100_000},
    },
}

UNICORN = {
    "CACHE_ALIAS": "unicorn",
}
```

Then create the table.

```shell
python manage.py createcachetable
```

Every interaction with a component reads from and writes to the cache, so [Redis](https://docs.djangoproject.com/en/stable/topics/cache/#redis) or [Memcached](https://docs.djangoproject.com/en/stable/topics/cache/#memcached) are a better fit for a site with a lot of traffic.

## Timeout and size

Django removes a value from the cache after 5 minutes by default, so a component can be gone when someone comes back to a page that they left open. Increase [`TIMEOUT`](https://docs.djangoproject.com/en/stable/ref/settings/#timeout) to at least as long as a page is expected to stay open.

```python
# settings.py
CACHES = {
    "default": {
        "BACKEND": "django.core.cache.backends.locmem.LocMemCache",
    },
    "unicorn": {
        "BACKEND": "django.core.cache.backends.redis.RedisCache",
        "LOCATION": "redis://127.0.0.1:6379",
        "TIMEOUT": 60 * 60 * 24,  # 24 hours in seconds; the default is 300
    },
}

UNICORN = {
    "CACHE_ALIAS": "unicorn",
}
```

A separate cache for `Unicorn` keeps the longer timeout from changing how long the rest of the site caches values.

The database, file and local memory caches also only keep 300 values by default. Every component on every open page is one value, so increase [`MAX_ENTRIES`](https://docs.djangoproject.com/en/stable/topics/cache/#cache-arguments) as well.

```{warning}
Components are stored with `pickle`. Anyone who can write to the cache can run code on the server, so make sure that only the site can access it. See [Pickling and Caching](views.md#pickling-and-caching).
```
