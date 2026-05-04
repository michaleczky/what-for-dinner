#!/usr/bin/env python3

import datetime
import glob
import os
import shutil
import subprocess
import hashlib
import argparse
import sys

DEFAULT_CHUNK_SIZE_MB = 2 * 1024  # 2GB in MB

SEVEN_Z_EXECUTABLE = "7z"

INSTRUCTIONS_TEMPLATE_7Z = """To extract the split archive:
1. Verify checksums:
   sha256sum -c {output_prefix}.sha256
2. Extract from the first volume:
   7z x {output_prefix}.7z.001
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
  
  # Compress with verbose output
  %(prog)s /path/to/dir backup_prefix -v
  
  # Overwrite existing backup files
  %(prog)s /path/to/dir backup_prefix --overwrite
"""

def find_7z_executable():
    return shutil.which(SEVEN_Z_EXECUTABLE)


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
    timestamp = max(stats.st_mtime, stats.st_ctime)
    dt = datetime.datetime.fromtimestamp(timestamp)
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


def build_7z_command(sevenz, output_prefix, source_dir, chunk_size_bytes, include_paths=None):
    """Build the 7z compression command."""
    source_dir = os.path.abspath(source_dir)
    output_archive = f"{output_prefix}.7z"
    chunk_size_mb = chunk_size_bytes // (1024 * 1024)
    
    cwd = os.path.dirname(source_dir)
    archive_name = os.path.basename(source_dir)
    cmd = [sevenz, "a", "-t7z", output_archive, f"-v{chunk_size_mb}m", "-mx=9"]
    if include_paths is None:
        cmd.append(archive_name)
    else:
        rel_paths = [os.path.relpath(path, cwd) for path in include_paths]
        cmd.extend(rel_paths)
    
    return cmd, cwd, output_archive


def calculate_checksums(archive_pattern, verbose=False):
    """Calculate SHA256 checksums for archive parts."""
    parts = sorted(glob.glob(archive_pattern))
    if not parts:
        raise RuntimeError("7z did not create split volumes as expected.")
    
    checksums = []
    for part in parts:
        with open(part, "rb") as f:
            chunk = f.read()
        checksum_str = f"{hashlib.sha256(chunk).hexdigest()}  {part}"
        checksums.append(checksum_str)
        if verbose:
            print(f"Created {part} ({os.path.getsize(part) / (1024*1024):.0f}MB)", file=sys.stderr)
    
    return checksums, parts


def compress_with_7z(source_dir, output_prefix, chunk_size_bytes, verbose, include_paths=None):
    sevenz = find_7z_executable()
    if sevenz is None:
        raise FileNotFoundError("7z executable was not found on PATH.")

    source_dir = os.path.abspath(source_dir)
    output_archive = f"{output_prefix}.7z"

    if verbose:
        print(f"Creating split 7z archive of {source_dir}...", file=sys.stderr)
        chunk_size_mb = chunk_size_bytes // (1024 * 1024)
        print(f"Using {sevenz} with volume size {chunk_size_mb}MB", file=sys.stderr)

    cmd, cwd, output_archive = build_7z_command(sevenz, output_prefix, source_dir, chunk_size_bytes, include_paths)
    subprocess.run(cmd, cwd=cwd, check=True)

    checksums, parts = calculate_checksums(f"{output_archive}.*", verbose)
    file_list = get_7z_member_list(sevenz, parts[0], verbose)
    return checksums, file_list


def get_7z_member_list(sevenz, first_volume, verbose):
    if verbose:
        print(f"Listing archive contents from {first_volume}...", file=sys.stderr)

    output = subprocess.check_output([sevenz, "l", "-slt", first_volume], text=True, stderr=subprocess.DEVNULL)
    file_list = []
    for line in output.splitlines():
        if line.startswith("Path = "):
            file_list.append(line[len("Path = "):])
    return file_list



def write_checksums(checksums, output_prefix, verbose):
    with open(f"{output_prefix}.sha256", "w") as f:
        f.write("\n".join(checksums) + "\n")
    if verbose:
        print(f"Wrote checksums to {output_prefix}.sha256", file=sys.stderr)

def write_file_list(files, output_prefix, verbose):
    with open(f"{output_prefix}_filelist.txt", "w") as f:
        f.write("\n".join(files) + "\n")
    if verbose:
        print(f"Wrote file list to {output_prefix}_filelist.txt ({len(files)} files)", file=sys.stderr)

