#!/usr/bin/env python3

import argparse
import datetime
import glob
import hashlib
import io
import os
import sys
import tarfile
import time
from collections import deque
from concurrent.futures import ThreadPoolExecutor

DEFAULT_CHUNK_SIZE_MB = 2 * 1024  # 2GB in MB

INSTRUCTIONS_TEMPLATE = """To extract the split archive:
1. Verify checksums:
   sha256sum -c {output_prefix}.sha256
2. Concatenate the parts:
   cat {output_prefix}.tar.gz.* > {output_prefix}.tar.gz
3. Extract the archive:
   tar -xzf {output_prefix}.tar.gz
"""

EXAMPLES_HELP = """
Examples:
  # Compress with default 2GB chunks
  %(prog)s /path/to/dir backup_prefix

  # Compress with 1GB chunks
  %(prog)s /path/to/dir backup_prefix --chunk-size 1024

  # Incremental backup since a datetime
  %(prog)s /path/to/dir backup_prefix --since 2026-05-03T00:00:00

  # Backup files until a datetime
  %(prog)s /path/to/dir backup_prefix --until 2026-05-03T23:59:59

  # Overwrite existing backup files
  %(prog)s /path/to/dir backup_prefix --overwrite
"""


def _log(msg):
    print(msg, file=sys.stderr)


# ---------- date filtering ----------

def parse_datetime(value):
    value = value.strip()
    if " " in value and "T" not in value:
        value = value.replace(" ", "T")
    try:
        dt = datetime.datetime.fromisoformat(value)
    except ValueError:
        raise argparse.ArgumentTypeError(
            "Invalid datetime format. Use YYYY-MM-DD or YYYY-MM-DDTHH:MM:SS"
        )
    if dt.tzinfo is not None:
        raise argparse.ArgumentTypeError(
            "Timezone-aware datetimes are not supported; use local time without offset."
        )
    return dt


def validate_date_range(since_dt, until_dt):
    if since_dt is not None and until_dt is not None and since_dt >= until_dt:
        _log(
            f"Error: --since ({since_dt.isoformat()}) must be before "
            f"--until ({until_dt.isoformat()})."
        )
        sys.exit(1)


def is_file_in_range(path, since_dt=None, until_dt=None):
    stats = os.stat(path)
    timestamps = [stats.st_mtime, stats.st_ctime]
    # st_birthtime is the true creation time on macOS/BSD; absent on Linux.
    if hasattr(stats, 'st_birthtime'):
        timestamps.append(stats.st_birthtime)
    dt = datetime.datetime.fromtimestamp(max(timestamps))
    after_since = since_dt is None or dt > since_dt
    before_until = until_dt is None or dt < until_dt
    return after_since and before_until


def collect_files_in_range(source_dir, since_dt=None, until_dt=None):
    files = []
    for root, _, filenames in os.walk(source_dir):
        for filename in filenames:
            path = os.path.join(root, filename)
            if is_file_in_range(path, since_dt, until_dt):
                files.append(path)
    files.sort()
    return files


def format_range_suffix(since_dt=None, until_dt=None):
    parts = []
    if since_dt:
        parts.append(f"since_{since_dt:%Y%m%d%H%M}")
    if until_dt:
        parts.append(f"until_{until_dt:%Y%m%d%H%M}")
    if parts:
        return f"incremental_{'_'.join(parts)}"
    return ""


# ---------- archive writing ----------

def sha256_file(path, block_size=1024 * 1024):
    h = hashlib.sha256()
    with open(path, 'rb') as f:
        for block in iter(lambda: f.read(block_size), b''):
            h.update(block)
    return h.hexdigest()


def warm(path, attempts=4, delay=2.0):
    """Read the file once to force a cloud filesystem (e.g. OneDrive) to
    materialize it locally. Retries with exponential backoff on OSError."""
    for attempt in range(1, attempts + 1):
        try:
            with open(path, 'rb') as f:
                while f.read(1 << 20):
                    pass
            return
        except OSError as e:
            if attempt == attempts:
                raise
            _log(f"{path}: {e}; retry {attempt}/{attempts - 1} in {delay:.0f}s")
            time.sleep(delay)
            delay *= 2


