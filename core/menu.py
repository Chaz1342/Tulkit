"""Interactive numbered menu for tulkit."""
import os
import shutil
import sys
import webbrowser

import banner
import installer
import scan
import wsl


def size():
    return shutil.get_terminal_size((100, 32))


def fit(text):
    """Trim a line so it doesn't wrap."""
    width = max(size().columns - 1, 40)
    return text if len(text) <= width else text[:width - 3] + "..."


class Menu:
    def __init__(self, load):
        self.load = load  # returns (tools, errors, categories)
        self.style = banner.load()
        self.color = sys.stdout.isatty() and "NO_COLOR" not in os.environ

    def header(self, title):
        if sys.stdout.isatty():
            os.system("cls" if os.name == "nt" else "clear")
        art = banner.render(self.style, size().columns)
        if self.color:
            art = f"\033[{banner.COLORS[self.style['color']]}m{art}\033[0m"
        print(f"{art}\n\n  === {title} ===\n")

    def ask(self, prompt="Select"):
        return input(f"\n  {prompt}: ").strip()

    def pause(self):
        input("\n  Press Enter to continue...")

    def run(self):
        while True:
            tools, errors, categories = self.load()
            self.header("CATEGORIES")
            for error in errors:
                print(fit(f"  Warning: {error}"))
            for number, name in enumerate(categories, 1):
                items = [t for t in tools.values() if t["category"] == name]
                ready = sum(map(scan.available, items))
                print(f"  [{number:>2}] {name.title():<14} "
                      f"{len(items):>3} tools   {ready:>3} ready")
            print("\n  [ S] Search   [ D] Doctor   [ B] New banner   [ 0] Exit")
            answer = self.ask().lower()
            if answer == "0":
                return
            if answer == "s":
                self.search()
            elif answer == "d":
                self.header("DOCTOR")
                doctor(self.load)
                self.pause()
            elif answer == "b":
                old = dict(self.style)
                while self.style == old:
                    self.style = banner.roll()
            elif answer.isdecimal() and 1 <= int(answer) <= len(categories):
                self.category(categories[int(answer) - 1])

    def category(self, name):
        self.tool_list(
            name.upper(), lambda t: t["category"] == name,
            f"Empty. Drop a script into tools/{name}")

    def search(self):
        term = self.ask("Search for (Enter to cancel)")
        if term:
            self.tool_list(f"SEARCH: {term}", lambda t: matches(t, term),
                           "Nothing matched.", show_category=True)

    def tool_list(self, title, wanted, empty, show_category=False):
        page = 0
        while True:
            tools = self.load()[0]  # rescan every time the screen is drawn
            items = sorted(filter(wanted, tools.values()),
                           key=lambda t: t["name"].lower())
            per_page = max(size().lines - 17, 10)
            pages = max((len(items) - 1) // per_page + 1, 1)
            page = min(page, pages - 1)
            self.header(title)
            first = page * per_page
            shown = items[first:first + per_page]
            width = max([len(t["name"]) for t in shown] + [10])
            for number, tool in enumerate(shown, first + 1):
                mark = "+" if scan.available(tool) else " "
                where = f"[{tool['category']}] " if show_category else ""
                if installer.label(tool):
                    where += installer.label(tool) + " "
                print(fit(f"  [{number:>3}] {mark} {tool['name']:<{width}}  "
                          f"{where}{tool['desc']}"))
            if not items:
                print(f"  {empty}")
            nav = "   [N] Next   [P] Previous" if pages > 1 else ""
            print(f"\n  Page {page + 1} of {pages}    + = ready to run")
            print(f"  [0] Back   [Enter] Rescan{nav}")
            answer = self.ask().lower()
            if answer == "0":
                return
            if not answer:
                wsl.reset()
            elif answer == "n":
                page = (page + 1) % pages
            elif answer == "p":
                page = (page - 1) % pages
            elif answer.isdecimal() and 1 <= int(answer) <= len(items):
                self.tool(items[int(answer) - 1]["name"])

    def tool(self, name):
        while True:
            tool = self.load()[0].get(name)
            if not tool:
                return  # the file was removed or renamed
            local = "path" in tool
            ready = scan.available(tool)
            self.header(tool["name"])
            print(fit(f"  {tool['desc']}"))
            print(f"  Category:  {tool['category']}")
            options = []
            if local:
                print(f"  File:      {tool['path']}\n")
                options.append(("Run", self.launch))
            else:
                print(f"  Website:   {tool['url']}")
                print(f"  Status:    {'ready' if ready else 'not found'}")
                if not ready:
                    command = installer.plan(tool)
                    if command:
                        how = " ".join(command)
                    elif wsl.needed(tool):
                        how = "needs WSL (choose Install for steps)"
                    elif not tool["install"]:
                        how = "manual, see website"
                    elif installer.unsupported(tool):
                        how = "no package for this system, see website"
                    else:
                        how = "installer missing (choose Install for help)"
                    print(f"  Install:   {how}")
                    options.append(("Install", installer.install))
                print()
                options.append(("Run", self.launch))
                options.append(("Open website", open_site))
                if wsl.needed(tool) and ready:
                    options.append(("Run with sudo (some tools need it)",
                                    self.launch_admin))
            # Number whatever is on offer, so there are never gaps.
            actions = {str(n): option for n, option in enumerate(options, 1)}
            for key, (label, _) in actions.items():
                print(f"  [{key}] {label}")
            print("  [0] Back")
            answer = self.ask()
            if answer == "0":
                return
            if answer in actions:
                try:
                    actions[answer][1](tool)
                except OSError as error:
                    print(f"  Failed: {error}")
                except KeyboardInterrupt:
                    print("\n  Cancelled.")
                self.pause()

    def launch_admin(self, tool):
        self.launch(tool, admin=True)

    def launch(self, tool, admin=False):
        if not scan.available(tool):
            print("  Not installed yet. Choose Install first.")
            return
        text = input(f"  Arguments for {tool['name']} (Enter for none): ")
        print()
        code = scan.launch(tool, text, admin)
        print(f"\n  Finished (exit code {code}).")


def open_site(tool):
    if not webbrowser.open(tool["url"]):
        print(f"  Open this address: {tool['url']}")


def matches(tool, term):
    """True if every word of the search appears in the tool's details."""
    text = f"{tool['name']} {tool['category']} {tool['desc']}".lower()
    return all(word in text for word in term.lower().split())


def doctor(load):
    """Show what this computer can install and run."""
    wsl.reset()
    tools, errors, _ = load()
    print(f"  Python     {sys.version.split()[0]}")
    for manager in installer.MANAGERS:
        usable = installer.prefix(manager) is not None
        note = "found" if usable else "missing - " + installer.HINTS[manager]
        print(f"  {manager:<10} {note}")
    if wsl.WINDOWS:
        note = ("ready, used for Linux tools" if wsl.usable()
                else "not ready\n  " + wsl.SETUP.replace("\n", "\n  "))
        print(f"  {'WSL':<10} {note}")
    local = sum("path" in t for t in tools.values())
    ready = sum(map(scan.available, tools.values()))
    print(f"\n  Catalog tools: {len(tools) - local}")
    print(f"  Your files:    {local}  ({scan.TOOLS_DIR})")
    print(f"  Ready to run:  {ready}")
    for error in errors:
        print(f"  Problem: {error}")


def start(load):
    if os.name == "nt":
        os.system("")  # turns on ANSI colors in the Windows console
    try:
        Menu(load).run()
    except (KeyboardInterrupt, EOFError):
        print()
    return 0
