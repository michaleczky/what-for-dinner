#!/usr/bin/env python3

import datetime
import glob
import io
import os
import tarfile
import hashlib
import argparse
import sys

DEFAULT_CHUNK_SIZE_MB = 2 * 1024  # 2GB in MB

INSTRUCTIONS_TEMPLATE_TAR = """To extract the split archive:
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


def validate_date_range(since_dt, until_dt):
    if since_dt is not None and until_dt is not None and since_dt >= until_dt:
        print(
            f"Error: --since ({since_dt.isoformat()}) must be before "
            f"--until ({until_dt.isoformat()}).",
            file=sys.stderr,
        )
        sys.exit(1)


def sha256_file(path, block_size=1024 * 1024):
    h = hashlib.sha256()
    with open(path, 'rb') as f:
        for block in iter(lambda: f.read(block_size), b''):
            h.update(block)
    return h.hexdigest()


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
        print(f"Starting part {self.part_num}", file=sys.stderr)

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
            print(f"Closed last part, total parts: {self.part_num}", file=sys.stderr)
            self._closed = True


def compress_with_tar(source_dir, output_prefix, chunk_size_bytes, include_paths=None):
    source_dir = os.path.abspath(source_dir)

    if include_paths is None:
        include_paths = []
        for root, _, filenames in os.walk(source_dir):
            for filename in filenames:
                include_paths.append(os.path.join(root, filename))
        include_paths.sort()

    total_files = len(include_paths)
    print(f"Creating split tar.gz archive of {source_dir} with {total_files} files...", file=sys.stderr)

    split_writer = SplitWriter(output_prefix, chunk_size_bytes)

    try:
        with tarfile.open(fileobj=split_writer, mode='w:gz') as tar:
            for i, file_path in enumerate(include_paths):
                rel_path = os.path.relpath(file_path, os.path.dirname(source_dir))
                tar.add(file_path, arcname=rel_path)
                percent = (i + 1) / total_files * 100
                print(f"Progress: {i+1}/{total_files} files ({percent:.1f}%)", file=sys.stderr)
    finally:
        split_writer.close()

    parts = split_writer.parts

    checksums = []
    for part in parts:
        checksums.append(f"{sha256_file(part)}  {part}")
        size_mb = os.path.getsize(part) / (1024 * 1024)
        print(f"Created {part} ({size_mb:.0f}MB)", file=sys.stderr)

    return checksums, include_paths



def write_checksums(checksums, output_prefix):
    with open(f"{output_prefix}.sha256", "w") as f:
        f.write("\n".join(checksums) + "\n")
    print(f"Wrote checksums to {output_prefix}.sha256", file=sys.stderr)

def write_file_list(files, output_prefix):
    with open(f"{output_prefix}_filelist.txt", "w") as f:
        f.write("\n".join(files) + "\n")
    print(f"Wrote file list to {output_prefix}_filelist.txt ({len(files)} files)", file=sys.stderr)

def write_instructions(output_prefix):
    instructions = INSTRUCTIONS_TEMPLATE_TAR.format(output_prefix=output_prefix)
    with open(f"{output_prefix}_instructions.txt", "w") as f:
        f.write(instructions)
    print(f"Wrote instructions to {output_prefix}_instructions.txt", file=sys.stderr)

def remove_existing_outputs(output_prefix):
    existing = glob.glob(f"{output_prefix}.tar.gz*")
    existing += [
        f"{output_prefix}.sha256",
        f"{output_prefix}_filelist.txt",
        f"{output_prefix}_instructions.txt"
    ]
    for path in sorted(set(existing)):
        if os.path.exists(path):
            print(f"Removing existing output file: {path}", file=sys.stderr)
            os.remove(path)


def validate_source_directory(source_dir):
    """Validate that source directory exists."""
    if not os.path.isdir(source_dir):
        print(f"Error: Source directory '{source_dir}' does not exist.", file=sys.stderr)
        sys.exit(1)


def handle_incremental_backup(source_dir, output_prefix, since, until):
    """Handle incremental backup logic and return updated prefix and include paths.
    
    Returns:
        tuple: (updated_output_prefix, include_paths)
    """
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
            print(f"No files modified or created {desc} were found.", file=sys.stderr)
            sys.exit(0)
        suffix = format_range_suffix(since, until)
        output_prefix = f"{output_prefix}_{suffix}"
        print(f"Using incremental output prefix: {output_prefix}", file=sys.stderr)
    
    return output_prefix, include_paths


def check_existing_outputs(output_prefix, overwrite):
    """Check for existing output files and handle overwrite logic."""
    existing_files = [path for path in glob.glob(f"{output_prefix}.tar.gz*") if os.path.exists(path)]
    existing_files += [f"{output_prefix}.sha256", f"{output_prefix}_filelist.txt", f"{output_prefix}_instructions.txt"]
    existing_files = [path for path in existing_files if os.path.exists(path)]

    if existing_files and not overwrite:
        print(f"Error: Output files already exist: {', '.join(sorted(existing_files))}", file=sys.stderr)
        print("Use --overwrite to replace existing files.", file=sys.stderr)
        sys.exit(1)

    if overwrite and existing_files:
        remove_existing_outputs(output_prefix)


def compress_and_split(source_dir, output_prefix, chunk_size=DEFAULT_CHUNK_SIZE_MB, overwrite=False, since=None, until=None):
    validate_source_directory(source_dir)
    validate_date_range(since, until)

    output_prefix, include_paths = handle_incremental_backup(source_dir, output_prefix, since, until)
    check_existing_outputs(output_prefix, overwrite)

    chunk_size_bytes = chunk_size * 1024 * 1024
    checksums, files = compress_with_tar(source_dir, output_prefix, chunk_size_bytes, include_paths=include_paths)

    write_checksums(checksums, output_prefix)
    write_instructions(output_prefix)
    write_file_list(files, output_prefix)
    
    print(f"Done! Created {len(checksums)} parts.", file=sys.stderr)

if __name__ == "__main__":
    parser = argparse.ArgumentParser(
        description="Compress a directory to a split tar.gz archive with checksums.",
        add_help=True,
        epilog=EXAMPLES_HELP,
        formatter_class=argparse.RawDescriptionHelpFormatter
    )
    parser.add_argument("source_dir", help="Source directory to compress")
    parser.add_argument("output_prefix", help="Output prefix for part files")
    parser.add_argument("-s", "--chunk-size", type=int, default=DEFAULT_CHUNK_SIZE_MB, help=f"Volume size in MB (default: {DEFAULT_CHUNK_SIZE_MB} MB)")
    parser.add_argument("--since", dest="since", type=parse_datetime,
                        help="Only include files whose modification, change, or creation time is after this datetime (YYYY-MM-DD or YYYY-MM-DDTHH:MM:SS)")
    parser.add_argument("--until", dest="until", type=parse_datetime,
                        help="Only include files whose modification, change, or creation time is before this datetime (YYYY-MM-DD or YYYY-MM-DDTHH:MM:SS)")
    parser.add_argument("-o", "--overwrite", action="store_true", help="Overwrite existing output files")
    
    args = parser.parse_args()
    
    compress_and_split(args.source_dir, args.output_prefix, args.chunk_size, args.overwrite, args.since, args.until)