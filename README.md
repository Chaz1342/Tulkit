# Tulkit

The tool collection that houses all of your needs, Tulkit.

A menu for security and USB boot tools: browse a catalog of 241 tools in 12 categories, install
them, run them, and add your own scripts by dropping files into a folder.

tulkit does not bundle the catalog tools. It installs each one from its usual package
source. Most are open source; the free closed-source ones are labeled.

## Start

You need Python 3.9 or newer.

| System  | Start with                        |
|---------|-----------------------------------|
| Windows | double-click `tulkit.bat`         |
| Linux   | `sh tulkit.sh`                    |

## Menu

| Key    | Action                                   |
|--------|------------------------------------------|
| number | open that category or tool               |
| `S`    | search all tools (main menu)             |
| `D`    | doctor: check what this computer can use |
| `B`    | roll a new banner (main menu)            |
| `N` `P`| next and previous page                   |
| Enter  | rescan a tool list                       |
| `0`    | back, or exit                            |

The banner style is picked at random on first launch and saved in `core/banner.json`.
Set the `NO_COLOR` environment variable to turn colors off.

## Installing tools

tulkit shows the exact command and asks before running it.

| Installer | Used on                | Setup                                              |
|-----------|------------------------|----------------------------------------------------|
| winget    | Windows                | included as "App Installer"                        |
| apt       | Debian, Ubuntu, Kali   | included                                           |
| pipx      | Windows and Linux      | `python -m pip install --user pipx`, then `python -m pipx ensurepath` |
| go        | Windows and Linux      | https://go.dev/dl/                                 |

Some tools have no automatic install on your system; their screen links to the project.
Tools marked `(manual)` have no package: follow the steps on their project page.

### Linux tools on Windows (WSL)

Tools marked `(WSL)` are Linux programs. Set WSL up once and tulkit installs and
runs them for you:

1. In PowerShell as administrator: `wsl --install -d Ubuntu`
2. Restart if asked, then open Ubuntu once to create a user and password.
3. Start tulkit and press `D`. WSL should show as ready.

Inside these tools, write Windows paths the Linux way (`C:\\` becomes `/mnt/c/`).
Some need administrator rights: use "Run with sudo". WSL uses a virtual network,
and wireless and USB hardware tools generally won't see your adapters.
Distributions such as Arch have no apt, so use pipx, Go or your own package manager.
Package availability varies between releases. Some desktop apps don't add a command
to PATH, so they show as "not found" even when installed: open them from the Start menu.

## USB boot drives and ISOs

The `boot` category has tools that write an operating system to a USB drive, such as
Rufus, Ventoy and balenaEtcher. Linux-only ones don't run through WSL, and tools
without a package for your system link to their project page.

`get-iso` (in the same category) gets the ISO. Run it and pick a system, or pass a
name and an optional folder (the default is your Downloads folder):

    tulkit run get-iso debian

- Debian, Kali and Arch download here and are kept only if the checksum matches the
  project's published list. Signatures are not checked.
- Windows, Ubuntu, Mint, Fedora, EndeavourOS and Pop!_OS open the official download page.

Writing an image erases the USB drive, so check which drive you selected.

## Add your own tools

Drop a file into `tools/<category>/`. A new folder becomes a new category.

- Windows: `.bat`, `.cmd`, `.exe`, `.ps1`, `.py`
- Linux: `.sh`, `.py`, `.ps1` (with PowerShell installed)
- Multi-file tools: use a folder, `tools/<category>/<name>/`, containing `<name>`,
  `run` or `main` with one of those extensions.
- Menu text: add `desc: what it does` in a comment in the first 10 lines
  (`# desc:` or `REM desc:`).
- Names starting with `.` or `_` are ignored.
- Your scripts run from their own folder, so give full paths to other files.
- Scripts run only when you pick them. Add only files you trust.
- PowerShell scripts follow your system's execution policy.

## Command line

    tulkit list [category]
    tulkit search <words>
    tulkit info <name>
    tulkit install <name> [--yes]
    tulkit run <name> [arguments]
    tulkit doctor
    tulkit validate

Use `tulkit.bat` on Windows or `sh tulkit.sh` on Linux in place of `tulkit`.

## Layout

    tulkit.bat, tulkit.sh   launchers
    tools/                  your files
    core/                   program code
    core/registry/          the catalog, one text file per category
    tests/                  automated tests

## Contributing

Add a line to a file in `core/registry/`:

    name|command|manager:package,manager:package|https://project-url|Short description

Use `-` for the install field if there is no package. Check that the package really
belongs to the project, update the tool count above, then run:

    python core/tulkit.py validate
    python -m unittest discover -s tests

Entries must be established projects with an official page. No malware, phishing
kits, credential stealers or denial-of-service tools.

## Use responsibly

Only test systems you own or have written permission to test. Each tool has its own
license. tulkit itself is MIT licensed.
\

## Claude
Claude was used in ai debugging. Sorry since i am fairly new to coding i used it so with something delicate like this i didn't want to mess it up.
