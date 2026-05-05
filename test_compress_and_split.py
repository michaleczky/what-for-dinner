#!/usr/bin/env python3

import unittest
import tempfile
import os
import datetime
import argparse
import hashlib
import shutil
import tarfile
import time
from unittest.mock import patch

import compress_and_split


class TestParseDatetime(unittest.TestCase):
    """Test datetime parsing function."""

    def test_parse_iso_format(self):
        """Test ISO format with T separator."""
        result = compress_and_split.parse_datetime("2026-05-03T14:30:45")
        self.assertEqual(result.year, 2026)
        self.assertEqual(result.month, 5)
        self.assertEqual(result.day, 3)
        self.assertEqual(result.hour, 14)
        self.assertEqual(result.minute, 30)
        self.assertEqual(result.second, 45)

    def test_parse_date_only(self):
        """Test date-only format."""
        result = compress_and_split.parse_datetime("2026-05-03")
        self.assertEqual(result.year, 2026)
        self.assertEqual(result.month, 5)
        self.assertEqual(result.day, 3)
        self.assertEqual(result.hour, 0)

    def test_parse_with_space_separator(self):
        """Test datetime with space separator (should convert to T)."""
        result = compress_and_split.parse_datetime("2026-05-03 14:30:45")
        self.assertEqual(result.year, 2026)
        self.assertEqual(result.hour, 14)

    def test_parse_with_whitespace(self):
        """Test parsing with leading/trailing whitespace."""
        result = compress_and_split.parse_datetime("  2026-05-03T14:30:45  ")
        self.assertEqual(result.year, 2026)

    def test_parse_invalid_format(self):
        """Test invalid datetime format raises error."""
        with self.assertRaises(argparse.ArgumentTypeError):
            compress_and_split.parse_datetime("invalid-date")

    def test_parse_timezone_aware(self):
        """Test timezone-aware datetime raises error."""
        with self.assertRaises(argparse.ArgumentTypeError):
            compress_and_split.parse_datetime("2026-05-03T14:30:45+02:00")


class TestValidateDateRange(unittest.TestCase):
    """Test the since/until ordering check."""

    def test_since_before_until_ok(self):
        compress_and_split.validate_date_range(
            datetime.datetime(2026, 5, 1),
            datetime.datetime(2026, 5, 5),
        )

    def test_only_since_ok(self):
        compress_and_split.validate_date_range(datetime.datetime(2026, 5, 1), None)

    def test_only_until_ok(self):
        compress_and_split.validate_date_range(None, datetime.datetime(2026, 5, 5))

    def test_neither_ok(self):
        compress_and_split.validate_date_range(None, None)

    def test_since_after_until_exits(self):
        with patch('sys.stderr'):
            with self.assertRaises(SystemExit):
                compress_and_split.validate_date_range(
                    datetime.datetime(2026, 5, 5),
                    datetime.datetime(2026, 5, 1),
                )

    def test_since_equal_to_until_exits(self):
        with patch('sys.stderr'):
            with self.assertRaises(SystemExit):
                compress_and_split.validate_date_range(
                    datetime.datetime(2026, 5, 5),
                    datetime.datetime(2026, 5, 5),
                )


class TestSha256File(unittest.TestCase):
    """Test the streaming SHA-256 helper."""

    def setUp(self):
        self.temp_dir = tempfile.mkdtemp()

    def tearDown(self):
        shutil.rmtree(self.temp_dir)

    def test_matches_hashlib_for_small_file(self):
        path = os.path.join(self.temp_dir, "small.bin")
        payload = b"hello world"
        with open(path, "wb") as f:
            f.write(payload)
        self.assertEqual(
            compress_and_split.sha256_file(path),
            hashlib.sha256(payload).hexdigest(),
        )

    def test_streams_across_multiple_blocks(self):
        path = os.path.join(self.temp_dir, "spanning.bin")
        # Pick a payload larger than the block size we pass in.
        payload = (b"abc" * 1000)
        with open(path, "wb") as f:
            f.write(payload)
        # Force a tiny block size so the streaming loop runs many iterations.
        digest = compress_and_split.sha256_file(path, block_size=64)
        self.assertEqual(digest, hashlib.sha256(payload).hexdigest())

    def test_empty_file(self):
        path = os.path.join(self.temp_dir, "empty.bin")
        open(path, "wb").close()
        self.assertEqual(
            compress_and_split.sha256_file(path),
            hashlib.sha256(b"").hexdigest(),
        )


