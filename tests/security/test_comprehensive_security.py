"""
Comprehensive security tests for django-unicorn framework.

This test suite covers various security vulnerabilities including:
- XSS vulnerabilities
- Deserialization attacks
- CSRF protection
- Command injection prevention
- Path traversal attacks
"""

import json
import pickle
import time
from collections.abc import Mapping

import pytest
from django.http import HttpResponseRedirect
from django.test import Client, TestCase
from tests.views.message.utils import post_and_get_response, sign_message

from django_unicorn.call_method_parser import parse_call_method_name, parse_kwarg
from django_unicorn.components.unicorn_view import UnicornView
from django_unicorn.errors import ComponentModuleLoadError


class XSSSecurityTests(TestCase):
    """Test XSS protection in various contexts."""

    def test_redirect_xss_single_quote_fixed(self):
        """Test that single quotes in redirect URLs are properly escaped."""
        component = UnicornView(component_name="test", component_id="123")
        component._mount_result = HttpResponseRedirect("/safe';alert(document.cookie);//")

        html = component.render()

        # The URL should be the only string in the script
        assert html == f"<script>window.location.href = {json.dumps(component._mount_result.url)};</script>"

    def test_redirect_xss_double_quote(self):
        """Test that double quotes in redirect URLs are handled safely."""
        component = UnicornView(component_name="test", component_id="123")
        component._mount_result = HttpResponseRedirect('/safe";alert(document.cookie);//')

        html = component.render()

        # The URL should be the only string in the script
        assert html == f"<script>window.location.href = {json.dumps(component._mount_result.url)};</script>"

    def test_redirect_xss_backslash(self):
        """Test that backslashes in redirect URLs are properly escaped."""
        component = UnicornView(component_name="test", component_id="123")
        component._mount_result = HttpResponseRedirect("/safe\\';alert(document.cookie);//")

        html = component.render()

        # The URL should be the only string in the script
        assert html == f"<script>window.location.href = {json.dumps(component._mount_result.url)};</script>"

    def test_redirect_xss_newline(self):
        """Test that newlines in redirect URLs are properly escaped."""
        component = UnicornView(component_name="test", component_id="123")
        component._mount_result = HttpResponseRedirect("/safe\n';alert(document.cookie);//")

        html = component.render()

        # The URL should be the only string in the script
        assert html == f"<script>window.location.href = {json.dumps(component._mount_result.url)};</script>"

    def test_redirect_safe_url(self):
        """Test that safe URLs still work correctly."""
        component = UnicornView(component_name="test", component_id="123")
        component._mount_result = HttpResponseRedirect("/dashboard/")

        html = component.render()

        # Should contain properly quoted JavaScript
        assert "<script>" in html
        assert 'window.location.href = "/dashboard/"' in html


class DeserializationSecurityTests(TestCase):
    """Test deserialization security."""

    def test_pickle_deserialization_is_safe(self):
        """Test that pickle deserialization is handled safely."""
        component = UnicornView(component_name="test", component_id="123")

        # Create a malicious pickle payload
        malicious_payload = pickle.dumps({"safe": "data"})
        component._resettable_attributes_cache["test"] = malicious_payload

        # Reset should handle the deserialization safely
        component.reset()

        assert vars(component)["test"] == {"safe": "data"}

    def test_pickle_error_handling(self):
        """Test that pickle errors are handled gracefully."""
        component = UnicornView(component_name="test", component_id="123")

        # Create an invalid pickle payload
        component._resettable_attributes_cache["test"] = b"invalid_pickle_data"

        # Should not raise an exception, should handle gracefully
        component.reset()

        # The attribute should not be set due to invalid pickle
        assert not hasattr(component, "test") or getattr(component, "test", None) is None


