"""Load Locust in a process that may have loaded an HTTP library before."""

import os
import sys
import warnings


def load_locust() -> None:
    """Import Locust, and let modules that already hold ``ssl.SSLContext`` use the class that gevent puts in its place.

    Locust lets gevent replace the network modules when it is imported. A module that did
    ``from ssl import SSLContext`` before, as urllib3 and so ``requests`` do, would keep the old class,
    whose settings then call themselves until Python raises ``RecursionError``.
    """
    if "locust" in sys.modules:
        return
    if not os.environ.get("LOCUST_SKIP_MONKEY_PATCH"):  # the variable with which Locust leaves the modules alone
        _patch_network_modules()
    import locust  # noqa: F401


def _patch_network_modules() -> None:
    from gevent import monkey
    from gevent import ssl as gevent_ssl

    with warnings.catch_warnings():
        warnings.filterwarnings("ignore", "Monkey-patching ssl after ssl", monkey.MonkeyPatchWarning)
        monkey.patch_all()
    for name, module in sys.modules.copy().items():
        if name == "ssl" or name.startswith("gevent."):
            continue
        if getattr(module, "__dict__", {}).get("SSLContext") is gevent_ssl.orig_SSLContext:
            module.SSLContext = gevent_ssl.SSLContext
