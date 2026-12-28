import platform
from .base import SystemBackend


def get_backend() -> SystemBackend:
    sys_name = platform.system().lower()
    if sys_name == "windows":
        from .windows_backend import WindowsBackend
        return WindowsBackend()
    from .linux_backend import LinuxBackend
    return LinuxBackend()