class TestWarm(unittest.TestCase):
    """Test the warm() prefetch helper."""

    def setUp(self):
        self.temp_dir = tempfile.mkdtemp()
        self.path = os.path.join(self.temp_dir, "f.bin")
        with open(self.path, "wb") as f:
            f.write(b"x" * 4096)

    def tearDown(self):
        shutil.rmtree(self.temp_dir)

    def test_succeeds_on_normal_file(self):
        # Should return without error.
        compress_and_split.warm(self.path, attempts=1, delay=0)

    def test_retries_on_transient_oserror_then_succeeds(self):
        real_open = open
        remaining_failures = [2]

        def flaky_open(*args, **kwargs):
            if remaining_failures[0] > 0:
                remaining_failures[0] -= 1
                raise OSError("transient blip")
            return real_open(*args, **kwargs)

        with patch("builtins.open", side_effect=flaky_open), \
             patch("compress_and_split.time.sleep") as sleep:
            compress_and_split.warm(self.path, attempts=4, delay=0.01)

        self.assertEqual(remaining_failures[0], 0)
        self.assertEqual(sleep.call_count, 2)

    def test_raises_after_max_attempts(self):
        with patch("builtins.open", side_effect=OSError("permanent")), \
             patch("compress_and_split.time.sleep"):
            with self.assertRaises(OSError):
                compress_and_split.warm(self.path, attempts=3, delay=0.01)


class TestIterFilesWarmed(unittest.TestCase):
    """Test the prefetch generator preserves input order."""

    def test_yields_in_order_when_disabled(self):
        files = [f"/tmp/{name}" for name in "abcdef"]
        result = list(compress_and_split._iter_files_warmed(files, workers=0, lookahead=1))
        self.assertEqual(result, files)

    def test_preserves_order_with_workers_and_jitter(self):
        # Inverted delays would naturally cause out-of-order completion;
        # the generator must still yield in input order.
        files = list("abcdefghij")
        delays = {ch: 0.05 - 0.005 * i for i, ch in enumerate(files)}

        def slow_warm(path):
            time.sleep(delays[path])

        with patch("compress_and_split.warm", side_effect=slow_warm):
            result = list(
                compress_and_split._iter_files_warmed(files, workers=4, lookahead=8)
            )
        self.assertEqual(result, files)

    def test_propagates_warm_exception(self):
        with patch("compress_and_split.warm", side_effect=OSError("boom")):
            with self.assertRaises(OSError):
                list(
                    compress_and_split._iter_files_warmed(
                        ["a", "b"], workers=2, lookahead=2,
                    )
                )


class TestIsFileInRange(unittest.TestCase):
    """Test file date range filtering."""

    def setUp(self):
        """Create temporary test files."""
        self.temp_dir = tempfile.mkdtemp()
        self.test_file = os.path.join(self.temp_dir, "test.txt")
        with open(self.test_file, "w") as f:
            f.write("test content")

    def tearDown(self):
        """Clean up temporary files."""
        shutil.rmtree(self.temp_dir)

    def test_file_in_range_both_dates(self):
        """Test file within both since and until dates."""
        since = datetime.datetime(2000, 1, 1)
        until = datetime.datetime(2100, 1, 1)
        self.assertTrue(compress_and_split.is_file_in_range(self.test_file, since, until))

    def test_file_no_range(self):
        """Test file with no date restrictions."""
        self.assertTrue(compress_and_split.is_file_in_range(self.test_file))

    def test_file_since_only(self):
        """Test file with since date only."""
        since = datetime.datetime(2000, 1, 1)
        self.assertTrue(compress_and_split.is_file_in_range(self.test_file, since_dt=since))

    def test_file_until_only(self):
        """Test file with until date only."""
        until = datetime.datetime(2100, 1, 1)
        self.assertTrue(compress_and_split.is_file_in_range(self.test_file, until_dt=until))

    def test_file_outside_since(self):
        """File whose timestamps are all before `since` is excluded."""
        since = datetime.datetime(2100, 1, 1)
        self.assertFalse(compress_and_split.is_file_in_range(self.test_file, since_dt=since))

    def test_file_outside_until(self):
        """File whose timestamps are all after `until` is excluded."""
        until = datetime.datetime(2000, 1, 1)
        self.assertFalse(compress_and_split.is_file_in_range(self.test_file, until_dt=until))


