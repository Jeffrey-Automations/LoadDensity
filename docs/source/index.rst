LoadDensity
===========

LoadDensity runs load tests that you describe in a JSON file, in Python, or in a window. It speaks HTTP and dozens of
other protocols, runs on Locust or on an asyncio engine of its own, writes reports, and tells your CI job whether the
result is good enough.

.. code-block:: bash

    pip install je_load_density
    loaddensity bench https://api.example.com/health --users 20 --duration 30

* :doc:`English manual <En/en_index>`
* :doc:`繁體中文手冊 <Zh/zh_index>`
* :doc:`Python API <api/python_api>`
* `Source code <https://github.com/Jeffrey-Automations/LoadDensity>`_ and
  `package <https://pypi.org/project/je-load-density/>`_, MIT license

.. toctree::
   :hidden:

   En/en_index
   Zh/zh_index
   api/python_api
