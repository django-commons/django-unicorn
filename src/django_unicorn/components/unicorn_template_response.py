import logging
import re
from collections import deque

import orjson
from django.conf import settings
from django.template.backends.django import Template
from django.template.response import TemplateResponse
from lxml import html

from django_unicorn.cacher import cache_tree_after_render
from django_unicorn.decorators import timed
from django_unicorn.errors import (
    MissingComponentElementError,
    MissingComponentViewElementError,
    MultipleRootComponentElementError,
    NoRootComponentElementError,
)
from django_unicorn.settings import get_minify_html_enabled
from django_unicorn.signals import component_rendered
from django_unicorn.utils import generate_checksum, generate_component_checksum, html_element_to_string

logger = logging.getLogger(__name__)


# https://developer.mozilla.org/en-US/docs/Glossary/Empty_element
EMPTY_ELEMENTS = (
    "<area>",
    "<base>",
    "<br>",
    "<col>",
    "<embed>",
    "<hr>",
    "<img>",
    "<input>",
    "<link>",
    "<meta>",
    "<param>",
    "<source>",
    "<track>",
    "<wbr>",
)


# Comments are allowed before the doctype, e.g. a license
DOCTYPE_RE = re.compile(r"\s*((?:<!--(?:(?!-->).)*-->\s*)*<!doctype[^>]*>)", re.IGNORECASE | re.DOTALL)


def is_html_well_formed(html_content: str) -> bool:
    """
    Whether the passed-in HTML is missing any closing elements which can cause issues when rendering.
    """

    tag_list = re.split("(<[^>!]*>)", html_content)[1::2]
    stack: deque[str] = deque()

    for tag in tag_list:
        if "/" not in tag:
            cleaned_tag = re.sub(r"(<([\w\-]+)[^>!]*>)", r"<\2>", tag)

            if cleaned_tag not in EMPTY_ELEMENTS:
                stack.append(cleaned_tag)
        elif len(stack) > 0 and (tag.replace("/", "") == stack[len(stack) - 1]):
            stack.pop()

    return len(stack) == 0


def parse_fragments(content: str) -> str | list:
    """
    Parses the content once, so that the result can be used for `assert_has_single_wrapper_element` and
    `get_root_element`. Content that is a whole page is returned as it is.

    Raises `MissingComponentElementError` if the content can't be parsed.
    """

    if "<html" in content.lower():
        return content

    try:
        return html.fragments_fromstring(content)
    except Exception as e:
        raise MissingComponentElementError(f"Failed to parse component HTML: {e}") from e


def get_root_element(content: str | list | html.HtmlElement) -> html.HtmlElement:
    """Gets the first tag element for the component or the first element with a `unicorn:view` attribute for a direct
    view.

    Returns:
        lxml element.

        Raises `Exception` if an element cannot be found.
    """
    try:
        if isinstance(content, html.HtmlElement):
            return content

        if isinstance(content, str) and "<html" in content.lower():
            root_element = html.fromstring(content)
        else:
            # The fragments are a list of elements/strings
            fragments = parse_fragments(content) if isinstance(content, str) else content
            elements = [f for f in fragments if isinstance(f, html.HtmlElement) and f.tag != "script"]

            if not elements:
                raise MissingComponentElementError("No root element for the component was found")

            root_element = elements[0]
    except MissingComponentViewElementError:
        # Re-raise this specific error
        raise
    except Exception as e:
        if isinstance(e, MissingComponentElementError):
            raise
        raise MissingComponentElementError(f"Failed to parse component HTML: {e}") from e

    if root_element.tag == "html":
        # Check for unicorn:view in descendants
        view_element = None
        for element in root_element.iter():
            if "unicorn:view" in element.attrib or "u:view" in element.attrib:
                view_element = element
                break

        if view_element is None:
            raise MissingComponentViewElementError(
                "An element with an `unicorn:view` attribute is required for a direct view"
            )
        return view_element

    return root_element


def assert_has_single_wrapper_element(content: str | list | html.HtmlElement, component_name: str) -> None:
    """Assert that there is only one root element."""
    try:
        if isinstance(content, html.HtmlElement):
            elements = [content]
        else:
            fragments = html.fragments_fromstring(content) if isinstance(content, str) else content
            elements = [f for f in fragments if isinstance(f, html.HtmlElement) and (f.tag != "script" or f.attrib)]
    except Exception:
        # Should have been caught by get_root_element usually
        return

    # Check if any element has unicorn:view or u:view - these are direct views
    # and should skip the multiple root check
    for element in elements:
        has_view = "unicorn:view" in element.attrib or "u:view" in element.attrib
        has_poll = "unicorn:poll" in element.attrib or "u:poll" in element.attrib

        if has_view or (has_view and has_poll):
            # If the root element is a direct view (with or without poll), skip the check
            return

    if len(elements) > 1:
        raise MultipleRootComponentElementError(
            f"The '{component_name}' component appears to have multiple root elements."
        )

    if not elements:
        raise NoRootComponentElementError(f"The '{component_name}' component does not appear to have one root element.")

    if f"<{elements[0].tag}>" in EMPTY_ELEMENTS:
        raise NoRootComponentElementError(
            f"The '{component_name}' component root element cannot be a void element like <{elements[0].tag}>. "
            "It must be a wrapping element."
        )


