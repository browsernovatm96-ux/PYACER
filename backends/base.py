from abc import ABC, abstractmethod
from pathlib import Path


class SystemBackend(ABC):
    @abstractmethod
    def get_clean_targets(self) -> dict[str, Path]:
        pass

    @abstractmethod
    def list_startups(self) -> list[dict[str, str]]:
        pass

    @abstractmethod
    def list_services(self) -> list[dict[str, str]]:
        pass

    @abstractmethod
    def list_installed_apps(self) -> list[dict[str, str]]:
        pass