class TestFormatRangeSuffix(unittest.TestCase):
    """Test range suffix formatting."""

    def test_no_dates(self):
        self.assertEqual(compress_and_split.format_range_suffix(), "")

    def test_since_only(self):
        since = datetime.datetime(2026, 5, 3, 10, 30)
        result = compress_and_split.format_range_suffix(since_dt=since)
        self.assertIn("incremental", result)
        self.assertIn("since_202605031030", result)

    def test_until_only(self):
        until = datetime.datetime(2026, 5, 3, 10, 30)
        result = compress_and_split.format_range_suffix(until_dt=until)
        self.assertIn("incremental", result)
        self.assertIn("until_202605031030", result)

    def test_both_dates(self):
        since = datetime.datetime(2026, 5, 1, 0, 0)
        until = datetime.datetime(2026, 5, 3, 23, 59)
        result = compress_and_split.format_range_suffix(since_dt=since, until_dt=until)
        self.assertIn("incremental", result)
        self.assertIn("since_202605010000", result)
        self.assertIn("until_202605032359", result)


class TestValidateSourceDirectory(unittest.TestCase):
    """Test source directory validation."""

    def test_valid_directory(self):
        temp_dir = tempfile.mkdtemp()
        try:
            compress_and_split.validate_source_directory(temp_dir)
        finally:
            shutil.rmtree(temp_dir)

    def test_invalid_directory_exits(self):
        with patch('sys.stderr'):
            with self.assertRaises(SystemExit):
                compress_and_split.validate_source_directory("/nonexistent/path")


class TestHandleIncrementalBackup(unittest.TestCase):
    """Test incremental backup handling."""

    def setUp(self):
        self.temp_dir = tempfile.mkdtemp()
        with open(os.path.join(self.temp_dir, "test.txt"), "w") as f:
            f.write("test")

    def tearDown(self):
        shutil.rmtree(self.temp_dir)

    def test_no_range_specified(self):
        prefix, include_paths = compress_and_split.handle_incremental_backup(
            self.temp_dir, "backup", None, None,
        )
        self.assertEqual(prefix, "backup")
        self.assertIsNone(include_paths)

    def test_with_date_range(self):
        # Use a wide window so the freshly-created file is captured.
        since = datetime.datetime(2000, 1, 1)
        until = datetime.datetime(2100, 1, 1)
        prefix, include_paths = compress_and_split.handle_incremental_backup(
            self.temp_dir, "backup", since, until,
        )
        self.assertIn("incremental", prefix)
        self.assertIn("since_", prefix)
        self.assertIsNotNone(include_paths)
        self.assertEqual(len(include_paths), 1)


class TestWriteFunctions(unittest.TestCase):
    """Test file writing functions."""

    def setUp(self):
        self.temp_dir = tempfile.mkdtemp()
        self.output_prefix = os.path.join(self.temp_dir, "backup")

    def tearDown(self):
        shutil.rmtree(self.temp_dir)

    def test_write_checksums(self):
        checksums = [
            "abc123  file1.tar.gz.001",
            "def456  file1.tar.gz.002",
        ]
        compress_and_split.write_checksums(checksums, self.output_prefix)

        checksum_file = f"{self.output_prefix}.sha256"
        self.assertTrue(os.path.exists(checksum_file))
        with open(checksum_file, "r") as f:
            content = f.read()
        self.assertIn("abc123", content)
        self.assertIn("def456", content)

    def test_write_file_list(self):
        files = ["file1.txt", "file2.txt", "dir/file3.txt"]
        compress_and_split.write_file_list(files, self.output_prefix)

        file_list = f"{self.output_prefix}_filelist.txt"
        self.assertTrue(os.path.exists(file_list))
        with open(file_list, "r") as f:
            content = f.read()
        for filename in files:
            self.assertIn(filename, content)

    def test_write_instructions(self):
        compress_and_split.write_instructions(self.output_prefix)

        instructions_file = f"{self.output_prefix}_instructions.txt"
        self.assertTrue(os.path.exists(instructions_file))
        with open(instructions_file, "r") as f:
            content = f.read()
        self.assertIn("extract", content.lower())
        self.assertIn("tar", content)


class TestPrepareOutputs(unittest.TestCase):
    """Test the existing-output check + remove combo."""

    def setUp(self):
        self.temp_dir = tempfile.mkdtemp()
        self.output_prefix = os.path.join(self.temp_dir, "backup")
        self.test_files = [
            f"{self.output_prefix}.tar.gz.001",
            f"{self.output_prefix}.tar.gz.002",
            f"{self.output_prefix}.sha256",
            f"{self.output_prefix}_filelist.txt",
        ]
        for filepath in self.test_files:
            with open(filepath, "w") as f:
                f.write("test")

    def tearDown(self):
        shutil.rmtree(self.temp_dir)

    def test_overwrite_removes_existing(self):
        compress_and_split.prepare_outputs(self.output_prefix, overwrite=True)
        for filepath in self.test_files:
            self.assertFalse(os.path.exists(filepath))

    def test_no_overwrite_exits(self):
        with patch('sys.stderr'):
            with self.assertRaises(SystemExit):
                compress_and_split.prepare_outputs(self.output_prefix, overwrite=False)
        # Files should still exist after the rejection.
        for filepath in self.test_files:
            self.assertTrue(os.path.exists(filepath))


