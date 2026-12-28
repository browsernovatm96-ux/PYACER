import os
import subprocess
from pathlib import Path
from .base import SystemBackend


class WindowsBackend(SystemBackend):
    def get_clean_targets(self) -> dict[str, Path]:
        targets: dict[str, Path] = {}
        for env_key, label in [("TEMP", "User Temp (%TEMP%)"), ("TMP", "User Tmp (%TMP%)")]:
            val = os.environ.get(env_key)
            if val:
                p = Path(val)
                if p.exists():
                    targets[label] = p
        return targets

    def list_startups(self) -> list[dict[str, str]]:
        items: list[dict[str, str]] = []
        try:
            import winreg
            key_path = r"Software\Microsoft\Windows\CurrentVersion\Run"
            with winreg.OpenKey(winreg.HKEY_CURRENT_USER, key_path) as key:
                i = 0
                while True:
                    try:
                        name, val, _ = winreg.EnumValue(key, i)
                        items.append({"name": str(name), "command": str(val), "status": "Enabled"})
                        i += 1
                    except OSError:
                        break
        except Exception as exc:
            items.append({"name": "Registry read unavailable", "command": str(exc), "status": "N/A"})
        return items

    def list_services(self) -> list[dict[str, str]]:
        items: list[dict[str, str]] = []
        try:
            out = subprocess.check_output(
                ["sc", "query", "type=", "service", "state=", "all"],
                text=True,
                stderr=subprocess.DEVNULL,
                timeout=10,
            )
            name = ""
            state = ""
            for line in out.splitlines():
                s = line.strip()
                if s.startswith("SERVICE_NAME:"):
                    name = s.split(":", 1)[1].strip()
                elif s.startswith("STATE"):
                    state = s.split(":", 1)[1].strip()
                    if name:
                        items.append({"name": name, "state": state, "sub": "service"})
                        name = ""
                        state = ""
        except Exception:
            items.append({"name": "sc query unavailable", "state": "N/A", "sub": "N/A"})
        return items[:250]

    def list_installed_apps(self) -> list[dict[str, str]]:
        items: list[dict[str, str]] = []
        try:
            import winreg
            roots = [
                (winreg.HKEY_LOCAL_MACHINE, r"SOFTWARE\Microsoft\Windows\CurrentVersion\Uninstall"),
                (winreg.HKEY_CURRENT_USER, r"SOFTWARE\Microsoft\Windows\CurrentVersion\Uninstall"),
            ]
            seen = set()
            for hive, subkey_path in roots:
                try:
                    with winreg.OpenKey(hive, subkey_path) as root:
                        i = 0
                        while True:
                            try:
                                sub_name = winreg.EnumKey(root, i)
                                i += 1
                                with winreg.OpenKey(root, sub_name) as app_key:
                                    display_name, _ = winreg.QueryValueEx(app_key, "DisplayName")
                                    try:
                                        version, _ = winreg.QueryValueEx(app_key, "DisplayVersion")
                                    except OSError:
                                        version = "—"
                                    if display_name and display_name not in seen:
                                        seen.add(display_name)
                                        items.append({"name": str(display_name), "version": str(version)})
                            except OSError:
                                continue
                except OSError:
                    continue
        except Exception as exc:
            items.append({"name": "Uninstall registry unavailable", "version": str(exc)})
        items.sort(key=lambda x: x["name"].lower())
        return items[:400]
