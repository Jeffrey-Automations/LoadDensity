Signing in
==========

Keep passwords, tokens and keys out of action files. Read them from the environment with ``${env.NAME}``.

.. list-table::
   :header-rows: 1
   :widths: 30 70

   * - The service wants
     - Use
   * - User name and password
     - ``"auth": {"type": "basic", "username": "load", "password": "${env.PASSWORD}"}``
   * - A fixed token
     - ``"auth": {"type": "bearer", "token": "${env.TOKEN}"}``
   * - An API key in a header
     - ``"headers": {"X-Api-Key": "${env.API_KEY}"}``
   * - A login request
     - A task that extracts the token, see :doc:`../assertions/assertions_doc`. ``"skip_if": "${var.token}"`` makes a
       user log in only once.
   * - A session cookie
     - Nothing. Each user keeps the cookies that the server sets.
   * - A client certificate (mTLS)
     - ``"cert": ["client.pem", "client.key"]``
   * - OAuth 2, a signed JWT or an AWS signature
     - The Python helpers below

Other user types take their credentials in ``connection``, see :doc:`../user_types/user_types_doc`.

OAuth 2
-------

.. code-block:: python

    import os

    from je_load_density import OAuth2Client, start_test

    client = OAuth2Client(
        token_url="https://login.example.com/oauth/token",
        client_id="load-test",
        client_secret=os.environ["CLIENT_SECRET"],
        scope="orders.read",
    )
    token = client.get_client_credentials()["access_token"]

    start_test(
        {"user": "fast_http_user", "host": "https://api.example.com"}, 20, 10, 60,
        variables={"token": token},
        tasks=[{"method": "get", "request_url": "/orders",
                "auth": {"type": "bearer", "token": "${var.token}"}}],
    )

The client reuses a token until 30 seconds before it expires. ``get_password(username, password)`` and
``refresh(refresh_token)`` are the other two grants. A test that runs longer than a token is valid needs a task that
fetches a new one.

JWT
---

.. code-block:: python

    import os

    from je_load_density import decode_jwt, register_variable, sign_jwt

    token = sign_jwt({"sub": "load-user"}, secret=os.environ["JWT_SECRET"], expires_in_seconds=3600)
    register_variable("token", token)
    header, payload, signature = decode_jwt(token)          # does not check the signature

``algorithm`` is ``HS256`` (default), ``HS384`` or ``HS512`` with a shared secret, or ``RS256``, ``RS384`` or ``RS512``
with a private key in PEM format, which needs the ``auth`` extra.

AWS Signature Version 4
-----------------------

.. code-block:: python

    import os

    from je_load_density import sign_aws_request

    headers = sign_aws_request(
        "GET", "https://example-bucket.s3.eu-central-1.amazonaws.com/report.json",
        region="eu-central-1", service="s3",
        access_key=os.environ["AWS_ACCESS_KEY_ID"],
        secret_key=os.environ["AWS_SECRET_ACCESS_KEY"],
        session_token=os.environ.get("AWS_SESSION_TOKEN"),
    )
    task = {"method": "get", "request_url": "https://example-bucket.s3.eu-central-1.amazonaws.com/report.json",
            "headers": headers}

AWS accepts a signature for about five minutes and only for exactly this request, so sign shortly before a short test.
