"""Install catalog tools with whichever package manager this system has."""
import importlib.util
import os
import shutil
import subprocess
import sys

import scan

# Order of preference when a tool offers more than one way to install.
MANAGERS = ("winget", "apt", "pipx", "go")
HINTS = {
    "winget": "winget comes with Windows 10 and 11 as 'App Installer'.",
    "apt": "apt is available on Debian, Ubuntu and Kali.",
    "pipx": "Get pipx: python -m pip install --user pipx, "
            "then python -m pipx ensurepath",
    "go": "Get Go from https://go.dev/dl/",
}


def prefix(manager):
    """The install command for a manager, or None if it isn't usable here."""
    if manager == "winget" and shutil.which("winget"):
        return ["winget", "install", "--source", "winget", "--exact", "--id"]
    if manager == "apt" and shutil.which("apt-get"):
        if getattr(os, "geteuid", lambda: 1)() == 0:
            return ["apt-get", "install"]
        return ["sudo", "apt-get", "install"] if shutil.which("sudo") else None
    if manager == "pipx":
        if shutil.which("pipx"):
            return ["pipx", "install"]
        if importlib.util.find_spec("pipx"):
            return [sys.executable, "-m", "pipx", "install"]
    if manager == "go" and shutil.which("go"):
        return ["go", "install"]
    return None


def plan(tool):
    """The full command that would install this tool here, or None."""
    for manager in MANAGERS:
        if manager in tool["install"]:
            command = prefix(manager)
            if command:
                return command + [tool["install"][manager]]
    return None


def explain(tool):
    """Why a tool can't be installed automatically, and what to do."""
    lines = ["No automatic install for this system."]
    for manager in MANAGERS:
        if manager in tool["install"]:
            lines.append(HINTS[manager])
    lines.append(f"Project page: {tool['url']}")
    return "\n  ".join(lines)


def install(tool, assume_yes=False):
    if "path" in tool:
        print("  Local file, nothing to install.")
        return 0
    command = plan(tool)
    if not command:
        print("  " + explain(tool))
        return 1
    print("  Will run:", " ".join(command))
    if not assume_yes:
        try:
            answer = input("  Continue? [y/N] ")
        except EOFError:
            answer = ""
        if answer.strip().lower() not in ("y", "yes"):
            print("  Cancelled.")
            return 1
    try:
        code = subprocess.call(command)
    except OSError as error:
        print(f"  Could not start the installer: {error}")
        return 1
    if code:
        print(f"\n  The installer exited with code {code}. See its message above.")
    elif scan.find(tool["binary"]):
        print(f"\n  Ready: {tool['name']}")
    else:
        print(f"\n  Installer finished, but '{tool['binary']}' was not found on PATH.\n"
              "  Open a new window and try again. Desktop apps may only appear\n"
              "  in the Start menu.")
    return code
