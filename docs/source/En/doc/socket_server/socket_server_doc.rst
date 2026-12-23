Remote control
==============

``loaddensity serve`` waits for action files sent over TCP and runs them. Other programs, such as an editor or a test
runner on another machine, use it to start tests.

.. warning::

   Whoever can connect can run commands on this machine. The defaults have no login and no encryption, for older
   programs. They are only safe on ``localhost``. Everywhere else use ``--framed``, a token and TLS.

.. code-block:: bash

    export LOAD_DENSITY_SOCKET_TOKEN=...
    loaddensity serve --host 0.0.0.0 --port 9940 --framed --tls-cert server.crt --tls-key server.key

.. list-table::
   :header-rows: 1
   :widths: 30 70

   * - Option
     - Meaning
   * - ``--host``, ``--port``
     - Address, ``localhost`` and 9940 by default
   * - ``--framed``
     - Send the length before each message, so that long action files arrive whole. Up to 1 MiB each.
   * - ``--token``
     - Secret that every message must contain. Prefer the variable ``LOAD_DENSITY_SOCKET_TOKEN``: other users of the
       machine can see options.
   * - ``--tls-cert``, ``--tls-key``
     - Certificate and key for encryption, TLS 1.2 or newer

Send an action file
-------------------

With ``--framed``, a message is its length as four bytes, highest first, and then JSON. The answers have the same form,
one for each command, and ``Return_Data_Over_JE`` comes last.

.. code-block:: python

    import json
    import os
    import socket
    import ssl
    import struct

    def receive(connection: socket.socket, size: int) -> bytes:
        data = b""
        while len(data) < size:
            part = connection.recv(size - len(data))
            if not part:
                raise ConnectionError("the server closed the connection")
            data += part
        return data

    message = json.dumps({
        "token": os.environ["LOAD_DENSITY_SOCKET_TOKEN"],
        "command": {"load_density": [["LD_summary"]]},
    }).encode()

    context = ssl.create_default_context(cafile="server.crt")
    with socket.create_connection(("load.example.com", 9940)) as plain:
        with context.wrap_socket(plain, server_hostname="load.example.com") as connection:
            connection.sendall(struct.pack("!I", len(message)) + message)
            while True:
                (size,) = struct.unpack("!I", receive(connection, 4))
                answer = receive(connection, size).decode()
                if answer.startswith("Return_Data_Over_JE"):
                    break
                print(answer)

``{"token": "...", "op": "quit"}`` ends the server.

Without ``--framed`` the message is the plain JSON of at most 8 KiB, and the text ``quit_server`` ends the server.

In Python, ``start_load_density_socket_server(host, port, framed=True, token=...)`` starts it.
