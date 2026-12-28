import configparser
import subprocess
from pathlib import Path
from .base import SystemBackend


class LinuxBackend(SystemBackend):
    def get_clean_targets(self) -> dict[str, Path]:
        home = Path.home()
        targets = {
            "User Cache (~/.cache)": home / ".cache",
            "Trash Files": home / ".local/share/Trash/files",
            "Trash Info": home / ".local/share/Trash/info",
            "Pacman Cache (read/scan)": Path("/var/cache/pacman/pkg"),
        }
        return {k: v for k, v in targets.items() if v.exists()}

    def list_startups(self) -> list[dict[str, str]]:
        autostart = Path.home() / ".config/autostart"
        items: list[dict[str, str]] = []
        if not autostart.exists():
            return items
        for desktop_file in sorted(autostart.glob("*.desktop")):
            name = desktop_file.stem
            cmd = ""
            enabled = "Enabled"
            try:
                cfg = configparser.ConfigParser(interpolation=None)
                cfg.read(desktop_file, encoding="utf-8")
                if cfg.has_section("Desktop Entry"):
                    name = cfg.get("Desktop Entry", "Name", fallback=name)
                    cmd = cfg.get("Desktop Entry", "Exec", fallback="")
                    hidden = cfg.get("Desktop Entry", "Hidden", fallback="false").lower()
                    if hidden == "true":
                        enabled = "Disabled"
            except Exception:
                pass
            items.append({"name": name, "command": cmd, "status": enabled})
        return items

    def list_services(self) -> list[dict[str, str]]:
        items: list[dict[str, str]] = []
        try:
            out = subprocess.check_output(
                ["systemctl", "list-units", "--type=service", "--all", "--no-pager", "--plain"],
                text=True,
                stderr=subprocess.DEVNULL,
                timeout=8,
            )
            for line in out.splitlines()[1:]:
                parts = line.split()
                if len(parts) >= 4 and parts[0].endswith(".service"):
                    items.append({"name": parts[0], "state": parts[2], "sub": parts[3]})
        except Exception:
            items.append({"name": "systemd unavailable", "state": "N/A", "sub": "N/A"})
        return items[:250]

    def list_installed_apps(self) -> list[dict[str, str]]:
        items: list[dict[str, str]] = []
        # 1. Arch Linux (pacman)
        try:
            out = subprocess.check_output(
                ["pacman", "-Q"],
                text=True,
                stderr=subprocess.DEVNULL,
                timeout=10,
            )
            for line in out.splitlines():
                parts = line.split(" ", 1)
                if len(parts) == 2:
                    items.append({"name": parts[0], "version": parts[1]})
            if items:
                return items[:400]
        except Exception:
            pass
        # 2. Debian / Ubuntu (dpkg)
        try:
            out = subprocess.check_output(
                ["dpkg-query", "-W", "-f=${Package}\t${Version}\n"],
                text=True,
                stderr=subprocess.DEVNULL,
                timeout=10,
            )
            for line in out.splitlines():
                if "\t" in line:
                    pkg, ver = line.split("\t", 1)
                    items.append({"name": pkg, "version": ver})
            if items:
                return items[:400]
        except Exception:
            pass
        # 3. Fedora / RHEL (rpm)
        try:
            out = subprocess.check_output(
                ["rpm", "-qa", "--qf", "%{NAME}\t%{VERSION}\n"],
                text=True,
                stderr=subprocess.DEVNULL,
                timeout=10,
            )
            for line in out.splitlines():
                if "\t" in line:
                    pkg, ver = line.split("\t", 1)
                    items.append({"name": pkg, "version": ver})
        except Exception:
            items.append({"name": "No pacman/dpkg/rpm detected", "version": "N/A"})
        return items[:400]
