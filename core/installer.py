"""Install catalog tools with whichever package manager this system has."""
import importlib.util
import os
import shutil
import subprocess
import sys

import scan
import wsl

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
    if wsl.needed(tool):
        if not wsl.usable():
            return None
        return wsl.install_commands(tool["install"]["apt"])[-1]
    for manager in MANAGERS:
        if manager in tool["install"]:
            command = prefix(manager)
            if command:
                return command + [tool["install"][manager]]
    return None


def unsupported(tool):
    """True for a boot tool that has no package for this operating system."""
    native = "winget" if wsl.WINDOWS else "apt"
    return (tool.get("category") == "boot" and bool(tool["install"])
            and native not in tool["install"])


def label(tool):
    """A short note for tools that need something extra, else an empty string."""
    if "path" in tool:
        return ""
    if not tool["install"]:
        return "(manual)"
    if wsl.needed(tool):
        return "(WSL)"
    return ""


def explain(tool):
    """Why a tool can't be installed automatically, and what to do."""
    page = f"Project page: {tool['url']}"
    if not tool["install"]:
        lines = ["This tool has no package tulkit can install.",
                 "Follow the install steps on its project page.", page]
    elif unsupported(tool):
        lines = ["tulkit has no package for this tool on this system.",
                 "Check its project page for your options.", page]
    elif wsl.needed(tool):
        lines = ["This is a Linux tool. tulkit can install it through WSL.",
                 wsl.SETUP.replace("\n", "\n  "), "Then rescan or restart tulkit.", page]
    else:
        lines = ["The installer for this tool is missing."]
        lines += [HINTS[m] for m in MANAGERS if m in tool["install"]]
        lines.append(page)
    return "\n  ".join(lines)


def install(tool, assume_yes=False):
    if "path" in tool:
        print("  Local file, nothing to install.")
        return 0
    command = plan(tool)
    if not command:
        print("  " + explain(tool))
        return 1
    commands = [command]
    if wsl.needed(tool):
        commands = wsl.install_commands(tool["install"]["apt"])
    for step in commands:
        print("  Will run:", " ".join(step))
    if not assume_yes:
        try:
            answer = input("  Continue? [y/N] ")
        except EOFError:
            answer = ""
        if answer.strip().lower() not in ("y", "yes"):
            print("  Cancelled.")
            return 1
    try:
        for step in commands:
            code = subprocess.call(step)
            if code:
                break
    except OSError as error:
        print(f"  Could not start the installer: {error}")
        return 1
    wsl.reset()
    if code:
        print(f"\n  The installer exited with code {code}. See its message above.")
    elif scan.available(tool):
        print(f"\n  Ready: {tool['name']}")
    else:
        print(f"\n  Installer finished, but '{tool['binary']}' was not found on PATH.\n"
              "  Open a new window and try again. Desktop apps may only appear\n"
              "  in the Start menu.")
    return code
