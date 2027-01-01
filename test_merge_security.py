"""Integration-specific synthetic regressions for merged P0 code."""
import os
from pathlib import Path
import subprocess
import sys
import tempfile
import unittest
from unittest.mock import patch
from types import SimpleNamespace

from store import Store
from folder_sync import sync_folder
import folder_sync

HERE = Path(__file__).resolve().parent


class MergeSecurity(unittest.TestCase):
    def setUp(self):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        # macOS TEMP may have a /var or /tmp symlink ancestor. Only resolve
        # the test-owned temporary root, before selecting synthetic folders.
        self.root = Path(tmp.name).resolve()
        self.home = self.root / "private-store"
        self.store = Store(self.home)
        self.source = self.root / "selected"
        self.source.mkdir()

    def sync(self):
        return sync_folder(self.store, "demo", "fixture", self.source, confirmed=True)

    def test_legacy_manual_index_does_not_follow_hardlink(self):
        outside = self.root / "outside.txt"
        outside.write_text("outside_fixture", encoding="utf-8")
        try:
            os.link(outside, self.home / "Documents" / "link.txt")
        except (OSError, NotImplementedError):
            self.skipTest("hardlinks unavailable")
        with self.assertRaises((ValueError, OSError)):
            self.store.index("demo", "link.txt")
        self.assertEqual(self.store.search("demo", "outside_fixture")["hits"], [])

    @unittest.skipUnless(hasattr(os, "mkfifo"), "FIFO unavailable")
    def test_legacy_manual_index_does_not_block_opening_fifo(self):
        os.mkfifo(self.home / "Documents" / "pipe.txt")
        proc = subprocess.run([sys.executable, "-B", str(HERE / "memory_cli.py"),
                               "--home", str(self.home), "index", "demo", "pipe.txt"],
                              capture_output=True, timeout=3)
        self.assertNotEqual(proc.returncode, 0)
        self.assertEqual(self.store.status("demo")["active_records"], 0)

    def test_hidden_attribute_excludes_windows_style_hidden_entries(self):
        # Linux fixture that simulates Windows file attributes. Does not prove actual
        # Windows platform behavior; real platform tests must still be run separately.
        hidden = self.source / "hidden.txt"
        hidden.write_text("invisiblex", encoding="utf-8")
        visible = self.source / "visible.txt"
        visible.write_text("ordinaryy", encoding="utf-8")
        original_lstat = Path.lstat

        class HiddenStat:
            st_file_attributes = 0x2

            def __init__(self, base):
                self.base = base

            def __getattr__(self, key):
                return getattr(self.base, key)

        def fake_lstat(path):
            original = original_lstat(path)
            return HiddenStat(original) if path == hidden else original

        with patch.object(Path, "lstat", fake_lstat):
            r = self.sync()
        self.assertEqual(r["indexed"], 1)
        self.assertEqual(self.store.search("demo", "invisiblex")["hits"], [])
        self.assertEqual(len(self.store.search("demo", "ordinaryy")["hits"]), 1)

    def test_replacement_during_sync_preserves_prior_snapshot(self):
        file_ = self.source / "note.txt"
        file_.write_text("violet fixture", encoding="utf-8")
        self.assertEqual(self.sync()["indexed"], 1)
        old_id = self.store.search("demo", "violet")["hits"][0]["id"]
        file_.write_text("orange fixture", encoding="utf-8")
        original_index = self.store._index_prepared

        def change_path(*args, **kwargs):
            result = original_index(*args, **kwargs)
            self.source.rename(self.root / "old-source")
            self.source.mkdir()
            (self.source / "note.txt").write_text("other fixture", encoding="utf-8")
            return result

        with patch.object(self.store, "_index_prepared", change_path):
            r = self.sync()
        self.assertEqual(r["status"], "offline")
        self.assertEqual(r["indexed"], 0)
        self.assertEqual(self.store.search("demo", "orange")["hits"], [])
        self.assertEqual(self.store.search("demo", "other")["hits"], [])
        hit = self.store.search("demo", "violet")["hits"][0]
        self.assertEqual(hit["id"], old_id)
        self.assertEqual(hit["sources"][0]["status"], "unavailable")
        self.assertEqual(hit["sources"][0]["source_version"], 1)


    def _windows_read(self, *, change_path=None, change_fd=None, mismatch_fd=None,
                      missing_birthtime=False):
        # Model the CPython/Windows distinction: lstat ctime is creation time,
        # fstat ctime is metadata-change time. Actual path is synthetic only.
        p = self.source / "windows.txt"
        p.write_bytes(b"synthetic file")
        current = p.lstat()
        base = dict(st_ino=current.st_ino, st_dev=current.st_dev,
                    st_size=current.st_size, st_mtime_ns=3000,
                    st_birthtime_ns=1000, st_ctime_ns=1000,
                    st_mode=current.st_mode, st_nlink=current.st_nlink)
        path_before = SimpleNamespace(**base)
        fd_before = SimpleNamespace(**(base | {"st_ctime_ns": 2000} | (mismatch_fd or {})))
        fd_after = SimpleNamespace(**(vars(fd_before) | (change_fd or {})))
        path_after = SimpleNamespace(**(base | (change_path or {})))
        if missing_birthtime:
            del fd_before.st_birthtime_ns
            del fd_after.st_birthtime_ns
        root_id = folder_sync._identity(self.source.lstat())
        with (patch.object(folder_sync, "_WINDOWS", True, create=True),
              patch.object(folder_sync, "_checked_info", side_effect=[path_before, path_after]),
              patch.object(folder_sync.os, "fstat", side_effect=[fd_before, fd_after])):
            return folder_sync._read(self.source, p, root_id)

    def test_windows_compatible_path_handle_timestamps(self):
        self.assertEqual(self._windows_read(), b"synthetic file")

    def test_windows_cross_api_identity_and_common_fields_still_required(self):
        for changed in ({"st_dev": -1}, {"st_ino": -1}, {"st_size": 0},
                        {"st_mtime_ns": 3001}, {"st_birthtime_ns": 1001}):
            with self.subTest(changed=changed), self.assertRaises(OSError):
                self._windows_read(mismatch_fd=changed)
        with self.assertRaises(OSError):
            self._windows_read(missing_birthtime=True)

    def test_windows_same_api_ctime_and_identity_changes_still_denied(self):
        for changed in ({"st_ctime_ns": 2999}, {"st_mtime_ns": 3001},
                        {"st_ino": -1}, {"st_size": 0},
                        {"st_birthtime_ns": 1001}):
            for target in ("change_path", "change_fd"):
                with self.subTest(changed=changed, target=target), self.assertRaises(OSError):
                    self._windows_read(**{target: changed})


if __name__ == "__main__":
    unittest.main()
