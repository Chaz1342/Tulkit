Tulkit
The tool collection that houses all of your needs, Tulkit.

Start

You need Python 3.9 or newer.
System	Start with
Windows	double-click `tulkit.bat`
Linux	`sh tulkit.sh`

Menu

Key	Action
number	open that category or tool
`S`	search all tools (main menu)
`D`	doctor: check what this computer can use
`B`	roll a new banner (main menu)
`N` `P`	next and previous page
Enter	rescan a tool list
`0`	back, or exit
The banner style is picked at random on first launch and saved in `core/banner.json`.
Set the `NO\_COLOR` environment variable to turn colors off.

Installing tools

tulkit shows the exact command and asks before running it.
Installer	Used on	Setup
winget	Windows	included as "App Installer"
apt	Debian, Ubuntu, Kali	included
pipx	Windows and Linux	`python -m pip install --user pipx`, then `python -m pipx ensurepath`
go	Windows and Linux	https://go.dev/dl/
Some tools have no automatic install on your system; their screen links to the project.
Distributions such as Arch have no apt, so use pipx, Go or your own package manager.
Package availability varies between releases. Some desktop apps don't add a command
to PATH, so they show as "not found" even when installed: open them from the Start menu.

Add your own tools

Drop a file into `tools/<category>/`. A new folder becomes a new category.
Windows: `.bat`, `.cmd`, `.exe`, `.ps1`, `.py`
Linux: `.sh`, `.py`, `.ps1` (with PowerShell installed)
Multi-file tools: use a folder, `tools/<category>/<name>/`, containing `<name>`,
`run` or `main` with one of those extensions.
Menu text: add `desc: what it does` in a comment in the first 10 lines
(`# desc:` or `REM desc:`).
Names starting with `.` or `\_` are ignored.
Your scripts run from their own folder, so give full paths to other files.
Scripts run only when you pick them. Add only files you trust.
PowerShell scripts follow your system's execution policy.

Command line

    tulkit list [category]
tulkit search <words>
tulkit info <name>
tulkit install <name> [--yes]
tulkit run <name> [arguments]
tulkit doctor
tulkit validate

Use `tulkit.bat` on Windows or `sh tulkit.sh` on Linux in place of `tulkit`.

Layout

    tulkit.bat, tulkit.sh   launchers
tools/                  your files
core/                   program code
core/registry/          the catalog, one text file per category
tests/                  automated tests

Use responsibly

Only test systems you own or have written permission to test. Each tool has its own
license. tulkit itself is MIT licensed.
