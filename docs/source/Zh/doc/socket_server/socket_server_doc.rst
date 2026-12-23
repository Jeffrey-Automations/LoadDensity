遠端控制
========

``loaddensity serve`` 會等待以 TCP 送來的動作檔並執行。編輯器或另一台機器上的測試工具等程式，可以用它啟動測試。

.. warning::

   能夠連線的人就能在這台機器上執行命令。為了相容較舊的程式，預設沒有登入機制也沒有加密，只有在 ``localhost`` 上才安全。
   其他情況請使用 ``--framed``、token 與 TLS。

.. code-block:: bash

    export LOAD_DENSITY_SOCKET_TOKEN=...
    loaddensity serve --host 0.0.0.0 --port 9940 --framed --tls-cert server.crt --tls-key server.key

.. list-table::
   :header-rows: 1
   :widths: 30 70

   * - 選項
     - 意義
   * - ``--host``、``--port``
     - 位址，預設為 ``localhost`` 與 9940
   * - ``--framed``
     - 在每則訊息前傳送長度，讓較長的動作檔能完整送達。每則最多 1 MiB。
   * - ``--token``
     - 每則訊息都必須包含的密鑰。建議使用 ``LOAD_DENSITY_SOCKET_TOKEN`` 變數，因為這台機器的其他使用者看得到選項。
   * - ``--tls-cert``、``--tls-key``
     - 加密用的憑證與金鑰，使用 TLS 1.2 以上版本

傳送動作檔
----------

使用 ``--framed`` 時，一則訊息是四個位元組的長度（高位在前），接著是 JSON。回應的格式相同，每個命令一則，最後一則是
``Return_Data_Over_JE``。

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

``{"token": "...", "op": "quit"}`` 會結束伺服器。

沒有 ``--framed`` 時，訊息是最多 8 KiB 的純 JSON，文字 ``quit_server`` 會結束伺服器。

在 Python 中以 ``start_load_density_socket_server(host, port, framed=True, token=...)`` 啟動。
