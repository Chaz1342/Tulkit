#!/usr/bin/env python3
"""tulkit: browse, install and run security tools."""
import sys

if sys.version_info < (3, 9):
    sys.exit("tulkit needs Python 3.9 or newer.")

import argparse
import difflib
import re
from pathlib import Path

import installer
import menu
import scan
import wsl

VERSION = "1.2.0"
REGISTRY = Path(__file__).resolve().parent / "registry"
# Names must start with a letter or digit, so entries can't smuggle in options.
SAFE = re.compile(r"^[A-Za-z0-9][A-Za-z0-9._+/@-]*$")


def load():
    """Read the catalog. Returns (tools, errors)."""
    tools, errors = {}, []
    for path in sorted(REGISTRY.glob("*.txt")):
        for num, line in enumerate(path.read_text(encoding="utf-8").splitlines(), 1):
            if not line.strip() or line.startswith("#"):
                continue
            where = f"{path.name}:{num}"
            parts = [p.strip() for p in line.split("|")]
            if len(parts) != 5 or not all(parts):
                errors.append(f"{where}: need 5 non-empty fields")
                continue
            name, binary, install, url, desc = parts
            problems = []
            if not SAFE.match(binary) or "/" in binary:
                problems.append(f"bad command name '{binary}'")
            methods = {}
            if install != "-":
                for item in install.split(","):
                    manager, _, package = item.strip().partition(":")
                    if manager not in installer.MANAGERS or not SAFE.match(package):
                        problems.append(f"bad install '{item}'")
                    else:
                        methods[manager] = package
            if name in tools:
                problems.append(f"duplicate tool '{name}'")
            if not url.startswith("https://"):
                problems.append("url must start with https://")
            if problems:
                errors += [f"{where}: {p}" for p in problems]
                continue
            tools[name] = dict(name=name, binary=binary, install=methods,
                               url=url, desc=desc, category=path.stem)
    return tools, errors


def load_all():
    """Catalog tools plus everything found in the tools folder."""
    tools, errors = load()
    categories = {p.stem for p in REGISTRY.glob("*.txt")}
    try:
        categories |= scan.add_local(tools)
    except OSError as error:
        errors.append(f"Could not scan the tools folder: {error}")
    wsl.prime(tools.values())
    return tools, errors, sorted(categories)


def show(items):
    for t in sorted(items, key=lambda t: (t["category"], t["name"].lower())):
        mark = "+" if scan.available(t) else " "
        print(f"[{mark}] {t['name']:<18} {t['category']:<10} {t['desc']}")
    print(f"\n{len(items)} tools ([+] = ready to run)")


def get(tools, name):
    """Look a tool up by name, ignoring case."""
    by_lower = {key.lower(): tool for key, tool in tools.items()}
    if name.lower() in by_lower:
        return by_lower[name.lower()]
    close = difflib.get_close_matches(name.lower(), by_lower, n=3)
    hint = f" Did you mean: {', '.join(close)}?" if close else ""
    sys.exit(f"Unknown tool '{name}'.{hint}")


def build_parser():
    parser = argparse.ArgumentParser(prog="tulkit", description=__doc__)
    parser.add_argument("--version", action="version", version=f"tulkit {VERSION}")
    sub = parser.add_subparsers(dest="cmd")
    sub.add_parser("menu", help="interactive menu (default)")
    sub.add_parser("list", help="list tools").add_argument("category", nargs="?")
    sub.add_parser("search", help="search tools").add_argument("term", nargs="+")
    sub.add_parser("info", help="tool details").add_argument("name")
    p = sub.add_parser("install", help="install a tool")
    p.add_argument("name")
    p.add_argument("-y", "--yes", action="store_true", help="don't ask first")
    p = sub.add_parser("run", help="run a tool")
    p.add_argument("name")
    p.add_argument("args", nargs=argparse.REMAINDER)
    sub.add_parser("doctor", help="check this computer")
    sub.add_parser("validate", help="check the catalog files")
    return parser


def main(argv=None):
    args = build_parser().parse_args(argv)
    if args.cmd in (None, "menu"):
        return menu.start(load_all)
    if args.cmd == "validate":
        tools, errors = load()
        print("\n".join(errors) or f"OK: {len(tools)} tools")
        return 1 if errors else 0
    if args.cmd == "doctor":
        menu.doctor(load_all)
        return 0

    tools, errors, categories = load_all()
    for error in errors:
        print(f"Warning: {error}", file=sys.stderr)
    if args.cmd == "list":
        wanted = args.category.lower() if args.category else None
        if wanted and wanted not in categories:
            sys.exit(f"Unknown category. Choose from: {', '.join(categories)}")
        show([t for t in tools.values() if wanted in (None, t["category"])])
    elif args.cmd == "search":
        term = " ".join(args.term)
        show([t for t in tools.values() if menu.matches(t, term)])
    elif args.cmd == "info":
        t = get(tools, args.name)
        for key in ("name", "category", "desc", "url", "binary", "path"):
            if t.get(key):
                print(f"{key:<9} {t[key]}")
        if "path" not in t:
            print("install  ", ", ".join(
                f"{m}:{p}" for m, p in t["install"].items()) or "see url")
    elif args.cmd == "install":
        return installer.install(get(tools, args.name), args.yes)
    elif args.cmd == "run":
        return scan.launch(get(tools, args.name), args.args)
    return 0


if __name__ == "__main__":
    try:
        sys.exit(main())
    except KeyboardInterrupt:
        sys.exit(130)
