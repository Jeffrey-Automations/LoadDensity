Assertions and extraction
=========================

``assertions`` check a response, and ``extract`` stores parts of it for later tasks. Both belong to HTTP tasks. The
other user types have ``expect...`` fields, see :doc:`../user_types/user_type_reference`.

.. code-block:: json

    {
      "method": "post",
      "request_url": "/login",
      "json": {"email": "${csv.users.email}", "password": "${csv.users.password}"},
      "assertions": [
        {"type": "status_code", "value": 200},
        {"type": "json_path", "path": "user.role", "value": "customer"}
      ],
      "extract": [
        {"var": "token", "from": "json_path", "path": "data.token", "required": true}
      ]
    }

Assertions
----------

.. list-table::
   :header-rows: 1
   :widths: 20 30 50

   * - ``type``
     - Other fields
     - Holds when
   * - ``status_code``
     - ``value``
     - the status is ``value``
   * - ``contains``
     - ``value``
     - the body contains the text
   * - ``not_contains``
     - ``value``
     - the body does not contain the text
   * - ``json_path``
     - ``path``, ``value``
     - the value at ``path`` equals ``value``, including its type: ``1`` is not ``"1"``
   * - ``header``
     - ``name``, ``value``
     - the header has exactly this value

A request fails at the first assertion that does not hold, and the report shows its message. Without a ``status_code``
assertion, a status of 400 or more fails the request as well. To expect an error, name it:
``{"type": "status_code", "value": 404}``.

A ``path`` is a list of keys and positions with dots between them, such as ``data.items.0.id``. It is not JSONPath:
wildcards and filters do not exist.

Extraction
----------

.. list-table::
   :header-rows: 1
   :widths: 20 80

   * - Field
     - Meaning
   * - ``var``
     - Name of the variable; later tasks use it as ``${var.name}``
   * - ``from``
     - ``json_path`` (default) with ``path``, ``header`` with ``name``, or ``status_code``
   * - ``required``
     - ``true`` fails the request when the response has no such value. Without it the variable keeps its old value.
   * - ``scope``
     - ``session`` stores a separate variable, ``${session.name}``. Default ``var``.

Use ``required`` for everything that later tasks depend on. Otherwise a login that stops returning a token shows up only
as failures further down.

Limits for the whole test, such as "95 % within 500 ms", are :doc:`SLA rules <../sla/sla_doc>`.
