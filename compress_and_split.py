#!/usr/bin/env python3

import os
import tarfile
import hashlib
import argparse
import io
import sys

DEFAULT_CHUNK_SIZE_MB = 2 * 1024  # 2GB in MB

INSTRUCTIONS_TEMPLATE = """To join and decompress the files:
1. Verify checksums:
   sha256sum -c {output_prefix}.sha256
2. Join the parts:
   Linux/macOS:
     cat {output_prefix}.part* > {output_prefix}.tar.gz
   Windows (PowerShell):
     cmd /c "type {output_prefix}.part* > {output_prefix}.tar.gz"
3. Extract:
   tar -xzf {output_prefix}.tar.gz
"""

EXAMPLES_HELP = """
Examples:
  # Compress with default 2GB chunks
  %(prog)s /path/to/dir backup_prefix
  
  # Compress with 1GB chunks
  %(prog)s /path/to/dir backup_prefix --chunk-size 1024
  
  # Compress with verbose output
  %(prog)s /path/to/dir backup_prefix -v
  
  # Overwrite existing backup files
  %(prog)s /path/to/dir backup_prefix --overwrite
"""

def compress_split_checksum(source_dir, output_prefix, chunk_size_bytes, verbose):
    checksums = []
    part_num = 1
    file_list = []
    
    if verbose:
        print(f"Creating tar.gz archive of {source_dir}...", file=sys.stderr)
    
    buffer = io.BytesIO()
    
    with tarfile.open(fileobj=buffer, mode='w|gz') as tar:
        tar.add(source_dir, arcname=os.path.basename(source_dir))
        for member in tar.getmembers():
            if member.isfile():
                file_list.append(member.name)
    
    if verbose:
        print(f"Archive created. Total files: {len(file_list)}", file=sys.stderr)
        print(f"Splitting into {chunk_size_bytes / (1024*1024):.0f}MB chunks...", file=sys.stderr)
    
    buffer.seek(0)
    remaining = buffer.getvalue()
    
    while remaining:
        chunk = remaining[:chunk_size_bytes]
        remaining = remaining[chunk_size_bytes:]
        
        part_filename = f"{output_prefix}.part{part_num:03d}"
        with open(part_filename, "wb") as f:
            f.write(chunk)
        
        checksums.append(f"{hashlib.sha256(chunk).hexdigest()}  {part_filename}")
        
        if verbose:
            print(f"Created {part_filename} ({len(chunk) / (1024*1024):.0f}MB)", file=sys.stderr)
        
        part_num += 1
    
    return checksums, file_list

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
    instructions = INSTRUCTIONS_TEMPLATE.format(output_prefix=output_prefix)
    with open(f"{output_prefix}_instructions.txt", "w") as f:
        f.write(instructions)
    if verbose:
        print(f"Wrote instructions to {output_prefix}_instructions.txt", file=sys.stderr)

def compress_and_split(source_dir, output_prefix, chunk_size=DEFAULT_CHUNK_SIZE_MB, verbose=False, overwrite=False):
    if not os.path.isdir(source_dir):
        print(f"Error: Source directory '{source_dir}' does not exist.", file=sys.stderr)
        sys.exit(1)
    
    # Check if output files already exist
    if not overwrite:
        existing_files = [f for f in [
            f"{output_prefix}.part001",
            f"{output_prefix}.sha256",
            f"{output_prefix}_filelist.txt",
            f"{output_prefix}_instructions.txt"
        ] if os.path.exists(f)]
        
        if existing_files:
            print(f"Error: Output files already exist: {', '.join(existing_files)}", file=sys.stderr)
            print("Use --overwrite to replace existing files.", file=sys.stderr)
            sys.exit(1)
    
    chunk_size_bytes = chunk_size * 1024 * 1024
    checksums, files = compress_split_checksum(source_dir, output_prefix, chunk_size_bytes, verbose)
    write_checksums(checksums, output_prefix, verbose)
    write_instructions(output_prefix, verbose)
    write_file_list(files, output_prefix, verbose)
    
    if verbose:
        print(f"Done! Created {len(checksums)} parts.", file=sys.stderr)

if __name__ == "__main__":
    parser = argparse.ArgumentParser(
        description="Compress a directory to tar.gz and split into parts with checksums.",
        add_help=True,
        epilog=EXAMPLES_HELP,
        formatter_class=argparse.RawDescriptionHelpFormatter
    )
    parser.add_argument("source_dir", help="Source directory to compress")
    parser.add_argument("output_prefix", help="Output prefix for part files")
    parser.add_argument("--chunk-size", type=int, default=DEFAULT_CHUNK_SIZE_MB, help=f"Chunk size in MB (default: {DEFAULT_CHUNK_SIZE_MB} MB)")
    parser.add_argument("-v", "--verbose", action="store_true", help="Enable verbose output")
    parser.add_argument("--overwrite", action="store_true", help="Overwrite existing output files")
    
    args = parser.parse_args()
    
    compress_and_split(args.source_dir, args.output_prefix, args.chunk_size, args.verbose, args.overwrite)