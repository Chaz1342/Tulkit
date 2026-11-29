"""Use Linux (apt) tools from Windows through WSL."""
import os
import shutil
import subprocess

WINDOWS = os.name == "nt"
COMMAND = ["wsl"]
SETUP = ("To set up WSL: open PowerShell as administrator, run\n"
         "  wsl --install -d Ubuntu\n"
         "  restart if asked, then open Ubuntu once to create your user.")
# Reads command names as arguments and prints those installed inside Linux.
# Anything under /mnt is a Windows program showing through, so it is skipped.
PROBE = b"""PATH="$PATH:/usr/sbin:/sbin"
for name; do
  path=$(command -v "$name") || continue
  case $path in /mnt/*) ;; *) echo "$name" ;; esac
done
true
"""

_usable = None
_installed = {}


def reset():
    """Forget cached answers, for example after installing something."""
    global _usable
    _usable = None
    _installed.clear()


def shell(script, args=()):
    """Run a small script inside WSL. Returns its output, or None on failure."""
    if not shutil.which(COMMAND[0]):
        return None
    try:
        result = subprocess.run(
            [*COMMAND, "-e", "sh", "-s", "--", *args], input=script,
            capture_output=True, timeout=60)
    except (OSError, subprocess.TimeoutExpired):
        return None
    if result.returncode:
        return None
    return result.stdout.decode("utf-8", errors="replace")


def usable():
    """True if WSL has a Linux system with apt."""
    global _usable
    if _usable is None:
        _usable = WINDOWS and shell(b"command -v apt-get\n") is not None
    return _usable


def needed(tool):
    """True if, on Windows, this tool is only packaged for Linux.

    Boot tools are left out: WSL generally can't see USB drives.
    """
    return (WINDOWS and "path" not in tool and tool.get("category") != "boot"
            and set(tool.get("install", ())) == {"apt"})


def prime(tools):
    """Check all Linux tools in one call, which is much faster than one each."""
    names = sorted({t["binary"] for t in tools if needed(t)} - set(_installed))
    if not names or not usable():
        return
    output = shell(PROBE, names)
    if output is not None:
        found = set(output.split())
        _installed.update({name: name in found for name in names})


def installed(tool):
    prime([tool])
    return _installed.get(tool["binary"], False)


def run_command(tool, args, admin=False):
    sudo = ["sudo"] if admin else []
    return [*COMMAND, "-e", *sudo, tool["binary"], *args]


def install_commands(package):
    """Refresh the package list, then install."""
    apt = [*COMMAND, "-e", "sudo", "apt-get"]
    return [[*apt, "update"], [*apt, "install", package]]
