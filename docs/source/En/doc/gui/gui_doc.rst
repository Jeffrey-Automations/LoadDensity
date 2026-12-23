Desktop window
==============

The optional window sets up one test, shows it live and explains the result. It
is written with PySide6 and runs every test in a process of its own, on Locust or
on the asyncio engine.

.. code-block:: bash

    pip install "je_load_density[gui]"
    python -m je_load_density.gui

.. image:: /_static/gui_running.png
   :alt: The window during a test, with users, response time and requests per second on one time axis

Setting up a test
-----------------

* **Target.** *One address* sends one request again and again. *Action file* runs a
  JSON or YAML file, which brings its own users, duration and reports; the engine
  chosen in the window applies to its ``LD_start_test``.
* **Load.** Users, users started per second, and the duration. The sentence below
  says when all users run and for how long. It turns into a warning when the test
  would end before every user has started.
* **Engine.** Locust runs every user type. asyncio is lighter and speaks HTTP/2.
* **Save as action file** writes the form as a file that
  ``python -m je_load_density run`` executes.

A problem, such as an address without ``http://``, is named at its field, and
nothing starts. With *One address*, the window also connects to the target once
before it starts users, and says so when there is no answer.

Reading the timeline
--------------------

Three charts share one time axis:

.. list-table::
   :header-rows: 1
   :widths: 30 70

   * - Chart
     - What it shows
   * - Users
     - The planned load as a dashed outline, and the users that run on top of it.
   * - Response time
     - The median (p50) and the slowest 5 % and 1 % (p95, p99) of each second,
       failed requests included. A second without a request leaves a gap.
   * - Requests per second
     - All requests, and the failed ones once there are any.

Point at a chart to read all three at that second. With the keyboard, move to a
chart with ``Tab`` and use the left and right arrow keys; ``Escape`` returns to the
newest values. In the picture above, throughput stops growing after 16 seconds
while response times rise: the target is saturated.

Tests longer than two minutes can be viewed as a whole or for the last two
minutes. The charts keep the newest hour. **Copy values** copies one CSV row per
second for a spreadsheet.

Other tabs
----------

* **Requests** lists the newest 200 requests with status and response time. Up to
  50 failed requests stay in the list, however many successes follow.
* **Log** shows the messages of the run, 500 lines at most.
* **Saved runs** compares the runs in a SQLite file that ``LD_persist_records``
  wrote. The last column gives the change of p95 against the run before.

Addresses are shown without user names, passwords and query strings, and request
bodies and headers never leave the test process.

Language, theme and keys
------------------------

The **Display** menu switches the language (English, Traditional Chinese,
Simplified Chinese, Japanese, Korean) and the theme (dark, light, or the same as
the system). Both apply at once and are remembered. ``F5`` starts the test and
``Shift+F5`` stops it.

Placing it in another window
----------------------------

.. code-block:: python

    from je_load_density.gui.main_widget import LoadDensityWidget

    widget = LoadDensityWidget()            # dark, unless the user picked a theme
    widget = LoadDensityWidget(default_theme="light")

Call ``widget.shutdown()`` before the window around it closes. It cancels an active
test and waits for its process; it returns ``False`` if that did not work in time.
To choose the language in code, call ``language_wrapper.reset_language("Japanese")``
from ``je_load_density.gui.language_wrapper.multi_language_wrapper`` before creating
the widget, or ``widget.retranslate()`` afterwards.

How a run is supervised
-----------------------

``LoadDensityGUIThread`` starts ``je_load_density.gui.run_worker`` in a new
interpreter, so the window never loads Locust or gevent. The process reports totals,
charts and recent requests as JSON lines of at most 128 KiB, four times a second.
**Stop** asks the engine to finish and ends the process after three seconds.
Closing the window does the same and waits for it.