def write_instructions(output_prefix, verbose):
    instructions = INSTRUCTIONS_TEMPLATE_7Z.format(output_prefix=output_prefix)
    with open(f"{output_prefix}_instructions.txt", "w") as f:
        f.write(instructions)
    if verbose:
        print(f"Wrote instructions to {output_prefix}_instructions.txt", file=sys.stderr)

def remove_existing_outputs(output_prefix, verbose=False):
    existing = glob.glob(f"{output_prefix}.7z*")
    existing += [
        f"{output_prefix}.sha256",
        f"{output_prefix}_filelist.txt",
        f"{output_prefix}_instructions.txt"
    ]
    for path in sorted(set(existing)):
        if os.path.exists(path):
            if verbose:
                print(f"Removing existing output file: {path}", file=sys.stderr)
            os.remove(path)


def validate_source_directory(source_dir):
    """Validate that source directory exists."""
    if not os.path.isdir(source_dir):
        print(f"Error: Source directory '{source_dir}' does not exist.", file=sys.stderr)
        sys.exit(1)


def validate_7z_installed():
    """Validate that 7z is installed."""
    if find_7z_executable() is None:
        print("Error: 7z is not installed or not on PATH.", file=sys.stderr)
        sys.exit(1)


def handle_incremental_backup(source_dir, output_prefix, since, until, verbose):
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
        if verbose:
            print(f"Using incremental output prefix: {output_prefix}", file=sys.stderr)
    
    return output_prefix, include_paths


def check_existing_outputs(output_prefix, overwrite, verbose):
    """Check for existing output files and handle overwrite logic."""
    existing_files = [path for path in glob.glob(f"{output_prefix}.7z*") if os.path.exists(path)]
    existing_files += [f"{output_prefix}.sha256", f"{output_prefix}_filelist.txt", f"{output_prefix}_instructions.txt"]
    existing_files = [path for path in existing_files if os.path.exists(path)]

    if existing_files and not overwrite:
        print(f"Error: Output files already exist: {', '.join(sorted(existing_files))}", file=sys.stderr)
        print("Use --overwrite to replace existing files.", file=sys.stderr)
        sys.exit(1)

    if overwrite and existing_files:
        remove_existing_outputs(output_prefix, verbose)


def compress_and_split(source_dir, output_prefix, chunk_size=DEFAULT_CHUNK_SIZE_MB, verbose=False, overwrite=False, since=None, until=None):
    validate_source_directory(source_dir)
    validate_7z_installed()
    
    output_prefix, include_paths = handle_incremental_backup(source_dir, output_prefix, since, until, verbose)
    check_existing_outputs(output_prefix, overwrite, verbose)

    chunk_size_bytes = chunk_size * 1024 * 1024
    checksums, files = compress_with_7z(source_dir, output_prefix, chunk_size_bytes, verbose, include_paths=include_paths)

    write_checksums(checksums, output_prefix, verbose)
    write_instructions(output_prefix, verbose)
    write_file_list(files, output_prefix, verbose)
    
    if verbose:
        print(f"Done! Created {len(checksums)} parts.", file=sys.stderr)

if __name__ == "__main__":
    parser = argparse.ArgumentParser(
        description="Compress a directory to a split 7z archive with checksums.",
        add_help=True,
        epilog=EXAMPLES_HELP,
        formatter_class=argparse.RawDescriptionHelpFormatter
    )
    parser.add_argument("source_dir", help="Source directory to compress")
    parser.add_argument("output_prefix", help="Output prefix for part files")
    parser.add_argument("-s", "--chunk-size", type=int, default=DEFAULT_CHUNK_SIZE_MB, help=f"Volume size in MB (default: {DEFAULT_CHUNK_SIZE_MB} MB)")
    parser.add_argument("--since", dest="since", type=parse_datetime,
                        help="Only include files modified or created after this datetime (YYYY-MM-DD or YYYY-MM-DDTHH:MM:SS)")
    parser.add_argument("--until", dest="until", type=parse_datetime,
                        help="Only include files modified or created before this datetime (YYYY-MM-DD or YYYY-MM-DDTHH:MM:SS)")
    parser.add_argument("-v", "--verbose", action="store_true", help="Enable verbose output")
    parser.add_argument("-o", "--overwrite", action="store_true", help="Overwrite existing output files")
    
    args = parser.parse_args()
    
    compress_and_split(args.source_dir, args.output_prefix, args.chunk_size, args.verbose, args.overwrite, args.since, args.until)