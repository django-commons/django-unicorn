import copy
import importlib
import inspect
import json
import logging
import pickle
import sys
from collections.abc import Callable, Sequence
from datetime import date, time, timedelta
from decimal import Decimal
from functools import lru_cache
from typing import Any, Optional, cast

import shortuuid
from django.apps import apps as django_apps_module
from django.core.exceptions import NON_FIELD_ERRORS
from django.db.models import Model, QuerySet
from django.forms import BaseForm
from django.forms.widgets import CheckboxInput, Select
from django.http import HttpRequest, HttpResponse, HttpResponseRedirect
from django.utils.decorators import classonlymethod
from django.utils.safestring import mark_safe
from django.views.generic.base import TemplateView

from django_unicorn import serializer
from django_unicorn.cacher import cache_component, restore_from_cache
from django_unicorn.components.fields import UnicornField
from django_unicorn.components.unicorn_template_response import UnicornTemplateResponse
from django_unicorn.decorators import timed
from django_unicorn.errors import (
    ComponentClassLoadError,
    ComponentModuleLoadError,
    UnicornCacheError,
)
from django_unicorn.property_access import is_data_object
from django_unicorn.settings import get_setting
from django_unicorn.signals import (
    component_completed,
    component_hydrated,
    component_mounted,
)
from django_unicorn.typer import cast_attribute_value, get_type_hints
from django_unicorn.utils import create_template, is_non_string_sequence, sanitize_html

try:
    from cachetools.lru import LRUCache  # type: ignore
except ImportError:
    from cachetools import LRUCache


logger = logging.getLogger(__name__)


# TODO: Make maxsize configurable
location_cache = LRUCache(maxsize=100)

# Module cache to store the found component class by id
views_cache = LRUCache(maxsize=100)

# Module cache for constructed component classes
# This can create a subtle race condition so a more long-term solution needs to be found
constructed_views_cache = LRUCache(maxsize=100)
COMPONENTS_MODULE_CACHE_ENABLED = "pytest" not in sys.modules

STANDARD_COMPONENT_KWARG_KEYS = {
    "id",
    "component_id",
    "component_name",
    "component_key",
    "parent",
    "request",
}


# Used by `as_view` because its arguments are shared by every request
GENERATE_COMPONENT_ID = "__generate__"


def convert_to_snake_case(s: str) -> str:
    # TODO: Better handling of dash->snake
    return s.replace("-", "_")


def convert_to_dash_case(s: str) -> str:
    # TODO: Better handling of snake->dash
    return s.replace("_", "-")


def convert_to_pascal_case(s: str) -> str:
    # TODO: Better handling of dash/snake->pascal-case
    s = convert_to_snake_case(s)
    return "".join(word.title() for word in s.split("_"))


@lru_cache(maxsize=128, typed=True)
def get_locations(component_name: str) -> list[tuple[str, str]]:
    locations = []

    if "." in component_name:
        # Handle component names that specify a folder structure
        component_name = component_name.replace("/", ".")

        # Handle fully-qualified component names (e.g. `project.unicorn.HelloWorldView`)
        class_name = component_name.split(".")[-1:][0]
        module_name = component_name.replace(f".{class_name}", "")
        locations.append((module_name, class_name))

        # Assume if it ends with "View", then we don't need to add other
        if component_name.endswith("View") or component_name.endswith("Component"):
            return locations

    # Handle component names that specify a folder structure
    component_name = component_name.replace("/", ".")

    # Use conventions to find the component class
    class_name = convert_to_pascal_case(component_name)

    if "." in class_name:
        if class_name.split(".")[-1:]:
            class_name = class_name.split(".")[-1:][0]

    class_name = f"{class_name}View"
    module_name = convert_to_snake_case(component_name)

    # note - app_config.name gives the python path
    all_django_apps = [app_config.name for app_config in django_apps_module.get_app_configs()]
    unicorn_apps = get_setting("APPS", all_django_apps)

    if not is_non_string_sequence(unicorn_apps):
        raise AssertionError("APPS is expected to be a list, tuple or set")

    locations += [(f"{app}.components.{module_name}", class_name) for app in unicorn_apps]

    # Add default directory to the end of the list as a fallback
    locations.append((f"components.{module_name}", class_name))

    return locations


@timed
def construct_component(
    component_class,
    component_id,
    component_name,
    component_key,
    parent,
    request,
    component_args,
    **kwargs,
):
    """
    Constructs a class instance.
    """
    component = component_class(
        component_id=component_id,
        component_name=component_name,
        component_key=component_key,
        parent=parent,
        request=request,
        component_args=component_args,
        **kwargs,
    )

    component.calls = []

    component._mount_result = component.mount()
    component_mounted.send(sender=component.__class__, component=component)
    component.hydrate()
    component_hydrated.send(sender=component.__class__, component=component)
    component.complete()
    component_completed.send(sender=component.__class__, component=component)
    component._validate_called = False

    return component


