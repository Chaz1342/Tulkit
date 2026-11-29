import contextlib
import hashlib
import importlib.util
import io
import json
import os
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path
from unittest import mock

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / "core"))

import banner  # noqa: E402
import installer  # noqa: E402
import menu  # noqa: E402
import scan  # noqa: E402
import tulkit  # noqa: E402
import wsl  # noqa: E402

WINDOWS = os.name == "nt"


class TempFolder(unittest.TestCase):
    def setUp(self):
        temp = tempfile.TemporaryDirectory()
        self.addCleanup(temp.cleanup)
        self.dir = Path(temp.name)

    def write(self, relative, text):
        path = self.dir / relative
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_text(text, encoding="utf-8")
        return path

    def scan(self, tools=None):
        tools = {} if tools is None else tools
        with mock.patch.object(scan, "TOOLS_DIR", self.dir):
            categories = scan.add_local(tools)
        return tools, categories


class CatalogTests(unittest.TestCase):
    def test_catalog_is_valid(self):
        tools, errors = tulkit.load()
        self.assertEqual(errors, [])
        self.assertTrue(tools)

    def test_readme_count_is_current(self):
        tools, _ = tulkit.load()
        readme = (ROOT / "README.md").read_text(encoding="utf-8")
        self.assertIn(f"{len(tools)} tools", readme)

    def test_every_category_has_a_folder(self):
        for path in tulkit.REGISTRY.glob("*.txt"):
            self.assertTrue((ROOT / "tools" / path.stem).is_dir(), path.stem)

    def test_search_needs_every_word(self):
        tool = {"name": "nmap", "category": "network", "desc": "Port scanner"}
        self.assertTrue(menu.matches(tool, "PORT network"))
        self.assertFalse(menu.matches(tool, "port web"))


class CatalogErrorTests(TempFolder):
    def test_bad_lines_are_rejected(self):
        self.write("x.txt", "\n".join([
            "a|a|apt:--force|https://example.com|d",
            "b|../b|-|https://example.com|d",
            "c|c|-|http://example.com|d",
            "d|d",
        ]))
        with mock.patch.object(tulkit, "REGISTRY", self.dir):
            tools, errors = tulkit.load()
        self.assertEqual(tools, {})
        self.assertEqual(len(errors), 4)


class ScanTests(TempFolder):
    def test_finds_files_folders_and_descriptions(self):
        self.write("Web/say hi.py", "# desc: Says hi\nprint('hi')\n")
        self.write("web/multi/main.py", "print()\n")
        self.write("web/_private.py", "print()\n")
        self.write("web/notes.txt", "no\n")
        tools, categories = self.scan()
        self.assertEqual(sorted(tools), ["multi", "say hi"])
        self.assertEqual(tools["say hi"]["desc"], "Says hi")
        self.assertIn("web", categories)

    def test_local_file_does_not_replace_catalog_tool(self):
        self.write("web/nmap.py", "print()\n")
        tools, _ = self.scan({"nmap": {"name": "nmap"}})
        self.assertEqual(tools["nmap"], {"name": "nmap"})
        self.assertIn("web/nmap.py", tools)

    def test_missing_folder(self):
        with mock.patch.object(scan, "TOOLS_DIR", self.dir / "nope"):
            self.assertEqual(scan.add_local({}), set())

    def check_arguments(self, name, script):
        self.write(f"web/{name}", script)
        tools, _ = self.scan()
        tool = next(iter(tools.values()))
        for args in (["one", "two words"], 'one "two words"'):
            self.assertEqual(scan.launch(tool, args), 0)
            output = (tool["path"].parent / "out.txt").read_text()
            self.assertIn("one", output)
            self.assertIn("two words", output)

    def test_python_arguments(self):
        self.check_arguments(
            "my tool.py",
            "import sys\nopen('out.txt', 'w').write('|'.join(sys.argv[1:]))\n")

    @unittest.skipUnless(WINDOWS, "Windows only")
    def test_batch_arguments(self):
        self.check_arguments(
            "my tool & co.bat", '@echo off\r\necho %1 %2> out.txt\r\n')

    @unittest.skipIf(WINDOWS, "Linux only")
    def test_shell_arguments(self):
        self.check_arguments("my tool.sh", 'echo "$1|$2" > out.txt\n')

    def test_bad_quotes_do_not_crash(self):
        if WINDOWS:
            self.skipTest("Windows passes the text through")
        self.write("web/a.py", "print()\n")
        tools, _ = self.scan()
        with contextlib.redirect_stdout(io.StringIO()):
            self.assertEqual(scan.launch(tools["a"], '"open'), 1)


