from abc import ABC, abstractmethod
from pathlib import Path

LIBRARY_ROOT = Path(__file__).resolve().parent.parent


class Amalgamater(ABC):
    @abstractmethod
    def amalgamate(self, path: str | Path) -> str:
        """Return the amalgamated source for `path`."""