def get_page_html(root_element: html.HtmlElement, content: str) -> str:
    """
    Gets the HTML of the whole page that contains the root element of a direct view.
    """

    # Keep `meta` elements with a content type because `lxml` removes them by default
    page = html_element_to_string(root_element.getroottree().getroot(), include_meta_content_type=True)

    # Use the original doctype because `lxml` makes one up for a page that does not have it
    doctype = DOCTYPE_RE.match(content)

    return f"{doctype.group(1)}\n{page}" if doctype else page


class UnicornTemplateResponse(TemplateResponse):
    def __init__(
        self,
        template,
        request,
        *,
        context=None,
        content_type=None,
        status=None,
        charset=None,
        using=None,
        component=None,
        init_js=False,
        epoch="",
        **kwargs,  # noqa: ARG002
    ):
        super().__init__(
            template=template,
            request=request,
            context=context,
            content_type=content_type,
            status=status,
            charset=charset,
            using=using,
        )

        self.component = component
        self.init_js = init_js
        self.epoch = epoch or ""

    def resolve_template(self, template):
        """Override the TemplateResponseMixin to resolve a list of Templates.

        Calls the super which accepts a template object, path-to-template, or list of paths if the first
        object in the sequence is not a Template.
        """

        if isinstance(template, list | tuple):
            if isinstance(template[0], Template):
                return template[0]

        return super().resolve_template(template)

    @timed
    def render(self):
        with cache_tree_after_render():
            return self._render()

    def _render(self):
        response = super().render()

        if not self.component or not self.component.component_id:
            return response

        content = response.content.decode("utf-8")

        # Only check if HTML is well-formed in DEBUG mode
        if settings.DEBUG and not is_html_well_formed(content):
            logger.warning(
                f"The HTML in '{self.component.component_name}' appears to be missing a closing tag. "
                "That can potentially cause errors in Unicorn."
            )

        parsed_content = parse_fragments(content)

        try:
            assert_has_single_wrapper_element(parsed_content, self.component.component_name)
        except (NoRootComponentElementError, MultipleRootComponentElementError) as ex:
            logger.warning(ex)

        root_element = get_root_element(parsed_content)

        # Prepare Data
        frontend_context_variables = self.component.get_frontend_context_variables()
        frontend_context_variables_dict = orjson.loads(frontend_context_variables)
        data_checksum = generate_component_checksum(
            frontend_context_variables_dict,
            component_id=self.component.component_id,
            component_name=self.component.component_name,
        )

        # Modify Attributes
        root_element.set("unicorn:id", self.component.component_id)
        if hasattr(self.component, "component_name"):
            root_element.set("unicorn:name", self.component.component_name)
        root_element.set("unicorn:key", str(self.component.component_key or ""))
        root_element.set("unicorn:data", frontend_context_variables)
        root_element.set("unicorn:calls", orjson.dumps(self.component.calls).decode("utf-8"))

        # Calculate content hash (without script and without checksum)
        rendered_template_no_script = html_element_to_string(root_element)
        content_hash = generate_checksum(rendered_template_no_script)
        self.component._content_hash = content_hash

        # Set the data checksum on the root element
        root_element.set("unicorn:meta", data_checksum)

        rendered_template = html_element_to_string(root_element)

        self.component.rendered(rendered_template)
        component_rendered.send(sender=self.component.__class__, component=self.component, html=rendered_template)

        response_html = rendered_template

        # The first render of a direct view is the whole page, but updates only replace the component
        is_direct_view = "unicorn:view" in root_element.attrib or "u:view" in root_element.attrib

        if self.init_js and is_direct_view and "<html" in content.lower():
            response_html = get_page_html(root_element, content)

        response.content = response_html

        if get_minify_html_enabled():
            from htmlmin import minify  # noqa: PLC0415  # type: ignore

            # Keep escaped characters because some elements, e.g. `noscript`, need them in attributes
            minified_html = minify(response.content.decode(), convert_charrefs=False)
            if len(minified_html) < len(response_html):
                response.content = minified_html

        return response