class BannerTests(TempFolder):
    def test_style_is_saved_once_and_recovers(self):
        path = self.dir / "banner.json"
        with mock.patch.object(banner, "BANNER_FILE", path):
            first = banner.load()
            self.assertEqual(banner.load(), first)
            path.write_text("broken")
            repaired = banner.load()
            self.assertEqual(json.loads(path.read_text()), repaired)

    def test_fits_the_window(self):
        for style in banner.STYLES:
            cfg = {"fill": "#", "color": "red", "style": style}
            for columns in (30, 50, 80, 120):
                art = banner.render(cfg, columns)
                self.assertLess(max(map(len, art.splitlines())), columns)


class InstallerTests(unittest.TestCase):
    tool = {"name": "x", "binary": "x", "url": "https://example.com",
            "install": {"go": "example.com/x@latest", "pipx": "x"}}

    def test_prefers_pipx_over_go(self):
        with mock.patch.object(installer.shutil, "which", lambda n: n):
            self.assertEqual(installer.plan(self.tool), ["pipx", "install", "x"])

    def test_nothing_runs_without_a_yes(self):
        with mock.patch.object(installer, "plan", return_value=["fake"]), \
                mock.patch("builtins.input", return_value=""), \
                mock.patch.object(installer.subprocess, "call") as call, \
                contextlib.redirect_stdout(io.StringIO()):
            self.assertEqual(installer.install(self.tool), 1)
        call.assert_not_called()


@unittest.skipIf(WINDOWS, "uses a stand-in for wsl.exe that needs a Linux shell")
class WslTests(TempFolder):
    """Pretend to be Windows, with a fake wsl command that runs on this system."""

    tool = {"name": "t", "binary": "true", "url": "https://example.com",
            "category": "x", "install": {"apt": "coreutils"}}
    missing = dict(tool, binary="no-such-program-here")

    def setUp(self):
        super().setUp()
        fake = self.write("fake_wsl.py", "import subprocess, sys\n"
                          "sys.exit(subprocess.call(sys.argv[2:]))\n")
        for patch in (mock.patch.object(wsl, "WINDOWS", True),
                      mock.patch.object(wsl, "COMMAND", [sys.executable, str(fake)]),
                      mock.patch.object(wsl, "usable", return_value=True),
                      mock.patch.object(scan, "find", return_value=None)):
            patch.start()
            self.addCleanup(patch.stop)
        wsl.reset()
        self.addCleanup(wsl.reset)

    def test_detects_and_runs_linux_tools(self):
        wsl.prime([self.tool, self.missing])
        self.assertTrue(scan.available(self.tool))
        self.assertFalse(scan.available(self.missing))
        self.assertEqual(scan.launch(self.tool, ""), 0)

    def test_install_goes_through_wsl(self):
        self.assertEqual(installer.plan(self.tool)[-4:],
                         ["sudo", "apt-get", "install", "coreutils"])
        self.assertEqual(installer.label(self.tool), "(WSL)")

    def test_explains_setup_without_wsl(self):
        with mock.patch.object(wsl, "usable", return_value=False):
            self.assertIsNone(installer.plan(self.tool))
            self.assertIn("wsl --install", installer.explain(self.tool))


class ToolScreenTests(TempFolder):
    tool = {"name": "x", "binary": "x", "url": "https://example.com",
            "desc": "d", "category": "web", "install": {"pipx": "x"}}

    def screen(self, ready):
        output = io.StringIO()
        with mock.patch.object(banner, "BANNER_FILE", self.dir / "b.json"), \
                mock.patch.object(scan, "available", return_value=ready), \
                mock.patch("builtins.input", return_value="0"), \
                contextlib.redirect_stdout(output):
            menu.Menu(lambda: ({"x": self.tool}, [], ["web"])).tool("x")
        return output.getvalue()

    def test_install_is_offered_when_missing(self):
        text = self.screen(ready=False)
        self.assertIn("[1] Install", text)
        self.assertIn("[2] Run", text)

    def test_install_is_hidden_when_installed(self):
        text = self.screen(ready=True)
        self.assertNotIn("Install", text)
        self.assertIn("[1] Run", text)
        self.assertIn("[2] Open website", text)


def load_get_iso():
    spec = importlib.util.spec_from_file_location(
        "get_iso", ROOT / "tools" / "boot" / "get-iso.py")
    module = importlib.util.module_from_spec(spec)
    with mock.patch.object(sys, "dont_write_bytecode", True):
        spec.loader.exec_module(module)
    return module


class FakeResponse(io.BytesIO):
    def __init__(self, data):
        super().__init__(data)
        self.headers = {"Content-Length": str(len(data))}