class TestCollectFilesInRange(unittest.TestCase):
    """Test file collection with date ranges."""

    def setUp(self):
        self.temp_dir = tempfile.mkdtemp()
        self.subdir = os.path.join(self.temp_dir, "subdir")
        os.makedirs(self.subdir)

    def tearDown(self):
        shutil.rmtree(self.temp_dir)

    def test_collect_all_files(self):
        for i in range(3):
            with open(os.path.join(self.temp_dir, f"file{i}.txt"), "w") as f:
                f.write(f"content {i}")

        files = compress_and_split.collect_files_in_range(self.temp_dir)
        self.assertEqual(len(files), 3)

    def test_collect_sorted_files(self):
        for name in ["zulu.txt", "alpha.txt", "bravo.txt"]:
            with open(os.path.join(self.temp_dir, name), "w") as f:
                f.write("content")

        files = compress_and_split.collect_files_in_range(self.temp_dir)
        basenames = [os.path.basename(f) for f in files]
        self.assertEqual(basenames, sorted(basenames))


class TestCompressAndSplitEndToEnd(unittest.TestCase):
    """Drive the top-level entry point and verify outputs."""

    def setUp(self):
        self.work_dir = tempfile.mkdtemp()
        self.source_dir = os.path.join(self.work_dir, "src")
        os.makedirs(self.source_dir)
        # Two small files so the whole archive is one part.
        for name, payload in [("a.txt", b"alpha"), ("b.txt", b"bravo")]:
            with open(os.path.join(self.source_dir, name), "wb") as f:
                f.write(payload)
        self.output_prefix = os.path.join(self.work_dir, "backup")

    def tearDown(self):
        shutil.rmtree(self.work_dir)

    def test_produces_archive_and_valid_streamed_checksum(self):
        compress_and_split.compress_and_split(
            self.source_dir, self.output_prefix, chunk_size=1,
        )

        parts = sorted(
            p for p in os.listdir(self.work_dir) if p.startswith("backup.tar.gz.")
        )
        self.assertGreaterEqual(len(parts), 1)

        # Recorded checksums should match a fresh stream-hash of each part.
        checksum_file = f"{self.output_prefix}.sha256"
        recorded = {}
        with open(checksum_file) as f:
            for line in f:
                line = line.strip()
                if not line:
                    continue
                digest, path = line.split("  ", 1)
                recorded[path] = digest
        for part in parts:
            full = os.path.join(self.work_dir, part)
            self.assertEqual(recorded[full], compress_and_split.sha256_file(full))

        # And the concatenated parts should be a valid tar.gz containing both files.
        combined = os.path.join(self.work_dir, "combined.tar.gz")
        with open(combined, "wb") as out:
            for part in parts:
                with open(os.path.join(self.work_dir, part), "rb") as inp:
                    shutil.copyfileobj(inp, out)
        with tarfile.open(combined, "r:gz") as tar:
            names = {os.path.basename(m.name) for m in tar.getmembers() if m.isfile()}
        self.assertEqual(names, {"a.txt", "b.txt"})

    def test_rejects_inverted_date_range(self):
        since = datetime.datetime(2100, 1, 1)
        until = datetime.datetime(2000, 1, 1)
        with patch('sys.stderr'):
            with self.assertRaises(SystemExit):
                compress_and_split.compress_and_split(
                    self.source_dir, self.output_prefix,
                    since=since, until=until,
                )

    def test_workers_mode_produces_identical_archive(self):
        # Run with workers=4 in a separate output prefix and verify the
        # archive's file set matches the serial run.
        prefix_parallel = os.path.join(self.work_dir, "backup_parallel")
        compress_and_split.compress_and_split(
            self.source_dir, prefix_parallel, chunk_size=1, workers=4,
        )

        parts = sorted(
            p for p in os.listdir(self.work_dir)
            if p.startswith("backup_parallel.tar.gz.")
        )
        combined = os.path.join(self.work_dir, "combined_parallel.tar.gz")
        with open(combined, "wb") as out:
            for part in parts:
                with open(os.path.join(self.work_dir, part), "rb") as inp:
                    shutil.copyfileobj(inp, out)
        with tarfile.open(combined, "r:gz") as tar:
            names = {os.path.basename(m.name) for m in tar.getmembers() if m.isfile()}
        self.assertEqual(names, {"a.txt", "b.txt"})


if __name__ == "__main__":
    unittest.main()
