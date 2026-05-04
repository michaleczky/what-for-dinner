#!/usr/bin/env python3

import unittest
import tempfile
import os
import datetime
import argparse
import sys
from unittest.mock import patch, MagicMock, call
import shutil

# Import the module to test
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


class TestBuild7zCommand(unittest.TestCase):
    """Test 7z command building."""
    
    def test_build_command_without_include_paths(self):
        """Test building command without filtered paths."""
        cmd, cwd, output_archive = compress_and_split.build_7z_command(
            "/usr/bin/7z",
            "backup",
            "/home/user/data",
            2147483648,  # 2GB
            include_paths=None
        )
        self.assertIn("7z", cmd)
        self.assertIn("a", cmd)
        self.assertIn("-t7z", cmd)
        self.assertIn("-v2048m", cmd)
        self.assertIn("-mx=9", cmd)
        self.assertIn("data", cmd)  # Should include directory basename
    
    def test_build_command_with_include_paths(self):
        """Test building command with specific file paths."""
        include_paths = ["/home/user/data/file1.txt", "/home/user/data/file2.txt"]
        cmd, cwd, output_archive = compress_and_split.build_7z_command(
            "/usr/bin/7z",
            "backup",
            "/home/user/data",
            1073741824,  # 1GB
            include_paths=include_paths
        )
        self.assertIn("-v1024m", cmd)
        # Command should have the base args + 2 file paths
        self.assertTrue(len(cmd) >= 7)