class GetIsoTests(TempFolder):
    name = "debian-13.8.0-amd64-netinst.iso"
    data = b"pretend iso" * 1000

    def setUp(self):
        super().setUp()
        self.iso = load_get_iso()

    def download(self, served, answer="y"):
        digest = hashlib.sha512(self.data).hexdigest()
        sums = f"{digest}  {self.name}\n".encode()

        def fetch(url):
            return FakeResponse(sums if url.endswith("SUMS") else served)

        with mock.patch.object(self.iso, "fetch", fetch), \
                mock.patch("builtins.input", return_value=answer), \
                contextlib.redirect_stdout(io.StringIO()):
            return self.iso.main(["debian", str(self.dir)])

    def test_good_download_is_kept(self):
        self.assertEqual(self.download(self.data), 0)
        self.assertEqual((self.dir / self.name).read_bytes(), self.data)
        self.assertEqual(self.download(b"unused"), 0)  # verifies, no re-download

    def test_bad_download_is_deleted(self):
        self.assertEqual(self.download(b"tampered"), 1)
        self.assertEqual(list(self.dir.iterdir()), [])

    def test_nothing_downloads_without_a_yes(self):
        self.assertEqual(self.download(self.data, answer=""), 1)
        self.assertEqual(list(self.dir.iterdir()), [])

    def test_picks_only_the_wanted_file(self):
        digest = "a" * 64
        for key, name in (
                ("kali", "kali-linux-2026.3-installer-amd64.iso"),
                ("arch", "archlinux-2026.11.01-x86_64.iso"),
                ("debian", self.name)):
            pattern = self.iso.DOWNLOADS[key][3]
            sums = f"{digest}  ../{name}\n{digest}  other.iso\n{digest} *{name}\n"
            self.assertEqual(self.iso.pick(sums, pattern), (name, digest))
            self.assertIn(name, self.iso.address(key, name))
        self.assertIn("/iso/2026.11.01/", self.iso.address(
            "arch", "archlinux-2026.11.01-x86_64.iso"))

    def test_other_systems_open_the_official_page(self):
        with mock.patch.object(self.iso.webbrowser, "open") as browser, \
                contextlib.redirect_stdout(io.StringIO()):
            self.assertEqual(self.iso.main(["windows11"]), 0)
        self.assertIn("microsoft.com", browser.call_args[0][0])

    def test_network_failure_is_reported(self):
        with mock.patch.object(self.iso, "fetch", side_effect=OSError("offline")), \
                contextlib.redirect_stdout(io.StringIO()) as output:
            self.assertEqual(self.iso.main(["kali", str(self.dir)]), 1)
        self.assertIn("offline", output.getvalue())


class BootToolTests(unittest.TestCase):
    tool = {"name": "g", "binary": "g", "url": "https://example.com",
            "category": "boot", "install": {"apt": "g"}}

    def test_linux_boot_tools_skip_wsl(self):
        with mock.patch.object(wsl, "WINDOWS", True):
            self.assertFalse(wsl.needed(self.tool))
            self.assertTrue(installer.unsupported(self.tool))
            self.assertIn("no package", installer.explain(self.tool))

    def test_windows_boot_tools_on_linux(self):
        tool = dict(self.tool, install={"winget": "A.B"})
        with mock.patch.object(wsl, "WINDOWS", False):
            self.assertTrue(installer.unsupported(tool))
            self.assertFalse(installer.unsupported(self.tool))

    def test_asks_for_admin_when_windows_requires_it(self):
        error = OSError("needs elevation")
        error.winerror = scan.NEEDS_ADMIN
        tool = dict(self.tool, binary="rufus", install={"winget": "Rufus.Rufus"})
        with mock.patch.object(scan, "os") as fake_os, \
                mock.patch.object(scan.wsl, "needed", return_value=False), \
                mock.patch.object(scan, "find", return_value="rufus.exe"), \
                mock.patch.object(scan.subprocess, "call", side_effect=error), \
                mock.patch.object(scan, "elevate", return_value=0) as elevate:
            fake_os.name = "nt"
            self.assertEqual(scan.launch(tool, ""), 0)
        elevate.assert_called_once_with("rufus.exe", "", None)


class MenuTests(unittest.TestCase):
    def drive(self, keys):
        saved = banner.BANNER_FILE
        existed = saved.exists()
        try:
            return subprocess.run(
                [sys.executable, str(ROOT / "core" / "tulkit.py")], input=keys,
                capture_output=True, text=True, timeout=120)
        finally:
            if not existed and saved.exists():
                saved.unlink()

    def test_walk_through_every_screen(self):
        result = self.drive("1\nn\np\n0\ns\nport scanner nmap\n1\n0\n0\nd\n\nb\n99\nzz\n0\n")
        self.assertEqual(result.returncode, 0, result.stderr)
        for text in ("CATEGORIES", "SEARCH: port scanner nmap", "DOCTOR", "Open website"):
            self.assertIn(text, result.stdout)

    def test_end_of_input_exits_cleanly(self):
        result = self.drive("")
        self.assertEqual(result.returncode, 0, result.stderr)


if __name__ == "__main__":
    unittest.main()
