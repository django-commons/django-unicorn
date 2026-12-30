import logging
import time
from functools import wraps

from django.conf import settings


def timed(func):
    """
    Decorator that logs the timing of a function when `DEBUG` is enabled.
    """

    # Do not use a library that keeps the signature of the function because it inspects the arguments of every call
    @wraps(func)
    def wrapper(*args, **kwargs):
        if not settings.DEBUG:
            return func(*args, **kwargs)

        return _log_timing(func, args, kwargs)

    return wrapper


def _log_timing(func, args, kwargs):
    """
    Calls the function and logs how long it took.

    Slightly altered version of https://gist.github.com/bradmontgomery/bd6288f09a24c06746bbe54afe4b8a82.
    """
    logger = logging.getLogger("profile")
    start = time.time()
    result = func(*args, **kwargs)
    end = time.time()

    function_name = func.__name__
    arguments = ""

    if args:
        arguments = f"{args}, "

    for kwarg_key, kwarg_val in kwargs.items():
        if isinstance(kwarg_val, str):
            kwarg_val = f"'{kwarg_val}'"  # noqa: PLW2901

        arguments = f"{arguments}{kwarg_key}={kwarg_val}, "

    if arguments.endswith(", "):
        arguments = arguments[:-2]

    ms = round(end - start, 4)

    logger.debug(f"{function_name}({arguments}): {ms}ms")
    return result
