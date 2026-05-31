#!/usr/bin/env python3
"""Verify tar.gz archive parts by extracting to /dev/null and checking contents."""

import sys
import glob
import tarfile
import subprocess
import os

def verify_archive_to_devnull(prefix):
    """Extract archive to /dev/null and list contents."""
    parts = sorted(glob.glob(f"{prefix}.tar.gz.*"))
    
    if not parts:
        print(f"Error: No archive parts found matching {prefix}.tar.gz.*")
        return False
    
    print(f"Found {len(parts)} parts:")
    for part in parts:
        print(f"  {part}")
    
    print("\n--- Extracting to /dev/null and checking contents ---\n")
    
    try:
        # Concatenate parts and pipe to tar for extraction to /dev/null
        # while also listing contents
        cat_cmd = f"cat {' '.join(parts)}"
        
        # First, list contents
        print("Archive contents:")
        result = subprocess.run(
            f"{cat_cmd} | tar -tzf -",
            shell=True,
            capture_output=True,
            text=True
        )
        
        if result.returncode != 0:
            print(f"Error listing contents: {result.stderr}")
            return False
        
        contents = result.stdout.strip().split('\n')
        for item in contents:
            if item:
                print(f"  {item}")
        
        # Now extract to /dev/null
        print(f"\nExtracting {len(contents)} items to /dev/null...")
        result = subprocess.run(
            f"{cat_cmd} | tar -xzf - -O > /dev/null",
            shell=True,
            capture_output=True,
            text=True
        )
        
        if result.returncode != 0:
            print(f"Error extracting: {result.stderr}")
            return False
        
        print("✓ Archive successfully extracted to /dev/null (verified)")
        print(f"✓ All {len(contents)} items are readable")
        return True
        
    except Exception as e:
        print(f"Error: {e}")
        return False

if __name__ == "__main__":
    if len(sys.argv) != 2:
        print("Usage: python verify_archive.py <archive_prefix>")
        print("Example: python verify_archive.py backup")
        sys.exit(1)
    
    prefix = sys.argv[1]
    success = verify_archive_to_devnull(prefix)
    sys.exit(0 if success else 1)
