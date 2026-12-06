#!/usr/bin/env python3
"""Install the workspace plugins in a temporary OMP home and smoke-test their TUI."""

from __future__ import annotations

import fcntl
import json
import os
import pty
import re
import select
import signal
import struct
import subprocess
import tempfile
import termios
import time
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
CSI = re.compile(rb"\x1b\[[0-?]*[ -/]*[@-~]")
OSC = re.compile(rb"\x1b\][^\x07]*(?:\x07|\x1b\\)")


def plain(data: bytes) -> str:
    return OSC.sub(b"", CSI.sub(b"", data)).decode("utf-8", errors="replace")


def checked(command: list[str], *, cwd: Path, env: dict[str, str], timeout: int = 240) -> str:
    result = subprocess.run(command, cwd=cwd, env=env, text=True, capture_output=True, timeout=timeout)
    output = result.stdout + result.stderr
    if result.returncode:
        raise RuntimeError(f"Command failed ({result.returncode}): {' '.join(command)}\n{output}")
    return output


class TuiSession:
    def __init__(self, command: list[str], cwd: Path, env: dict[str, str]):
        self.pid, self.fd = pty.fork()
        self.output = bytearray()
        if self.pid == 0:
            os.chdir(cwd)
            os.execvpe(command[0], command, env)
        fcntl.ioctl(self.fd, termios.TIOCSWINSZ, struct.pack("HHHH", 40, 140, 0, 0))

    def send(self, data: bytes) -> None:
        os.write(self.fd, data)

    def wait_for(self, text: str, timeout: float = 30, start: int = 0) -> None:
        deadline = time.monotonic() + timeout
        while text not in plain(self.output[start:]):
            remaining = deadline - time.monotonic()
            if remaining <= 0:
                raise RuntimeError(f"TTY did not show {text!r}. Output:\n{plain(self.output)[-5000:]}")
            ready, _, _ = select.select([self.fd], [], [], min(remaining, 1))
            if ready:
                try:
                    chunk = os.read(self.fd, 65536)
                except OSError:
                    chunk = b""
                if chunk:
                    self.output.extend(chunk)
                    continue
            done, _ = os.waitpid(self.pid, os.WNOHANG)
            if done:
                raise RuntimeError(f"OMP exited before showing {text!r}. Output:\n{plain(self.output)[-5000:]}")

    def command(self, text: str, expected: str) -> None:
        start = len(self.output)
        self.send(text.encode())
        self.wait_for(text, start=start)
        self.send(b"\r")
        self.wait_for(expected, start=start)

    def press(self, key: bytes) -> None:
        self.send(key)
        time.sleep(0.1)

    def close(self) -> None:
        try:
            os.kill(self.pid, signal.SIGTERM)
            os.waitpid(self.pid, 0)
        except ProcessLookupError:
            pass
        os.close(self.fd)


def cli_for(version: str) -> list[str]:
    return ["bunx", "--bun", "--package", f"@oh-my-pi/pi-coding-agent@{version}", "omp"]


def verify(version: str) -> None:
    with tempfile.TemporaryDirectory(prefix="omp19-tty-") as temporary:
        temp = Path(temporary)
        home, project = temp / "home", temp / "project"
        (home / ".omp" / "agent").mkdir(parents=True)
        project.mkdir()
        (home / ".omp" / "agent" / "config.yml").write_text("setupVersion: 3\n", encoding="utf-8")
        env = os.environ.copy()
        for key in ("PI_CODING_AGENT_DIR", "PI_SESSION_FILE", "PI_SESSION_ID", "XDG_CONFIG_HOME", "XDG_DATA_HOME", "XDG_CACHE_HOME"):
            env.pop(key, None)
        env.update({
            "HOME": str(home),
            "TERM": "xterm-256color",
            "XDG_CONFIG_HOME": str(home / ".config"),
            "XDG_DATA_HOME": str(home / ".local" / "share"),
            "XDG_CACHE_HOME": str(home / ".cache"),
        })
        cli = cli_for(version)
        version_output = checked([*cli, "--version"], cwd=project, env=env)
        version_match = re.search(r"(?<!\d)(\d+\.\d+\.\d+(?:-[0-9A-Za-z.-]+)?)", version_output)
        if version_match is None:
            raise RuntimeError(f"Could not read OMP version from {version_output!r}")
        screen_version = f"v{version_match.group(1)}"
        print(f"OMP {version}: {version_output.strip()}")

        manifest = json.loads((ROOT / "package.json").read_text(encoding="utf-8"))
        features = ",".join(manifest["omp"]["features"].keys())
        checked([*cli, "plugin", "install", str(ROOT), "--scope", "user", "--force"], cwd=project, env=env)
        checked([*cli, "plugin", "features", "omp-plugins", "--set", features], cwd=project, env=env)
        checked([*cli, "plugin", "install", str(ROOT / "packages" / "pstack"), "--scope", "user", "--force"], cwd=project, env=env)
        checked([*cli, "plugin", "install", str(ROOT / "packages" / "theme-catppuccin"), "--scope", "user", "--force"], cwd=project, env=env)
        plugin_list = checked([*cli, "plugin", "list", "--json"], cwd=project, env=env)
        print(plugin_list.strip())
        if not all(name in plugin_list for name in ("omp-plugins", "omp-pstack", "omp-theme-catppuccin")):
            raise RuntimeError(f"Installed plugins missing from `omp plugin list`: {plugin_list}")
        doctor = subprocess.run([*cli, "plugin", "doctor", "--json"], cwd=project, env=env, text=True, capture_output=True, timeout=120)
        print((doctor.stdout + doctor.stderr).strip())

        settings_path = home / ".config" / "codesook-omp" / "config.json"
        tui = TuiSession([*cli], project, env)
        try:
            tui.wait_for(screen_version, timeout=120)
            # The composer prefix varies; commands below verify the live input surface.
            tui.wait_for("Headroom not running", timeout=30)
            tui.wait_for("ponytail", timeout=30)
            # ponytail: the composer stays submission-disabled until OMP init completes; poll a public ready signal if OMP adds one.
            time.sleep(5)
            tui.command("/omp-plugins status", "Codesook OMP Plugin Status")
            tui.send(b"TUI-SAFETY-SENTINEL")
            tui.press(b"\x1b")
            original_settings = settings_path.read_bytes() if settings_path.exists() else None
            tui.command("/omp-plugins", "Codesook OMP Plugin Settings")
            tui.press(b"\x1b")
            current_settings = settings_path.read_bytes() if settings_path.exists() else None
            if current_settings != original_settings:
                raise RuntimeError("Cancelling the plugin settings overlay changed saved settings")
            tui.command("/omp-plugins status", "Codesook OMP Plugin Status")
            tui.press(b"\r")
            original_settings = settings_path.read_bytes() if settings_path.exists() else None
            tui.command("/omp-plugins", "Codesook OMP Plugin Settings")
            tui.press(b"\x1b")
            current_settings = settings_path.read_bytes() if settings_path.exists() else None
            if current_settings != original_settings:
                raise RuntimeError("Cancelling the plugin settings overlay changed saved settings")
            print(f"OMP {version}: plugin status, settings, and cancel TTY smoke passed")
        finally:
            tui.close()


if __name__ == "__main__":
    for target in ("19.4.0", "latest"):
        verify(target)
