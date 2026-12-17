"""Task interfaces."""
from __future__ import annotations

from abc import ABC, abstractmethod
from typing import Any, Dict, Tuple

from ..types import InstanceResult


class Episode(ABC):
    """One generated instance.

    The episode owns the hidden state and the verifier.  The agent only ever
    sees observations returned by reset()/step() and the public spec.
    """

    tier: str = "?"
    family: str = "?"
    level: int = 0
    task_id: str = ""

    @property
    @abstractmethod
    def spec(self) -> Dict[str, Any]:
        """Public task specification passed to Agent.reset()."""

    @abstractmethod
    def reset(self) -> Dict[str, Any]:
        """Start the episode and return the first observation."""

    @abstractmethod
    def step(self, action: Dict[str, Any]) -> Tuple[Dict[str, Any], bool, Dict[str, Any]]:
        """Apply an action. Returns (observation, done, info)."""

    @abstractmethod
    def result(self) -> InstanceResult:
        """Final score. Must be safe to call after an aborted run."""
