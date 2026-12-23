"""
Finite state machine scenario runner.

Given a task list whose entries declare ``state`` + ``transitions``, the
FSM picks the next task based on the most recent task's outcome. This
complements the ``sequence`` / ``weighted`` / ``conditional`` scenario
modes by letting authors express stateful flows (login → browse →
checkout → retry) in JSON.

Each task entry::

    {"state": "login", ...payload..., "transitions": {
        "success": "browse",
        "failure": "login",
        "default": "browse"
    }, "max_visits": 3}

A journey starts at the first state and ends at a state without a
matching transition, at one that was visited ``max_visits`` times, or
after ``max_steps`` tasks. The runner does not execute tasks; the
scenario driver of each engine does and reports the outcome:
``success``, ``failure``, or ``skipped`` when ``run_if`` / ``skip_if``
kept the task from running.
"""

from collections import Counter
from enum import Enum
from typing import Any, Callable, Dict, List, Optional

DEFAULT_MAX_STEPS = 100


class StepResult(str, Enum):
    """The outcomes that the scenario drivers report."""

    SUCCESS = "success"
    FAILURE = "failure"
    SKIPPED = "skipped"


class FsmRunner:
    """Stateless next-state selector for FSM scenarios."""

    def __init__(self, tasks: List[Dict[str, Any]]) -> None:
        self._tasks_by_state: Dict[str, Dict[str, Any]] = {}
        self._initial: Optional[str] = None
        for task in tasks:
            state = str(task.get("state", "") or "")
            if not state:
                continue
            self._tasks_by_state[state] = task
            if self._initial is None:
                self._initial = state

    @property
    def initial_state(self) -> Optional[str]:
        return self._initial

    def task_for(self, state: str) -> Optional[Dict[str, Any]]:
        return self._tasks_by_state.get(state)

    def next_state(self, current_state: str, outcome: str) -> Optional[str]:
        """Return the state to go to; it may be the current one, to repeat it."""
        task = self._tasks_by_state.get(current_state)
        if task is None:
            return None
        transitions = task.get("transitions") or {}
        if not isinstance(transitions, dict):
            return None
        return transitions.get(outcome) or transitions.get("default")

    def begin(self, max_steps: int = DEFAULT_MAX_STEPS) -> "FsmJourney":
        """Start a journey at the first state."""
        return FsmJourney(self, max_steps)

    def run(
        self,
        executor: Callable[[Dict[str, Any]], Any],
        max_steps: int = DEFAULT_MAX_STEPS,
    ) -> List[Dict[str, Any]]:
        """
        Drive the FSM until a terminal state or ``max_steps``.

        ``executor`` is a callable that takes the task dict and returns
        a string outcome (typically ``"success"`` / ``"failure"``).
        """
        history: List[Dict[str, Any]] = []
        journey = self.begin(max_steps)
        while journey.task is not None:
            state, outcome = journey.state, executor(journey.task)
            history.append({"state": state, "outcome": outcome})
            journey.advance(str(outcome))
        return history


class FsmJourney:
    """One walk through the states; :attr:`task` is what to execute next, ``None`` at the end."""

    def __init__(self, runner: FsmRunner, max_steps: int) -> None:
        self.state: Optional[str] = None
        self.task: Optional[Dict[str, Any]] = None
        self._runner = runner
        self._steps_left = max_steps
        self._visits: Counter = Counter()
        self._enter(runner.initial_state)

    def advance(self, outcome: str) -> None:
        """Move on after the current task ended with ``outcome``."""
        self._enter(None if self.state is None else self._runner.next_state(self.state, outcome))

    def _enter(self, state: Optional[str]) -> None:
        task = None if state is None or self._steps_left <= 0 else self._runner.task_for(state)
        if task is not None and self._visits[state] >= task.get("max_visits", self._steps_left + self._visits[state]):
            task = None
        self.state = None if task is None else state
        self.task = task
        self._visits[state] += 1
        self._steps_left -= 1


def check_fsm(tasks: List[Dict[str, Any]], max_steps: Any = DEFAULT_MAX_STEPS) -> None:
    """Raise ``ValueError`` for states and transitions that could not work."""
    _positive(max_steps, "max_steps")
    states = [task.get("state") for task in tasks]
    if not all(isinstance(state, str) and state for state in states):
        raise ValueError("Every task of an fsm scenario needs a state name")
    repeated = sorted(state for state, count in Counter(states).items() if count > 1)
    if repeated:
        raise ValueError(f"States must be unique: {', '.join(repeated)}")
    for task in tasks:
        transitions = task.get("transitions") or {}
        if not isinstance(transitions, dict):
            raise ValueError(f"transitions of state {task['state']!r} must be a mapping")
        unknown = [target for target in transitions.values() if target is not None and target not in states]
        if unknown:
            raise ValueError(f"State {task['state']!r} leads to unknown state {unknown[0]!r}")
        _positive(task.get("max_visits", 1), f"max_visits of state {task['state']!r}")


def _positive(value: Any, name: str) -> None:
    if isinstance(value, bool) or not isinstance(value, int) or value < 1:
        raise ValueError(f"{name} must be a positive integer")