def _iter_files_warmed(files, workers, lookahead):
    """Yield paths in input order. With workers > 0, run `warm` on a sliding
    window of `lookahead` files in parallel so cloud-stored files are local
    by the time the consumer reads them."""
    if workers <= 0:
        yield from files
        return

    pool = ThreadPoolExecutor(max_workers=workers)
    pending = deque()
    try:
        idx = 0
        n = len(files)
        while idx < n and len(pending) < lookahead:
            pending.append((files[idx], pool.submit(warm, files[idx])))
            idx += 1
        while pending:
            path, fut = pending.popleft()
            fut.result()
            yield path
            if idx < n:
                pending.append((files[idx], pool.submit(warm, files[idx])))
                idx += 1
    finally:
        for _, fut in pending:
            fut.cancel()
        pool.shutdown(wait=True)


class SplitWriter(io.IOBase):
    def __init__(self, output_prefix, chunk_size_bytes):
        self.output_prefix = output_prefix
        self.chunk_size = chunk_size_bytes
        self.parts = []
        self.current_part = None
        self.current_size = 0
        self.part_num = 0
        self._open_next_part()

    def _open_next_part(self):
        if self.current_part:
            self.current_part.close()
        self.part_num += 1
        part_name = f"{self.output_prefix}.tar.gz.{self.part_num:03d}"
        self.current_part = open(part_name, 'wb')
        self.parts.append(part_name)
        self.current_size = 0
        _log(f"Starting part {self.part_num}")

    def write(self, data):
        if not data:
            return 0
        written = 0
        while data:
            if self.current_size >= self.chunk_size:
                self._open_next_part()
            to_write = min(len(data), self.chunk_size - self.current_size)
            self.current_part.write(data[:to_write])
            self.current_size += to_write
            written += to_write
            data = data[to_write:]
        return written

    def close(self):
        if self.current_part:
            self.current_part.close()
            self.current_part = None
        if not hasattr(self, '_closed'):
            _log(f"Closed last part, total parts: {self.part_num}")
            self._closed = True


def compress_with_tar(source_dir, output_prefix, chunk_size_bytes,
                      include_paths=None, workers=0, lookahead=None):
    source_dir = os.path.abspath(source_dir)

    if include_paths is None:
        include_paths = []
        for root, _, filenames in os.walk(source_dir):
            for filename in filenames:
                include_paths.append(os.path.join(root, filename))
        include_paths.sort()

    if lookahead is None:
        lookahead = max(workers * 2, 1)

    total_files = len(include_paths)
    _log(f"Creating split tar.gz archive of {source_dir} with {total_files} files...")
    if workers > 0:
        _log(f"Prefetching with {workers} workers, lookahead {lookahead}")

    split_writer = SplitWriter(output_prefix, chunk_size_bytes)
    error_list = []

    try:
        last_percent = 0
        with tarfile.open(fileobj=split_writer, mode='w:gz') as tar:
            warmed = _iter_files_warmed(include_paths, workers, lookahead)
            for i, file_path in enumerate(warmed):
                try:
                    rel_path = os.path.relpath(file_path, os.path.dirname(source_dir))
                    tar.add(file_path, arcname=rel_path)   
                    percent = (i + 1) / total_files * 100
                    current_percent = int(round(percent))
                    if current_percent > last_percent:
                        _log(f"Progress: {i+1}/{total_files} files ({current_percent}%)")
                    last_percent = current_percent
                except OSError as e:
                    msg = f"{file_path}: {e}"
                    error_list.append(msg)
                    _log(msg)
                    
    finally:
        split_writer.close()

    parts = split_writer.parts

    checksums = []
    for part in parts:
        checksums.append(f"{sha256_file(part)}  {part}")
        size_mb = os.path.getsize(part) / (1024 * 1024)
        _log(f"Created {part} ({size_mb:.0f}MB)")

    return checksums, include_paths, error_list


# ---------- output files ----------

def write_checksums(checksums, output_prefix):
    with open(f"{output_prefix}.sha256", "w") as f:
        f.write("\n".join(checksums) + "\n")
    _log(f"Wrote checksums to {output_prefix}.sha256")


def write_file_list(files, output_prefix):
    with open(f"{output_prefix}_filelist.txt", "w", encoding="utf-8") as f:
        f.write("\n".join(files) + "\n")
    _log(f"Wrote file list to {output_prefix}_filelist.txt ({len(files)} files)")


def write_instructions(output_prefix):
    instructions = INSTRUCTIONS_TEMPLATE.format(output_prefix=output_prefix)
    with open(f"{output_prefix}_instructions.txt", "w", encoding="utf-8") as f:
        f.write(instructions)
    _log(f"Wrote instructions to {output_prefix}_instructions.txt")