class TestCalculateChecksums(unittest.TestCase):
    """Test checksum calculation for archive parts."""
    
    def setUp(self):
        """Create temporary test archive parts."""
        self.temp_dir = tempfile.mkdtemp()
    
    def tearDown(self):
        """Clean up temporary files."""
        shutil.rmtree(self.temp_dir)
    
    def test_calculate_checksums(self):
        """Test calculating checksums for archive parts."""
        # Create mock archive parts
        part1 = os.path.join(self.temp_dir, "archive.7z.001")
        part2 = os.path.join(self.temp_dir, "archive.7z.002")
        
        with open(part1, "wb") as f:
            f.write(b"part1 content")
        with open(part2, "wb") as f:
            f.write(b"part2 content")
        
        checksums, parts = compress_and_split.calculate_checksums(
            os.path.join(self.temp_dir, "archive.7z.*")
        )
        
        self.assertEqual(len(checksums), 2)
        self.assertEqual(len(parts), 2)
        for checksum in checksums:
            self.assertIn("archive.7z", checksum)
            # SHA256 is 64 hex chars followed by 2 spaces and filename
            self.assertTrue(len(checksum.split("  ")[0]) == 64)
    
    def test_calculate_checksums_no_files(self):
        """Test error when no archive parts found."""
        with self.assertRaises(RuntimeError):
            compress_and_split.calculate_checksums(
                os.path.join(self.temp_dir, "nonexistent.7z.*")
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
        since = datetime.datetime(2026, 5, 1)
        until = datetime.datetime(2026, 5, 5)
        result = compress_and_split.is_file_in_range(self.test_file, since, until)
        self.assertTrue(result)
    
    def test_file_no_range(self):
        """Test file with no date restrictions."""
        result = compress_and_split.is_file_in_range(self.test_file)
        self.assertTrue(result)
    
    def test_file_since_only(self):
        """Test file with since date only."""
        since = datetime.datetime(2026, 5, 1)
        result = compress_and_split.is_file_in_range(self.test_file, since_dt=since)
        self.assertTrue(result)
    
    def test_file_until_only(self):
        """Test file with until date only."""
        until = datetime.datetime(2030, 1, 1)
        result = compress_and_split.is_file_in_range(self.test_file, until_dt=until)
        self.assertTrue(result)


class TestFormatRangeSuffix(unittest.TestCase):
    """Test range suffix formatting."""
    
    def test_no_dates(self):
        """Test suffix with no dates."""
        result = compress_and_split.format_range_suffix()
        self.assertEqual(result, "")
    
    def test_since_only(self):
        """Test suffix with since date."""
        since = datetime.datetime(2026, 5, 3, 10, 30)
        result = compress_and_split.format_range_suffix(since_dt=since)
        self.assertIn("incremental", result)
        self.assertIn("since_202605031030", result)
    
    def test_until_only(self):
        """Test suffix with until date."""
        until = datetime.datetime(2026, 5, 3, 10, 30)
        result = compress_and_split.format_range_suffix(until_dt=until)
        self.assertIn("incremental", result)
        self.assertIn("until_202605031030", result)
    
    def test_both_dates(self):
        """Test suffix with both dates."""
        since = datetime.datetime(2026, 5, 1, 0, 0)
        until = datetime.datetime(2026, 5, 3, 23, 59)
        result = compress_and_split.format_range_suffix(since_dt=since, until_dt=until)
        self.assertIn("incremental", result)
        self.assertIn("since_202605010000", result)
        self.assertIn("until_202605032359", result)


class TestValidationFunctions(unittest.TestCase):
    """Test validation helper functions."""
    
    def test_validate_source_directory_valid(self):
        """Test validation with valid directory."""
        temp_dir = tempfile.mkdtemp()
        try:
            # Should not raise
            compress_and_split.validate_source_directory(temp_dir)
        finally:
            shutil.rmtree(temp_dir)
    
    def test_validate_source_directory_invalid(self):
        """Test validation with non-existent directory."""
        with self.assertRaises(SystemExit):
            with patch('sys.stderr'):
                compress_and_split.validate_source_directory("/nonexistent/path")
    
    @patch('compress_and_split.find_7z_executable')
    def test_validate_7z_installed_found(self, mock_find):
        """Test 7z validation when installed."""
        mock_find.return_value = "/usr/bin/7z"
        # Should not raise
        compress_and_split.validate_7z_installed()
    
    @patch('compress_and_split.find_7z_executable')
    def test_validate_7z_installed_not_found(self, mock_find):
        """Test 7z validation when not installed."""
        mock_find.return_value = None
        with self.assertRaises(SystemExit):
            with patch('sys.stderr'):
                compress_and_split.validate_7z_installed()


class TestHandleIncrementalBackup(unittest.TestCase):
    """Test incremental backup handling."""
    
    def setUp(self):
        """Create temporary test directory."""
        self.temp_dir = tempfile.mkdtemp()
        # Create a test file
        with open(os.path.join(self.temp_dir, "test.txt"), "w") as f:
            f.write("test")
    
    def tearDown(self):
        """Clean up."""
        shutil.rmtree(self.temp_dir)
    
    def test_no_range_specified(self):
        """Test when no date range is specified."""
        prefix, include_paths = compress_and_split.handle_incremental_backup(
            self.temp_dir, "backup", None, None, verbose=False
        )
        self.assertEqual(prefix, "backup")
        self.assertIsNone(include_paths)
    
    def test_with_date_range(self):
        """Test with date range specified."""
        since = datetime.datetime(2026, 5, 1)
        until = datetime.datetime(2026, 5, 5)
        prefix, include_paths = compress_and_split.handle_incremental_backup(
            self.temp_dir, "backup", since, until, verbose=False
        )
        self.assertIn("incremental", prefix)
        self.assertIn("since_", prefix)
        self.assertIsNotNone(include_paths)


class TestWriteFunctions(unittest.TestCase):
    """Test file writing functions."""
    
    def setUp(self):
        """Create temporary directory for output files."""
        self.temp_dir = tempfile.mkdtemp()
        self.output_prefix = os.path.join(self.temp_dir, "backup")
    
    def tearDown(self):
        """Clean up temporary files."""
        shutil.rmtree(self.temp_dir)
    
    def test_write_checksums(self):
        """Test writing checksums file."""
        checksums = [
            "abc123  file1.7z.001",
            "def456  file1.7z.002"
        ]
        compress_and_split.write_checksums(checksums, self.output_prefix, verbose=False)
        
        checksum_file = f"{self.output_prefix}.sha256"
        self.assertTrue(os.path.exists(checksum_file))
        with open(checksum_file, "r") as f:
            content = f.read()
        self.assertIn("abc123", content)
        self.assertIn("def456", content)
    
    def test_write_file_list(self):
        """Test writing file list."""
        files = ["file1.txt", "file2.txt", "dir/file3.txt"]
        compress_and_split.write_file_list(files, self.output_prefix, verbose=False)
        
        file_list = f"{self.output_prefix}_filelist.txt"
        self.assertTrue(os.path.exists(file_list))
        with open(file_list, "r") as f:
            content = f.read()
        for filename in files:
            self.assertIn(filename, content)
    
    def test_write_instructions(self):
        """Test writing instructions file."""
        compress_and_split.write_instructions(self.output_prefix, verbose=False)
        
        instructions_file = f"{self.output_prefix}_instructions.txt"
        self.assertTrue(os.path.exists(instructions_file))
        with open(instructions_file, "r") as f:
            content = f.read()
        self.assertIn("extract", content.lower())
        self.assertIn("7z", content)


class TestRemoveExistingOutputs(unittest.TestCase):
    """Test removal of existing output files."""
    
    def setUp(self):
        """Create temporary directory with mock files."""
        self.temp_dir = tempfile.mkdtemp()
        self.output_prefix = os.path.join(self.temp_dir, "backup")
    
    def tearDown(self):
        """Clean up temporary files."""
        shutil.rmtree(self.temp_dir)
    
    def test_remove_existing_outputs(self):
        """Test removal of existing output files."""
        # Create mock files
        test_files = [
            f"{self.output_prefix}.7z.001",
            f"{self.output_prefix}.7z.002",
            f"{self.output_prefix}.sha256",
            f"{self.output_prefix}_filelist.txt"
        ]
        for filepath in test_files:
            with open(filepath, "w") as f:
                f.write("test")
        
        # Verify files exist
        for filepath in test_files:
            self.assertTrue(os.path.exists(filepath))
        
        # Remove them
        compress_and_split.remove_existing_outputs(self.output_prefix, verbose=False)
        
        # Verify they're gone
        for filepath in test_files:
            self.assertFalse(os.path.exists(filepath))


class TestCollectFilesInRange(unittest.TestCase):
    """Test file collection with date ranges."""
    
    def setUp(self):
        """Create temporary directory with test files."""
        self.temp_dir = tempfile.mkdtemp()
        self.subdir = os.path.join(self.temp_dir, "subdir")
        os.makedirs(self.subdir)
    
    def tearDown(self):
        """Clean up temporary files."""
        shutil.rmtree(self.temp_dir)
    
    def test_collect_all_files(self):
        """Test collecting all files when no range specified."""
        # Create test files
        for i in range(3):
            with open(os.path.join(self.temp_dir, f"file{i}.txt"), "w") as f:
                f.write(f"content {i}")
        
        files = compress_and_split.collect_files_in_range(self.temp_dir)
        self.assertEqual(len(files), 3)
    
    def test_collect_sorted_files(self):
        """Test that collected files are sorted."""
        for name in ["zulu.txt", "alpha.txt", "bravo.txt"]:
            with open(os.path.join(self.temp_dir, name), "w") as f:
                f.write("content")
        
        files = compress_and_split.collect_files_in_range(self.temp_dir)
        basenames = [os.path.basename(f) for f in files]
        self.assertEqual(basenames, sorted(basenames))


class TestFind7zExecutable(unittest.TestCase):
    """Test 7z executable detection."""
    
    @patch('shutil.which')
    def test_find_7z_found(self, mock_which):
        """Test finding 7z when it exists."""
        mock_which.return_value = "/usr/bin/7z"
        result = compress_and_split.find_7z_executable()
        self.assertEqual(result, "/usr/bin/7z")
        mock_which.assert_called_once_with("7z")
    
    @patch('shutil.which')
    def test_find_7z_not_found(self, mock_which):
        """Test 7z not found."""
        mock_which.return_value = None
        result = compress_and_split.find_7z_executable()
        self.assertIsNone(result)


if __name__ == "__main__":
    unittest.main()