@lru_cache(maxsize=4096)
def _is_inherited(component_class: type["Component"], name: str) -> bool:
    """
    Whether an attribute of the base component is not replaced by the component class.

    Only call this with a `name` that the base component has. Names can be sent by the browser, so anything else would
    let a client fill the cache.
    """

    return inspect.getattr_static(component_class, name, None) is inspect.getattr_static(Component, name, None)


class Component(TemplateView):
    # These class variables are required to set these via kwargs
    component_name: str = ""
    component_key: str = ""
    component_id: str = ""
    component_args: list | None = None
    component_kwargs: dict | None = None

    def __init__(self, component_args: list | None = None, **kwargs):
        self.response_class = UnicornTemplateResponse

        self.component_name = kwargs.get("component_name", "")
        self.component_key: str = ""
        self.component_id: str = ""

        # Without these instance variables calling UnicornView() outside the
        # Django view/template logic (i.e. in unit tests) results in odd results.
        self.request: HttpRequest = HttpRequest()
        self.parent: Component | None = None
        self.children: list[Component] = []

        # Caches to reduce the amount of time introspecting the class
        self._methods_cache: dict[str, Callable] = {}
        self._attribute_names_cache: list[str] = []
        self._hook_methods_cache: list[str] = []

        # Dictionary with key: attribute name; value: pickled attribute value
        self._resettable_attributes_cache: dict[str, Any] = {}

        # JavaScript method calls
        self.calls: list[Any] = []

        # Default force render to False
        self.force_render = False

        super().__init__(**kwargs)

        if not self.component_name:
            raise AssertionError("Component name is required")

        if self.component_id == GENERATE_COMPONENT_ID:
            self.component_id = shortuuid.uuid()[:8]
        elif not self.component_id and kwargs.get("id"):
            # `id` should never replace an existing `component_id`. It isn't unique, so different users,
            # or different components, would share the same cached component.
            self.component_id = str(kwargs["id"])

        if not self.component_id:
            raise AssertionError("Component id is required")

        self.component_cache_key = f"unicorn:component:{self.component_id}"

        if "request" in kwargs:
            self.setup(kwargs["request"])

        if "parent" in kwargs:
            self.parent = kwargs["parent"]

            if self.parent and self not in self.parent.children:
                self.parent.children.append(self)

        # Set component args
        self.component_args = component_args if component_args is not None else []

        # Only include custom kwargs since the standard kwargs are available
        # as instance variables
        custom_kwargs = set(kwargs.keys()) - STANDARD_COMPONENT_KWARG_KEYS
        self.component_kwargs = {k: kwargs[k] for k in list(custom_kwargs)}

        self._init_script: str = ""
        self._validate_called = False
        self.errors: dict[Any, Any] = {}

        # Apply Meta.component_key as a class-level default when the template
        # tag has not provided a key (i.e. self.component_key is still empty).
        if not self.component_key and hasattr(self, "Meta") and hasattr(self.Meta, "component_key"):
            self.component_key = cast(str, self.Meta.component_key)

        self._set_default_template_name()
        self._set_caches()

    @timed
    def _set_default_template_name(self) -> None:
        """Sets a default template name based on component's name if necessary.

        Also handles `template_html` (via Meta or direct attribute) which overrides
        `template_name`. Meta attributes take precedence over direct class attributes.
        """

        # Resolve template_html — Meta takes precedence over direct attribute
        template_html = None
        if hasattr(self, "Meta") and hasattr(self.Meta, "template_html"):
            template_html = self.Meta.template_html
        elif hasattr(self, "template_html"):
            template_html = self.template_html

        if template_html:
            try:
                self.template_name = create_template(template_html)  # type: ignore
            except AssertionError:
                pass
        elif hasattr(self, "Meta") and hasattr(self.Meta, "template_name"):
            # Meta.template_name overrides a direct class attribute when set
            self.template_name = self.Meta.template_name

        get_template_names_is_valid = False

        try:
            # Check for get_template_names by explicitly calling it since it
            # is a method on the parent class
            self.get_template_names()
            get_template_names_is_valid = True
            # pylint: disable=broad-except
        except Exception as e:
            logger.debug(e)

        if not self.template_name and not get_template_names_is_valid:
            # Convert component name with a dot to a folder structure
            template_name = self.component_name.replace(".", "/")
            self.template_name = f"unicorn/{template_name}.html"

    def _handle_validation_error(self, e):
        # validation error handling
        min_validation_error_args = 2

        if len(e.args) < min_validation_error_args or not e.args[1]:
            raise AssertionError("Error code must be specified") from e

        if hasattr(e, "error_list"):
            error_code = e.args[1]
            for error in e.error_list:
                if NON_FIELD_ERRORS in self.errors:
                    self.errors[NON_FIELD_ERRORS].append({"code": error_code, "message": error.message})
                else:
                    self.errors[NON_FIELD_ERRORS] = [{"code": error_code, "message": error.message}]
        elif hasattr(e, "message_dict"):
            for field, message in e.message_dict.items():
                if not e.args[1]:
                    raise AssertionError("Error code must be specified") from e
                error_code = e.args[1]
                if field in self.errors:
                    self.errors[field].append({"code": error_code, "message": message})
                else:
                    self.errors[field] = [{"code": error_code, "message": message}]

    def _handle_safe_fields(self):
        safe_fields = []
        if hasattr(self, "Meta") and hasattr(self.Meta, "safe"):
            if isinstance(self.Meta.safe, list | tuple):
                for field_name in self.Meta.safe:
                    if field_name in self._attributes().keys():
                        safe_fields.append(field_name)

        for field_name in safe_fields:
            value = getattr(self, field_name)
            if isinstance(value, str):
                setattr(self, field_name, mark_safe(value))  # noqa: S308

    @timed
    def _set_caches(self) -> None:
        """
        Setup some initial "caches" to prevent Python from having to introspect
        a component UnicornView for methods and properties multiple times.
        """
        self._attribute_names_cache = self._attribute_names()
        self._copy_class_attributes()
        self._set_class_querysets()
        self._set_hook_methods_cache()
        self._methods_cache = self._methods()
        self._set_resettable_attributes_cache()

    @timed
    def _copy_class_attributes(self) -> None:
        """
        Copies attributes defined on the class, e.g. `author = Author()`, to the instance. Otherwise, changing
        them would change the value for every user.
        """

        # Attributes in `Meta.exclude` are not in `_attribute_names_cache`
        exclude = cast(Sequence[str], getattr(getattr(self, "Meta", None), "exclude", ()))
        excluded_names = {*exclude, *self._get_javascript_exclude()}

        for name in {*self._attribute_names_cache, *exclude}:
            if name in vars(self):
                continue

            value = inspect.getattr_static(type(self), name, None)

            # Skip descriptors (e.g. properties), and forms because they are not data
            if hasattr(type(value), "__get__") or isinstance(value, BaseForm):
                continue

            is_excluded = name in excluded_names

            # Excluded attributes can be anything, e.g. a service that is shared on purpose. For a `QuerySet`, see
            # `_set_class_querysets`.
            if is_excluded and not (isinstance(value, dict | list | set) or is_data_object(value)):
                continue

            try:
                copied_value = copy.deepcopy(value)

                if is_excluded:
                    # The component can't be cached with a value on the instance that can't be pickled
                    pickle.dumps(copied_value)
            except Exception as e:
                if is_excluded:
                    continue

                logger.warning(f"Copying '{name}' failed, so it is shared by every instance of the component: {e}")
                continue

            # Immutable values are not copied
            if copied_value is not value:
                setattr(self, name, copied_value)

    def _set_class_querysets(self) -> None:
        """
        Sets a new `QuerySet` on the instance for each excluded one that is defined on the class. Otherwise, the first
        result would be used by every component until the process restarts.

        They are not cached with the component, unless they are replaced, because that would run the query and store
        every row. This gets called again when the component is restored.
        """

        self._class_querysets: dict[str, QuerySet] = {}
        exclude = cast(Sequence[str], getattr(getattr(self, "Meta", None), "exclude", ()))

        for name in {*exclude, *self._get_javascript_exclude()}:
            value = inspect.getattr_static(type(self), name, None)

            if name not in vars(self) and isinstance(value, QuerySet):
                self._class_querysets[name] = value.all()
                setattr(self, name, self._class_querysets[name])

    @timed
    def reset(self):
        for (
            attribute_name,
            pickled_value,
        ) in self._resettable_attributes_cache.items():
            try:
                attribute_value = pickle.loads(pickled_value)  # noqa: S301
                self._set_property(attribute_name, attribute_value)
            except TypeError:
                logger.warning(f"Resetting '{attribute_name}' attribute failed because it could not be constructed.")
                pass
            except pickle.PickleError:
                logger.warning(f"Resetting '{attribute_name}' attribute failed because it could not be de-pickled.")
                pass

    def call(self, function_name, *args):
        """
        Add a JavaScript method name and arguments to be called after the component is rendered.
        """
        allowed_list = get_setting("ALLOWED_JS_CALL_LIST", ["Unicorn"])
        root_name = function_name.split(".")[0]

        if allowed_list and root_name not in allowed_list:
            logger.warning(
                f"Unicorn: blocked call to '{function_name}'. Only functions on the {allowed_list} "
                f"namespaces are permitted. Configure 'ALLOWED_JS_CALL_LIST' in UNICORN settings to allow."
            )
            return

        self.calls.append({"fn": function_name, "args": args})

    def remove(self):
        """
        Remove this component's root element from the DOM and delete it from the
        internal component store. Equivalent to calling
        ``self.call("Unicorn.deleteComponent", self.component_id)``.
        """
        self.call("Unicorn.deleteComponent", self.component_id)

    def mount(self):
        """
        Hook that gets called when the component is first created.
        """
        pass

    def hydrate(self):
        """
        Hook that gets called when the component's data is hydrated.
        """
        pass

    def complete(self):
        """
        Hook that gets called after all component methods are executed.
        """
        pass

    def rendered(self, html):
        """
        Hook that gets called after the component has been rendered.
        """
        pass

    def parent_rendered(self, html):
        """
        Hook that gets called after the component's parent has been rendered.
        """
        pass

    def updating(self, name, value):
        """
        Hook that gets called when a component's data is about to get updated.
        """
        pass

    def updated(self, name, value):
        """
        Hook that gets called when a component's data is updated.
        """
        pass

    def resolved(self, name, value):
        """
        Hook that gets called when a component's data is resolved.
        """
        pass

    def calling(self, name, args):
        """
        Hook that gets called when a component's method is about to get called.
        """
        pass

    def called(self, name, args):
        """
        Hook that gets called when a component's method is called.
        """
        pass

    def pre_parse(self):
        """
        Hook that gets called before the data is parsed and applied to the component.
        """
        pass

    def post_parse(self):
        """
        Hook that gets called after the data is parsed and applied to the component.
        """
        pass

    @timed
    def render(self, *, init_js=False, extra_context=None, request=None, epoch=None) -> str:
        """
        Renders a UnicornView component with the public properties available. Delegates to a
        UnicornTemplateResponse to actually render a response.

        Args:
            param init_js: Whether or not to include the Javascript required to initialize the component.
            param extra_context:
            param request: Set the `request` for rendering. Usually it will be in the context,
                but it is missing when the component is re-rendered as a direct view, so it needs
                to be set explicitly.
            param epoch: Set the `epoch` for rendering.
        """

        if extra_context is not None:
            self.extra_context = extra_context

        if request:
            self.request = request

        if hasattr(self, "_mount_result") and self._mount_result:
            if isinstance(self._mount_result, HttpResponseRedirect):
                # Encode as a JSON string so the URL can't end the JavaScript string, and escape
                # HTML characters so that it can't end the script element
                url = sanitize_html(json.dumps(self._mount_result.url))
                return f"<script>window.location.href = {url};</script>"

        response = self.render_to_response(
            context=self.get_context_data(),
            component=self,
            init_js=init_js,
            epoch=epoch,
        )

        # render_to_response() could only return a HttpResponse, so check for render()
        if hasattr(response, "render"):
            cast(Any, response).render()

        rendered_component = response.content.decode("utf-8")

        return rendered_component

    def dispatch(self, request, *args, **kwargs):  # noqa: ARG002
        """
        Called by the `as_view` class method when utilizing a component directly as a view.
        """

        self._mount_result = self.mount()
        component_mounted.send(sender=self.__class__, component=self)
        if self._mount_result and isinstance(self._mount_result, HttpResponse):
            return self._mount_result

        self.hydrate()
        component_hydrated.send(sender=self.__class__, component=self)

        return self.render_to_response(
            context=self.get_context_data(),
            component=self,
            init_js=True,
        )

    def _cache_component(self, *, parent=None, component_args=None, **kwargs):
        """
        Cache the component in the module and the Django cache.
        """

        # Put the location for the component name in a module cache
        location_cache[self.component_name] = (self.__module__, self.__class__.__name__)

        # Put the component's class in a module cache
        views_cache[self.component_id] = (
            self.component_name,
            self.__class__,
            parent,
            component_args,
            kwargs,
        )

        # Put the instantiated component into a module cache and the Django cache
        try:
            if COMPONENTS_MODULE_CACHE_ENABLED:
                constructed_views_cache[self.component_id] = self

            cache_component(self)
        except UnicornCacheError as e:
            logger.warning(e)

    def _get_javascript_exclude(self) -> Sequence[str]:
        """
        Get the property names which are hidden from the client. Clients also can't change them.
        """

        javascript_exclude = getattr(getattr(self, "Meta", None), "javascript_exclude", ())

        # Ignoring an invalid value would expose the fields that were supposed to be hidden
        if not is_non_string_sequence(javascript_exclude):
            raise AssertionError("Meta.javascript_exclude should be a list, tuple, or set")

        return cast(Sequence[str], javascript_exclude)

    def _get_javascript_writable(self) -> Sequence[str]:
        """
        Get the names of primary keys and many-to-many fields which clients are allowed to change.
        """

        javascript_writable = getattr(getattr(self, "Meta", None), "javascript_writable", ())

        if not is_non_string_sequence(javascript_writable):
            raise AssertionError("Meta.javascript_writable should be a list, tuple, or set")

        return cast(Sequence[str], javascript_writable)

    @timed
    def get_frontend_context_variables(self) -> str:
        """
        Get publicly available properties and output them in a string-encoded JSON object.
        """

        frontend_context_variables = {}
        attributes = self._attributes()
        frontend_context_variables.update(attributes)

        exclude_field_attributes: list[str] = []

        # Remove any field in `javascript_exclude` from `frontend_context_variables`
        for field_name in self._get_javascript_exclude():
            if "." in field_name:
                # Because the dictionary value could be an object, we can't just remove the attribute, so
                # store field attributes for later to remove them from the serialized dictionary
                exclude_field_attributes.append(field_name)
            else:
                if field_name not in frontend_context_variables:
                    raise serializer.InvalidFieldNameError(
                        field_name=field_name, data=cast(dict, frontend_context_variables)
                    )

                del frontend_context_variables[field_name]

        # Auto-exclude Django Form instances (they can't be serialized to JSON).
        # This lets forms be passed as template kwargs for rendering without causing errors.
        for field_name in list(frontend_context_variables.keys()):
            if isinstance(frontend_context_variables[field_name], BaseForm):
                del frontend_context_variables[field_name]

        # Add cleaned values to `frontend_content_variables` based on the widget in form's fields
        form = self._get_form(attributes)

        if form:
            for key in attributes.keys():
                if key in form.fields:
                    field = form.fields[key]

                    if key in form.cleaned_data:
                        cleaned_value = form.cleaned_data[key]

                        if isinstance(field.widget, CheckboxInput) and isinstance(cleaned_value, bool):
                            # Handle booleans for checkboxes explicitly because `format_value`
                            # returns `None`
                            value = cleaned_value
                        elif isinstance(field.widget, Select) and not field.widget.allow_multiple_selected:
                            # Handle value for Select widgets explicitly because `format_value`
                            # returns a list of stringified values
                            value = cleaned_value
                        else:
                            value = field.widget.format_value(cleaned_value)

                        # Don't update the frontend variable if the only change is
                        # stripping off the whitespace from the field value
                        # https://docs.djangoproject.com/en/stable/ref/forms/fields/#django.forms.CharField.strip
                        if (
                            not hasattr(frontend_context_variables[key], "strip")
                            or frontend_context_variables[key].strip() != value
                        ):
                            frontend_context_variables[key] = value

        encoded_frontend_context_variables = serializer.dumps(
            frontend_context_variables,
            exclude_field_attributes=tuple(exclude_field_attributes),
        )

        return encoded_frontend_context_variables

    @timed
    def _get_form(self, data):
        form_class = None
        if hasattr(self, "Meta") and hasattr(self.Meta, "form_class"):
            form_class = self.Meta.form_class
        elif hasattr(self, "form_class"):
            form_class = self.form_class

        if form_class:
            try:
                form = cast(Callable, form_class)(data=data)
                form.is_valid()

                return form
            except Exception as e:
                logger.exception(e)

    @timed
    def get_context_data(self, **kwargs):
        """
        Overrides the standard `get_context_data` to add in publicly available
        properties and methods.
        """

        context = super().get_context_data(**kwargs)

        attributes = self._attributes()
        context.update(attributes)
        context.update(self._methods())
        context.update(
            {
                "unicorn": {
                    "component_id": self.component_id,
                    "component_name": self.component_name,
                    "component_key": self.component_key,
                    "component": self,
                    "errors": self.errors,
                }
            }
        )

        return context

    @timed
    def is_valid(self, model_names: list | None = None) -> bool:
        return len(self.validate(model_names).keys()) == 0

    @timed
    def validate(self, model_names: list | None = None) -> dict:
        """
        Validates the data using the `form_class` set on the component.

        Args:
            model_names: Only include validation errors for specified fields. If none, validate everything.
        """
        # TODO: Handle form.non_field_errors()?

        if self._validate_called:
            return self.errors

        self._validate_called = True

        data = self._attributes()
        form = self._get_form(data)

        if form:
            form_errors = form.errors.get_json_data(escape_html=True)

            # This code is confusing, but handles this use-case:
            # the component has two models, one that starts with an error and one
            # that is valid. Validating the valid one should not show an error for
            # the invalid one. Only after the invalid field is updated, should the
            # error show up and persist, even after updating the valid form.
            if self.errors:
                keys_to_remove = []

                for key, value in self.errors.items():
                    if key in form_errors:
                        self.errors[key] = value
                    else:
                        keys_to_remove.append(key)

                for key in keys_to_remove:
                    self.errors.pop(key)

            if model_names is not None:
                for key, value in form_errors.items():
                    if key in model_names:
                        self.errors[key] = value
            else:
                self.errors.update(form_errors)

        return self.errors

    @timed
    def _attribute_names(self) -> list[str]:
        """
        Gets publicly available attribute names. Cached in `_attribute_names_cache`.
        """
        non_callables = [member[0] for member in inspect.getmembers(self, lambda x: not callable(x))]
        attribute_names = [name for name in non_callables if self._is_public(name)]

        # Add type hints for the component to the attribute names since
        # they won't be returned from `getmembers`
        for type_hint_attribute_name in get_type_hints(self).keys():
            if self._is_public(type_hint_attribute_name):
                if type_hint_attribute_name not in attribute_names:
                    attribute_names.append(type_hint_attribute_name)

        return attribute_names

    @timed
    def _attributes(self) -> dict[str, Any]:
        """
        Get publicly available attributes and their values from the component.
        """

        attribute_names = self._attribute_names_cache
        attributes = {}

        for attribute_name in attribute_names:
            attributes[attribute_name] = getattr(self, attribute_name, None)

        return attributes

    @timed
    def _set_property(
        self,
        name: str,
        value: Any,
        *,
        call_updating_method: bool = False,
        call_updated_method: bool = False,
        call_resolved_method: bool = False,
    ) -> None:
        # Get the correct value type by using the form if it is available
        data = self._attributes()

        value = cast_attribute_value(self, name, value)
        data[name] = value

        form = self._get_form(data)

        if form and name in form.fields and name in form.cleaned_data:
            # The Django form CharField validator will remove whitespace
            # from the field value. Ignore that update if it's the
            # only thing different from the validator
            # https://docs.djangoproject.com/en/stable/ref/forms/fields/#django.forms.CharField.strip
            if not hasattr(value, "strip") or form.cleaned_data[name] != value.strip():
                value = form.cleaned_data[name]

        if call_updating_method:
            updating_function_name = f"updating_{name}"

            if hasattr(self, updating_function_name):
                getattr(self, updating_function_name)(value)

        try:
            setattr(self, name, value)

            if call_updated_method:
                updated_function_name = f"updated_{name}"

                if hasattr(self, updated_function_name):
                    getattr(self, updated_function_name)(value)

            if call_resolved_method:
                resolved_function_name = f"resolved_{name}"

                if hasattr(self, resolved_function_name):
                    getattr(self, resolved_function_name)(value)
        except AttributeError:
            raise

    @timed
    def _methods(self) -> dict[str, Callable]:
        """
        Get publicly available method names and their functions from the component.
        Cached in `_methods_cache`.
        """

        if self._methods_cache:
            return self._methods_cache

        member_methods = inspect.getmembers(self, inspect.ismethod)
        public_methods = [method for method in member_methods if self._is_public(method[0])]
        methods = dict(public_methods)
        self._methods_cache = methods

        return methods

    @timed
    def _set_hook_methods_cache(self) -> None:
        """
        Caches the updating/updated/resolved attribute function names defined on the component. This includes
        hooks for nested names, e.g. `updated_book_title` for `book.title`.
        """
        hook_methods = []

        for function_name in dir(type(self)):
            prefix, _, property_name = function_name.partition("_")

            if prefix not in ("updating", "updated", "resolved") or not callable(getattr(type(self), function_name)):
                continue

            for attribute_name in self._attribute_names_cache:
                # Only objects have nested names, so `updated_name_count` is not a hook when `name` is a string
                is_nested = property_name.startswith(f"{attribute_name}_") and not isinstance(
                    getattr(self, attribute_name, None), str | bytes | int | float | Decimal | date | time | timedelta
                )

                if property_name == attribute_name or is_nested:
                    hook_methods.append(function_name)
                    break

        self._hook_methods_cache = hook_methods

    @timed
    def _set_resettable_attributes_cache(self) -> None:
        """
        Caches the attributes that are "resettable" in `_resettable_attributes_cache`.
        Cache is a dictionary with key: attribute name; value: pickled attribute value

        Examples:
            - `UnicornField`
            - Django Models without a defined pk
        """
        self._resettable_attributes_cache = {}

        for attribute_name, attribute_value in self._attributes().items():
            if isinstance(attribute_value, UnicornField):
                self._resettable_attributes_cache[attribute_name] = pickle.dumps(attribute_value)
            elif isinstance(attribute_value, Model):
                if not attribute_value.pk:
                    if attribute_name not in self._resettable_attributes_cache:
                        try:
                            self._resettable_attributes_cache[attribute_name] = pickle.dumps(attribute_value)
                        except pickle.PickleError:
                            logger.warning(f"Caching '{attribute_name}' failed because it could not be pickled.")
                            pass

    def _is_public(self, name: str) -> bool:
        """
        Determines if the name should be sent in the context.
        """

        # Ignore some standard attributes from TemplateView
        protected_names = (
            "render",
            "request",
            "args",
            "kwargs",
            "content_type",
            "extra_context",
            "http_method_names",
            "template_engine",
            "template_name",
            "template_html",
            "dispatch",
            "id",
            "get",
            "get_context_data",
            "get_template_names",
            "render_to_response",
            "http_method_not_allowed",
            "options",
            "setup",
            "fill",
            "view_is_async",
            # Component methods
            "component_id",
            "component_name",
            "component_key",
            "reset",
            "mount",
            "hydrate",
            "updating",
            "update",
            "calling",
            "called",
            "complete",
            "rendered",
            "parent_rendered",
            "validate",
            "is_valid",
            "get_frontend_context_variables",
            "errors",
            "updated",
            "resolved",
            "parent",
            "children",
            "call",
            "remove",
            "calls",
            "component_cache_key",
            "component_kwargs",
            "component_args",
            "force_render",
            # Lifecycle hooks
            "pre_parse",
            "post_parse",
            "hydrate",
            "complete",
            "rendered",
            "parent_rendered",
            "updating",
            "updated",
            "resolved",
            "calling",
            "called",
            "login_not_required",
            "form_class",
            # Shared by every instance of the component
            "Meta",
            "response_class",
        )

        # Anything inherited from the base component is internal, even if it is missing from `protected_names`.
        # Compare the attributes so that a component can still define its own, e.g. a `create` method.
        if hasattr(Component, name) and _is_inherited(type(self), name):
            return False

        excludes = []

        if hasattr(self, "Meta") and hasattr(self.Meta, "login_not_required"):
            if not isinstance(self.Meta.login_not_required, bool):
                raise AssertionError("Meta.login_not_required should be a bool")

        if hasattr(self, "Meta") and hasattr(self.Meta, "template_name"):
            if not isinstance(self.Meta.template_name, str):
                raise AssertionError("Meta.template_name should be a str")

        if hasattr(self, "Meta") and hasattr(self.Meta, "template_html"):
            if not isinstance(self.Meta.template_html, str):
                raise AssertionError("Meta.template_html should be a str")

        if hasattr(self, "Meta") and hasattr(self.Meta, "component_key"):
            if not isinstance(self.Meta.component_key, str):
                raise AssertionError("Meta.component_key should be a str")

        if hasattr(self, "Meta") and hasattr(self.Meta, "exclude"):
            if not is_non_string_sequence(self.Meta.exclude):
                raise AssertionError("Meta.exclude should be a list, tuple, or set")

            meta_exclude = cast(Sequence[str], self.Meta.exclude)

            for exclude in meta_exclude:
                if not hasattr(self, str(exclude)):
                    raise serializer.InvalidFieldNameError(field_name=str(exclude), data=self._attributes())

            excludes = meta_exclude

        return not (
            name.startswith("_") or name in protected_names or name in self._hook_methods_cache or name in excludes
        )

    @staticmethod
    @timed
    def create(
        *,
        component_id: str,
        component_name: str,
        component_key: str = "",
        parent: Optional["Component"] = None,
        request: HttpRequest | None = None,
        use_cache=True,
        component_args: list | None = None,
        kwargs: dict[str, Any] | None = None,
        check_access: Callable[[type["Component"]], None] | None = None,
    ) -> "Component":
        """
        Find and instantiate a component class based on `component_name`.

        Args:
            param component_id: Id of the component. Required.
            param component_name: Name of the component. Used to locate the correct `UnicornView`
                component class and template if necessary. Required.
            param component_key: Key of the component to allow multiple components of the same name
                to be differentiated. Optional.
            param parent: The parent component of the current component.
            param component_args: Arguments for the component passed in from the template. Defaults to `[]`.
            param kwargs: Keyword arguments for the component passed in from the template. Defaults to `{}`.
            param check_access: Called with the component class before any of the component's lifecycle methods.
                Should raise an exception to prevent the component from being used. Optional.

        Returns:
            Instantiated `UnicornView` component.
            Raises `ComponentModuleLoadError` or `ComponentClassLoadError` if the component could not be loaded.
        """
        if not component_id:
            raise AssertionError("Component id is required")
        if not component_name:
            raise AssertionError("Component name is required")

        # Validate the component name to prevent path traversal or suspicious patterns
        if ".." in component_name:
            raise AssertionError("Invalid component name")

        component_args = component_args if component_args is not None else []
        kwargs = kwargs if kwargs is not None else {}

        @timed
        def _get_component_class(module_name: str, class_name: str) -> type[Component]:
            """
            Imports a component based on module and class name.
            """
            module = importlib.import_module(module_name)
            component_class = getattr(module, class_name)

            # Never call anything else that happens to be importable
            if not isinstance(component_class, type) or not issubclass(component_class, Component):
                raise ComponentClassLoadError(
                    f"'{module_name}.{class_name}' is not a component", locations=[(module_name, class_name)]
                )

            return component_class

        def _check_access(component_class: type[Component]) -> None:
            if check_access is not None:
                check_access(component_class)

        component_cache_key = f"unicorn:component:{component_id}"
        cached_component = restore_from_cache(
            component_cache_key,
            request=request,
            check_access=check_access,
            component_name=component_name,
            parent=parent,
        )

        if not cached_component:
            # Note that `hydrate()` and `complete` don't need to be called here
            # because this path only happens for re-rendering from the view
            cached_component = constructed_views_cache.get(component_id)

            if cached_component and cached_component.component_name != component_name:
                cached_component = None

            if cached_component:
                _check_access(type(cached_component))
                cached_component.setup(request)
                cached_component._validate_called = False
                cached_component.calls = []

        if use_cache and cached_component:
            logger.debug(f"Retrieve {component_id} from constructed views cache")

            cached_component.component_args = component_args
            cached_component.component_kwargs = kwargs

            # Update self.parent to the exact in-memory parent being rendered now.
            # restore_from_cache() sets self.parent to a *copy* restored from the
            # Django cache.  That copy has correct data (thanks to cache_full_tree
            # being called in _process_request before rendering), but it is a
            # different Python object.  Pointing self.parent at the live parent
            # object means child methods/templates always see current state even for
            # changes that happen during the same rendering pass (issue #685).
            if parent is not None:
                cached_component.parent = parent

            # TODO: How should args be handled?
            # Set kwargs onto the cached component
            for key, value in kwargs.items():
                if not key.startswith("_") and hasattr(cached_component, key):
                    setattr(cached_component, key, value)

            cached_component._cache_component(parent=parent, component_args=component_args, **kwargs)

            # Call hydrate because the component will be re-rendered
            cached_component.hydrate()
            component_hydrated.send(sender=cached_component.__class__, component=cached_component)

            return cached_component

        cached_view = views_cache.get(component_id)

        if cached_view and cached_view[0] == component_name:
            (_, component_class, parent, component_args, kwargs) = cached_view
            _check_access(component_class)

            component = construct_component(
                component_class=component_class,
                component_id=component_id,
                component_name=component_name,
                component_key=component_key,
                parent=parent,
                request=request,
                component_args=component_args,
                **kwargs,
            )  # type: ignore
            logger.debug(f"Retrieve {component_id} from views cache")

            return component

        # Check for explicitly defined component
        components_setting = get_setting("COMPONENTS", {})
        component_class_from_setting = components_setting.get(component_name)

        if component_class_from_setting:
            _check_access(component_class_from_setting)

            component_from_setting = construct_component(
                component_class=component_class_from_setting,
                component_id=component_id,
                component_name=component_name,
                component_key=component_key,
                parent=parent,
                request=request,
                component_args=component_args,
                **kwargs,
            )

            component_from_setting._cache_component(parent=parent, component_args=component_args, **kwargs)

            return component_from_setting

        locations = []

        if component_name in location_cache:
            locations.append(location_cache[component_name])
        else:
            locations = get_locations(component_name)

        class_name_not_found = None
        attribute_exception = None

        for module_name, class_name in locations:
            try:
                component_class = _get_component_class(module_name, class_name)
                _check_access(component_class)

                component = construct_component(
                    component_class=component_class,
                    component_id=component_id,
                    component_name=component_name,
                    component_key=component_key,
                    parent=parent,
                    request=request,
                    component_args=component_args,
                    **kwargs,
                )

                component._cache_component(parent=parent, component_args=component_args, **kwargs)

                return component
            except ModuleNotFoundError as e:
                # Only silently skip when the module we're looking for simply doesn't
                # exist.  If a *different* module is missing it means the component file
                # was found and started executing but contains a broken import - that
                # error should be surfaced rather than swallowed.
                if e.name is None or module_name == e.name or module_name.startswith(e.name + "."):
                    logger.debug(e)
                else:
                    message = f"The component module '{module_name}' could not be loaded: {e}"
                    raise ComponentModuleLoadError(message, locations=locations) from e
            except AttributeError as e:
                logger.debug(e)
                attribute_exception = e
                class_name_not_found = f"{module_name}.{class_name}"

        if class_name_not_found is not None and attribute_exception is not None:
            message = f"The component class '{class_name_not_found}' could not be loaded: {attribute_exception}"
            raise ComponentClassLoadError(message, locations=locations) from attribute_exception

        module_name_not_found = component_name.replace("-", "_")
        message = f"The component module '{module_name_not_found}' could not be loaded."

        raise ComponentModuleLoadError(message, locations=locations)

    @classonlymethod
    def as_view(cls, **initkwargs):  # noqa: N805
        # `initkwargs` are created once when the urls are loaded, so an id in here would be shared by every user
        initkwargs["component_id"] = GENERATE_COMPONENT_ID

        if "component_name" not in initkwargs:
            module_name = cls.__module__
            module_parts = module_name.split(".")
            component_name = module_parts[len(module_parts) - 1]
            component_name = convert_to_dash_case(component_name)

            initkwargs["component_name"] = component_name

        return super().as_view(**initkwargs)


UnicornView = Component