def write_errors(errors, output_prefix):
    with open(f"{output_prefix}_errors.txt", "w", encoding="utf-8") as f:
        f.write("\n".join(errors) + "\n")
    _log(f"Wrote error list to {output_prefix}_errors.txt ({len(errors)} files)")


# ---------- existing-output handling ----------

def _output_paths(output_prefix):
    paths = set(glob.glob(f"{output_prefix}.tar.gz*"))
    for suffix in (".sha256", "_filelist.txt", "_instructions.txt"):
        paths.add(f"{output_prefix}{suffix}")
    return sorted(p for p in paths if os.path.exists(p))


def prepare_outputs(output_prefix, overwrite):
    existing = _output_paths(output_prefix)
    if not existing:
        return
    if not overwrite:
        _log(f"Error: Output files already exist: {', '.join(existing)}")
        _log("Use --overwrite to replace existing files.")
        sys.exit(1)
    for path in existing:
        _log(f"Removing existing output file: {path}")
        os.remove(path)


# ---------- orchestration ----------

def validate_source_directory(source_dir):
    if not os.path.isdir(source_dir):
        _log(f"Error: Source directory '{source_dir}' does not exist.")
        sys.exit(1)


def handle_incremental_backup(source_dir, output_prefix, since, until):
    include_paths = None
    if since is not None or until is not None:
        include_paths = collect_files_in_range(source_dir, since, until)
        if not include_paths:
            range_desc = []
            if since:
                range_desc.append(f"after {since.isoformat()}")
            if until:
                range_desc.append(f"before {until.isoformat()}")
            desc = " and ".join(range_desc) if range_desc else "in the specified range"
            _log(f"No files modified or created {desc} were found.")
            sys.exit(0)
        suffix = format_range_suffix(since, until)
        output_prefix = f"{output_prefix}_{suffix}"
        _log(f"Using incremental output prefix: {output_prefix}")

    return output_prefix, include_paths


def compress_and_split(source_dir, output_prefix, chunk_size=DEFAULT_CHUNK_SIZE_MB,
                       overwrite=False, since=None, until=None, workers=0):
    validate_source_directory(source_dir)
    validate_date_range(since, until)

    output_prefix, include_paths = handle_incremental_backup(
        source_dir, output_prefix, since, until,
    )
    prepare_outputs(output_prefix, overwrite)

    chunk_size_bytes = chunk_size * 1024 * 1024
    checksums, files, errors = compress_with_tar(
        source_dir, output_prefix, chunk_size_bytes,
        include_paths=include_paths, workers=workers,
    )

    write_checksums(checksums, output_prefix)
    write_instructions(output_prefix)
    write_file_list(files, output_prefix)
    if len(errors) > 0:
        write_errors(errors, output_prefix)

    _log(f"Done! Created {len(checksums)} parts.")


# ---------- CLI ----------

def main():
    parser = argparse.ArgumentParser(
        description="Compress a directory to a split tar.gz archive with checksums.",
        add_help=True,
        epilog=EXAMPLES_HELP,
        formatter_class=argparse.RawDescriptionHelpFormatter,
    )
    parser.add_argument("source_dir", help="Source directory to compress")
    parser.add_argument("output_prefix", help="Output prefix for part files")
    parser.add_argument(
        "-s", "--chunk-size", type=int, default=DEFAULT_CHUNK_SIZE_MB,
        help=f"Volume size in MB (default: {DEFAULT_CHUNK_SIZE_MB} MB)",
    )
    parser.add_argument(
        "--since", dest="since", type=parse_datetime,
        help="Only include files whose modification, change, or creation time is "
             "after this datetime (YYYY-MM-DD or YYYY-MM-DDTHH:MM:SS)",
    )
    parser.add_argument(
        "--until", dest="until", type=parse_datetime,
        help="Only include files whose modification, change, or creation time is "
             "before this datetime (YYYY-MM-DD or YYYY-MM-DDTHH:MM:SS)",
    )
    parser.add_argument(
        "-o", "--overwrite", action="store_true",
        help="Overwrite existing output files",
    )
    parser.add_argument(
        "--workers", type=int, default=0,
        help="Prefetch workers for cloud-stored files (e.g. OneDrive). "
             "Default 0 = disabled. Try 4 for OneDrive on a fast connection.",
    )

    args = parser.parse_args()

    compress_and_split(
        args.source_dir, args.output_prefix, args.chunk_size,
        args.overwrite, args.since, args.until, args.workers,
    )


if __name__ == "__main__":
    main()
