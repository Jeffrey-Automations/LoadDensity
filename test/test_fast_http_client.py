"""The options of a fast HTTP request reach the client instead of the query string."""

import ssl
from types import SimpleNamespace

import pytest
from locust.env import Environment

from je_load_density.wrapper.user_template import fast_http_client
from je_load_density.wrapper.user_template.fast_http_user_template import FastHttpUserWrapper
from je_load_density.wrapper.user_template.request_executor import execute_task


@pytest.fixture
def user():
    environment = Environment(user_classes=[FastHttpUserWrapper])
    results = []
    environment.events.request.add_listener(lambda exception, **_kwargs: results.append(exception))
    created = FastHttpUserWrapper(environment)
    created.results = results
    return created


def test_options_are_not_sent_as_query_parameters(user, server_port):
    url = f"http://127.0.0.1:{server_port}/echo"
    seen = user.method["get"](url, params={"page": 1}, timeout=5, verify=False, cookies={"a": "1", "b": "2"}).json()
    assert seen["path"] == "/echo?page=1"
    assert seen["cookie"] == "a=1; b=2"
    assert user.results == [None]


def test_task_with_every_option_and_a_name_is_sent(user, server_port):
    task = {"method": "get", "request_url": f"http://127.0.0.1:{server_port}/echo", "name": "echo", "timeout": 5,
            "allow_redirects": False, "assertions": [{"type": "json_path", "path": "path", "value": "/echo"}]}
    execute_task(user.method, task)
    assert user.results == [None]


def test_request_cookies_join_the_ones_of_the_session():
    jar = SimpleNamespace(add_cookie_header=lambda request: request.add_unredirected_header("Cookie", "session=s"))
    session = SimpleNamespace(cookiejar=jar, _build_url=lambda path: "http://localhost" + path)
    headers = fast_http_client._with_cookies(session, "/", {"X": "1"}, {"a": "1"})
    assert headers == {"X": "1", "Cookie": "session=s; a=1"}


def test_timeout_ends_the_request_and_fails_it(user, server_port):
    response = user.method["get"](f"http://127.0.0.1:{server_port}/slow", timeout="0.2")
    assert response.status_code == 0
    assert len(user.results) == 1
    assert "0.2" in str(user.results[0])


def test_requests_that_verify_get_a_session_of_their_own(user):
    client = fast_http_client.FastHttpClient(user)
    assert client._session(None, None) is client._session(False, None) is user.client
    verified = client._session(True, None)
    assert verified is client._session(True, None) is not user.client
    assert verified.client.cookiejar is user.client.cookiejar


def test_client_certificate_does_not_turn_verification_on(user, monkeypatch):
    opened = []
    monkeypatch.setattr(fast_http_client, "_tls_context", lambda *_settings: ssl.create_default_context())
    monkeypatch.setattr(fast_http_client, "FastHttpSession",
                        lambda insecure, **_rest: opened.append(insecure) or SimpleNamespace(client=SimpleNamespace()))
    client = fast_http_client.FastHttpClient(user)
    for verify in (None, False, True, "ca.pem"):
        client._session(verify, ["client.pem", "client.key"])
    assert opened == [True, True, False, False]


@pytest.mark.parametrize("verify,mode", [(True, ssl.CERT_REQUIRED), (False, ssl.CERT_NONE), (None, ssl.CERT_NONE)])
def test_tls_context_follows_verify(verify, mode):
    assert fast_http_client._tls_context(verify, None).verify_mode == mode
