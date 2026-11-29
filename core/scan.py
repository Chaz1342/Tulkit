"""Find and launch the user's own files in the tools folder."""
import os
import shlex
import shutil
import subprocess
import sys
from pathlib import Path

import wsl

TOOLS_DIR = Path(__file__).resolve().parent.parent / "tools"
# Windows programs that ask for administrator rights and need their own folder.
OWN_FOLDER = {"Ventoy2Disk"}
# Windows error: "The requested operation requires elevation".
NEEDS_ADMIN = 740
# Programs that go by a different command name on some systems.
ALIASES = {"upx-ucl": "upx"}


def runner(suffix):
    """Command prefix for a file type, or None if this system can't run it."""
    windows = os.name == "nt"
    if suffix == ".py":
        return [sys.executable]
    if suffix in (".bat", ".cmd", ".exe"):
        return [] if windows else None
    if suffix == ".ps1":
        shell = shutil.which("pwsh") or shutil.which("powershell")
        return [shell, "-NoProfile", "-File"] if shell else None
    if suffix == ".sh":
        bash = None if windows else shutil.which("bash")
        return [bash] if bash else None
    return None


def hidden(path):
    return path.name.startswith((".", "_"))


def children(folder):
    """Visible items in a folder. An unreadable folder counts as empty."""
    try:
        return sorted(p for p in folder.iterdir() if not hidden(p))
    except OSError:
        return []


def entry_point(folder):
    """The file to run for a tool that lives in its own folder."""
    wanted = (folder.name.lower(), "run", "main")
    files = [f for f in children(folder)
             if f.is_file() and runner(f.suffix.lower()) is not None]
    for stem in wanted:
        for file in files:
            if file.stem.lower() == stem:
                return file
    return None


def description(path):
    """Read a 'desc: ...' comment from the top of a script."""
    if path.suffix.lower() == ".exe":
        return "Local program"
    try:
        with path.open(encoding="utf-8", errors="replace") as handle:
            for _ in range(10):
                line = handle.readline(300).strip()
                text = line.lstrip("#:@ ")
                if text.lower().startswith("rem "):
                    text = text[4:].lstrip()
                if text != line and text.lower().startswith("desc:"):
                    clean = "".join(c for c in text[5:] if c.isprintable())
                    return clean.strip() or "Local script"
    except OSError:
        pass
    return "Local script"


def extra_dirs():
    """Places installers put programs that are often missing from PATH."""
    home = Path.home()
    dirs = [home / "go" / "bin", home / ".local" / "bin"]
    if os.environ.get("GOBIN"):
        dirs.insert(0, Path(os.environ["GOBIN"]))
    if os.environ.get("GOPATH"):
        dirs.insert(0, Path(os.environ["GOPATH"].split(os.pathsep)[0]) / "bin")
    if os.name == "nt":
        local = os.environ.get("LOCALAPPDATA")
        if local:
            dirs.append(Path(local) / "Microsoft" / "WinGet" / "Links")
        for key in ("ProgramFiles", "ProgramFiles(x86)"):
            if os.environ.get(key):
                dirs += [Path(os.environ[key]) / n for n in
                         ("Nmap", "Wireshark", "NASM", "Cppcheck", "Suricata")]
    else:
        dirs += [Path("/usr/sbin"), Path("/sbin")]
    return [str(d) for d in dirs]


def find(binary):
    """Full path to an installed program, or None."""
    names = [binary] + ([ALIASES[binary]] if binary in ALIASES else [])
    for path in (None, os.pathsep.join(extra_dirs())):
        for name in names:
            found = shutil.which(name, path=path)
            if found:
                return found
    return None


def add_local(tools):
    """Add every runnable file to tools. Return the category folder names."""
    categories = set()
    if not TOOLS_DIR.is_dir():
        return categories
    for folder in sorted(TOOLS_DIR.iterdir()):
        if not folder.is_dir() or hidden(folder):
            continue
        category = folder.name.lower()
        categories.add(category)
        for item in children(folder):
            if item.is_dir():
                path, name = entry_point(item), item.name
            else:
                path, name = item, item.stem
            if path is None or runner(path.suffix.lower()) is None:
                continue
            key = name
            if key in tools:
                key = f"{category}/{path.relative_to(folder).as_posix()}"
            tools[key] = dict(name=key, binary=path.name, install={}, url="",
                              desc=description(path), category=category,
                              path=path)
    return categories


def available(tool):
    if "path" in tool or find(tool["binary"]):
        return True
    return wsl.needed(tool) and wsl.installed(tool)


def launch_wsl(tool, args, admin):
    """Run a Linux tool from Windows."""
    try:
        if isinstance(args, str):
            args = shlex.split(args)
        return subprocess.call(wsl.run_command(tool, args, admin))
    except (OSError, ValueError) as error:
        print(f"  Could not run: {error}")
    except KeyboardInterrupt:
        print("\n  Stopped.")
    return 1


def elevate(target, text, folder):
    """Start a Windows program as administrator. Windows asks the user first."""
    import ctypes
    result = ctypes.windll.shell32.ShellExecuteW(
        None, "runas", target, text, folder and str(folder), 1)
    if result > 32:
        print("  Started as administrator in its own window.")
        return 0
    print("  Not started: administrator permission was not given.")
    return 1


def launch(tool, args, admin=False):
    """Run a tool. args is a list, or the raw text typed in the menu."""
    if wsl.needed(tool) and not find(tool["binary"]) and wsl.installed(tool):
        return launch_wsl(tool, args, admin)
    windows = os.name == "nt"
    path = tool.get("path")
    if path:
        prefix = runner(path.suffix.lower())
        target, folder = str(path), path.parent
    else:
        prefix, folder = [], None
        target = find(tool["binary"])
        if not target:
            print("  Not installed (or not on your PATH).")
            return 1
        if windows and tool["binary"] in OWN_FOLDER:
            # winget puts a link on PATH, but the program needs the files beside it.
            target = os.path.realpath(target)
            folder = os.path.dirname(target)
    try:
        if windows:
            text = args if isinstance(args, str) else subprocess.list2cmdline(args)
            if target.lower().endswith((".bat", ".cmd")):
                command = f'cmd /d /s /c ""{target}" {text}"'
            else:
                command = f"{subprocess.list2cmdline([*prefix, target])} {text}"
        else:
            if isinstance(args, str):
                args = shlex.split(args)
            command = [*prefix, target, *args]
        return subprocess.call(command, cwd=folder)
    except (OSError, ValueError) as error:
        if windows and getattr(error, "winerror", None) == NEEDS_ADMIN:
            return elevate(target, text, folder)
        print(f"  Could not run: {error}")
    except KeyboardInterrupt:
        print("\n  Stopped.")
    return 1