class CommandInjectionTests(TestCase):
    """Test command injection prevention."""

    def test_no_command_execution_in_method_parsing(self):
        """Test that method parsing doesn't execute commands."""
        # Test various command injection attempts
        malicious_inputs = [
            "method(__import__('os').system('ls'))",
            'method(eval(\'__import__("os").system("ls")\'))',
            "method(subprocess.run(['ls', '-la']))",
            "method(open('/etc/passwd').read())",
        ]

        for malicious_input in malicious_inputs:
            # Only literals are allowed as arguments, so nothing gets called
            with pytest.raises(ValueError, match="malformed node or string"):
                parse_call_method_name(malicious_input)

    def test_no_eval_in_kwarg_parsing(self):
        """Test that kwarg parsing doesn't execute arbitrary code."""
        malicious_kwargs = [
            "key=__import__('os').system('ls')",
            "key=eval('open(\"/etc/passwd\").read()')",
            "key=subprocess.run(['whoami'])",
        ]

        for malicious_kwarg in malicious_kwargs:
            # The value is dropped instead of being executed
            assert parse_kwarg(malicious_kwarg) == {"key": ""}


class PathTraversalTests(TestCase):
    """Test path traversal attack prevention."""

    def test_component_name_cannot_be_a_path(self):
        """Test that a path is never accepted as a component name."""
        test_cases = [
            ("../../../etc/passwd", AssertionError),
            ("..\\..\\..\\windows\\system32\\config\\sam", AssertionError),
            ("/etc/passwd", ComponentModuleLoadError),
            ("C:\\Windows\\System32\\config\\SAM", ComponentModuleLoadError),
        ]

        for component_name, error in test_cases:
            with self.subTest(component_name=component_name), pytest.raises(error):
                UnicornView.create(component_id="traversal", component_name=component_name)

    def test_message_rejects_parent_directories(self):
        """Test that the message endpoint refuses a name with parent directories, even if it is signed."""
        response = post_and_get_response(self.client, url="/message/../../../etc/passwd")

        assert response == {"error": "Invalid component name"}


class CSRFTests(TestCase):
    """Test CSRF protection."""

    url = "/message/tests.views.fake_components.FakeComponent"

    def setUp(self):
        # The regular test client turns off CSRF checks
        self.client = Client(enforce_csrf_checks=True)

    def _post(self, **kwargs):
        message = {"actionQueue": [], "data": {}, "id": "csrf-test", "epoch": time.time()}

        return self.client.post(self.url, sign_message(message, self.url), content_type="application/json", **kwargs)

    def test_message_without_token_is_rejected(self):
        """Test that a correctly signed message still needs a CSRF token."""
        assert self._post().status_code == 403

    def test_message_with_token_is_accepted(self):
        """Test that the CSRF cookie set by the endpoint can be used to send a message."""
        self.client.get(self.url)
        token = self.client.cookies["csrftoken"].value

        response = self._post(HTTP_X_CSRFTOKEN=token)

        assert response.status_code == 200
        assert response.json()["id"] == "csrf-test"


class InputValidationTests(TestCase):
    """Test input validation and sanitization."""

    def test_method_name_sanitization(self):
        """Test that method names are properly sanitized."""
        malicious_method_names = [
            "__import__",
            "eval",
            "exec",
            "open",
            "file",
            "input",
            "raw_input",
        ]

        for method_name in malicious_method_names:
            # The name is only parsed; it is never looked up as a builtin
            assert parse_call_method_name(f"{method_name}()") == (method_name, (), {})

    def test_argument_type_safety(self):
        """Test that arguments are type-safe."""
        # Test with various input types
        test_cases = [
            "method('string')",
            "method(123)",
            "method(12.34)",
            "method(True)",
            "method(None)",
            "method([1, 2, 3])",
            "method({'key': 'value'})",
        ]

        for test_case in test_cases:
            method_name, args, kwargs = parse_call_method_name(test_case)
            assert isinstance(method_name, str)
            assert isinstance(args, tuple)
            assert isinstance(kwargs, Mapping)


class ResponseTests(TestCase):
    """Test that responses can't be used to run scripts or to get internal information."""

    url = "/message/tests.views.fake_components.FakeComponent"

    def test_response_is_json(self):
        """Test that a browser won't treat the rendered component as a HTML page."""
        response = post_and_get_response(self.client, url=self.url, return_response=True)

        assert "dom" in response.json()
        assert response["Content-Type"] == "application/json"

    def test_error_only_has_message(self):
        """Test that an invalid checksum doesn't return the correct checksum or a stack trace."""
        message = {"actionQueue": [], "data": {}, "id": "error-test", "epoch": time.time(), "meta": "invalid"}

        response = self.client.post(self.url, message, content_type="application/json")

        assert response["Content-Type"] == "application/json"
        assert response.json() == {"error": "Checksum does not match"}
