# desc: Download OS ISOs from official sites, with checksum check
"""Get operating system ISOs from their official sources.

Debian, Kali and Arch are downloaded here and checked against the checksum
list the project publishes. Other systems open their official download page.

Usage: get-iso [name] [folder]
"""
import hashlib
import re
import shutil
import sys
import urllib.request
import webbrowser
from pathlib import Path

DEBIAN = "https://cdimage.debian.org/debian-cd/current/amd64/iso-cd/"
KALI = "https://cdimage.kali.org/current/"
ARCH_SUMS = "https://archlinux.org/iso/latest/b2sums.txt"
ARCH_MIRROR = "https://geo.mirror.pkgbuild.com/iso/"

# name: (label, checksum list, hash type, file name pattern)
DOWNLOADS = {
    "debian": ("Debian (net installer, 64-bit)", DEBIAN + "SHA512SUMS",
               "sha512", r"debian-\d+(\.\d+)*-amd64-netinst\.iso"),
    "kali": ("Kali Linux (installer, 64-bit)", KALI + "SHA256SUMS",
             "sha256", r"kali-linux-\d{4}\.\d+[a-z]?-installer-amd64\.iso"),
    "arch": ("Arch Linux (64-bit)", ARCH_SUMS,
             "blake2b", r"archlinux-\d{4}\.\d{2}\.\d{2}-x86_64\.iso"),
}
PAGES = {
    "windows11": ("Windows 11",
                  "https://www.microsoft.com/software-download/windows11"),
    "windows10": ("Windows 10",
                  "https://www.microsoft.com/en-us/software-download/windows10iso"),
    "ubuntu": ("Ubuntu", "https://ubuntu.com/download/desktop"),
    "mint": ("Linux Mint", "https://www.linuxmint.com/download.php"),
    "fedora": ("Fedora Workstation",
               "https://fedoraproject.org/workstation/download/"),
    "endeavouros": ("EndeavourOS", "https://endeavouros.com/download/"),
    "popos": ("Pop!_OS", "https://system76.com/download-pop/"),
}


def fetch(url):
    """Open an address. Refuses anything that ends up somewhere without HTTPS."""
    request = urllib.request.Request(url, headers={"User-Agent": "tulkit"})
    response = urllib.request.urlopen(request, timeout=60)
    if not response.geturl().startswith("https://"):
        response.close()
        raise OSError("the server redirected to an insecure address")
    return response


def pick(sums, pattern):
    """Find (file name, checksum) for the wanted ISO in a checksum list."""
    for line in sums.splitlines():
        parts = line.split()
        if len(parts) != 2:
            continue
        digest, name = parts[0].lower(), parts[1].lstrip("*")
        if re.fullmatch(pattern, name) and re.fullmatch(r"[0-9a-f]{64,128}", digest):
            return name, digest
    return None


def address(key, name):
    """Where to download a file from."""
    if key == "arch":
        date = name.split("-")[1]
        return f"{ARCH_MIRROR}{date}/{name}"
    return (DEBIAN if key == "debian" else KALI) + name


def file_digest(path, kind):
    hasher = hashlib.new(kind)
    with path.open("rb") as handle:
        for block in iter(lambda: handle.read(1 << 20), b""):
            hasher.update(block)
    return hasher.hexdigest()


def save(url, target, kind, expected):
    """Download to a temporary file and keep it only if the checksum matches."""
    partial = target.with_name(target.name + ".part")
    hasher = hashlib.new(kind)
    try:
        with fetch(url) as response, partial.open("wb") as handle:
            total = int(response.headers.get("Content-Length") or 0)
            if total > shutil.disk_usage(target.parent).free:
                print(f"  Not enough space: the file is {total / 1e9:.1f} GB.")
                return 1
            done, shown = 0, -1
            for block in iter(lambda: response.read(1 << 20), b""):
                handle.write(block)
                hasher.update(block)
                done += len(block)
                step = done * 100 // total if total else done // 10 ** 8
                if step != shown:
                    shown = step
                    amount = f"{step}%" if total else f"{done / 1e9:.1f} GB"
                    print(f"\r  Downloading... {amount}", end="", flush=True)
        print()
        if hasher.hexdigest() != expected:
            print("  Checksum does NOT match. The download was deleted; try again.")
            return 1
        partial.replace(target)
        print(f"  Checksum matches. Saved: {target}")
        return 0
    finally:
        if partial.exists():
            partial.unlink()


def download(key, folder):
    label, sums_url, kind, pattern = DOWNLOADS[key]
    print(f"\n  Checking the latest {label}...")
    with fetch(sums_url) as response:
        found = pick(response.read(1 << 20).decode("utf-8", "replace"), pattern)
    if not found:
        print(f"  No matching ISO in {sums_url}")
        return 1
    name, expected = found
    folder.mkdir(parents=True, exist_ok=True)
    target = folder / name
    if target.exists():
        print(f"  Already there, checking: {target}")
        if file_digest(target, kind) == expected:
            print("  Checksum matches.")
            return 0
        print("  Checksum does NOT match. Delete or move that file, then retry.")
        return 1
    url = address(key, name)
    print(f"  File:   {name}\n  From:   {url}\n  Save to: {folder}")
    if input("  Download? [y/N] ").strip().lower() not in ("y", "yes"):
        print("  Cancelled.")
        return 1
    return save(url, target, kind, expected)


def open_page(key):
    label, url = PAGES[key]
    print(f"\n  Opening the official {label} download page.")
    if not webbrowser.open(url):
        print(f"  Open this address: {url}")
    return 0


def choose():
    """Show a numbered list and return the chosen name, or None."""
    keys = list(DOWNLOADS) + list(PAGES)
    print("\n  Download here (checksum checked):")
    for number, key in enumerate(keys, 1):
        if number == len(DOWNLOADS) + 1:
            print("\n  Open the official download page:")
        label = (DOWNLOADS.get(key) or PAGES[key])[0]
        print(f"  [{number:>2}] {label}")
    answer = input("\n  Select (0 to cancel): ").strip()
    if answer.isdecimal() and 1 <= int(answer) <= len(keys):
        return keys[int(answer) - 1]
    return None


def main(argv):
    if argv and argv[0] in ("-h", "--help"):
        print(__doc__)
        return 0
    try:
        key = argv[0].lower() if argv else choose()
        if key is None:
            return 0
        if key in PAGES:
            return open_page(key)
        if key in DOWNLOADS:
            folder = Path(argv[1] if len(argv) > 1 else "~/Downloads")
            return download(key, folder.expanduser().resolve())
        print(f"  Unknown name '{key}'. Choose from: "
              f"{', '.join([*DOWNLOADS, *PAGES])}")
        return 1
    except (KeyboardInterrupt, EOFError):
        print("\n  Cancelled.")
    except (OSError, ValueError) as error:
        print(f"\n  Failed: {error}")
    return 1


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
