Errors
======

In an action file an error stops only the command it happens in. The message is printed, the next command runs, and the
command line returns an error code at the end. In Python the functions raise these exceptions:

.. code-block:: text

    LoadDensityTestException
    ├── PreflightError                          a server cannot be reached before the test
    ├── RunAbortedError                         the test was stopped
    │   ├── CircuitOpenError                    ... by the failure budget
    │   └── SlaBreachError                      ... by the SLA guard
    ├── LoadDensityAssertException              assert_sla found a broken rule
    ├── LoadDensityTestExecuteException         wrong action file or unknown command
    ├── LoadDensityTestJsonException            the file is not valid JSON
    ├── LoadDensityAddCommandException          add_command_to_executor got something that is not a function
    ├── LoadDensityHTMLException                report without records
    ├── LoadDensityGenerateJsonReportException  report without records
    ├── XMLException, XMLTypeException          the XML helpers got wrong data
    └── CallbackExecutorException               wrong use of the callback executor

They are in ``je_load_density.utils.exception.exceptions``, except ``PreflightError``, ``RunAbortedError`` and its two
kinds, which can be imported from ``je_load_density``.

.. code-block:: python

    from je_load_density import PreflightError, RunAbortedError, start_test

    try:
        start_test({"user": "http_user", "host": "https://api.example.com"}, preflight=True,
                   tasks=[{"method": "get", "request_url": "/products"}])
    except PreflightError as error:
        print("not started:", error)
    except RunAbortedError as error:
        print("stopped early:", error)

``CloudLaunchError`` and ``ClusterError`` belong to :doc:`../distributed/distributed_doc`. A missing extra raises an
error that names the ``pip install`` command.

A failed request is not an exception. It is recorded as a failure, and the user goes on.
