#!/bin/bash

# Script: compress_and_split_targz.sh
# Description: Compress a directory to .tar.gz, split into 2GB parts with .partXXX extensions, and write join/decompress instructions.
# Usage: ./compress_and_split_targz.sh [OPTIONS] <source_directory> <output_prefix>

# Help function
show_help() {
    echo "Usage: $0 [OPTIONS] <source_directory> <output_prefix>"
    echo "Compress a directory to .tar.gz, split into 2GB parts with .partXXX extensions, and write join/decompress instructions."
    echo ""
    echo "Options:"
    echo "  -h, --help      Show this help message and exit"
    echo "  -s, --size      Split size in GB (default: 2)"
    echo ""
    echo "Arguments:"
    echo "  source_directory  Directory to compress"
    echo "  output_prefix     Prefix for output files (e.g., /path/to/output/mydir)"
    echo ""
    echo "Example:"
    echo "  $0 -s 2 ~/my_project ~/backups/mydir"
}

# Default split size
SPLIT_SIZE="2G"

# Parse options
while [[ "$#" -gt 0 ]]; do
    case $1 in
        -h|--help)
            show_help
            exit 0
            ;;
        -s|--size)
            SPLIT_SIZE="${2}G"
            shift 2
            ;;
        *)
            break
            ;;
    esac
done

# Check arguments
if [[ "$#" -ne 2 ]]; then
    echo "Error: Invalid number of arguments."
    show_help
    exit 1
fi

SOURCE_DIR="$1"
OUTPUT_PREFIX="$2"

# Check if source directory exists
if [[ ! -d "$SOURCE_DIR" ]]; then
    echo "Error: Source directory '$SOURCE_DIR' does not exist."
    exit 1
fi

# Check if output directory exists, create if not
OUTPUT_DIR=$(dirname "$OUTPUT_PREFIX")
if [[ ! -d "$OUTPUT_DIR" ]]; then
    mkdir -p "$OUTPUT_DIR" || { echo "Error: Failed to create output directory '$OUTPUT_DIR'."; exit 1; }
fi

# Compress and split in one step (no intermediate file)
TAR_FILE="${OUTPUT_PREFIX}.tar.gz"
echo "Compressing '$SOURCE_DIR' and splitting into ${SPLIT_SIZE} files..."
tar -czvf - "$SOURCE_DIR" | split -b "$SPLIT_SIZE" -d - "${TAR_FILE}.part"

# Check if split was successful
if [[ ${PIPESTATUS[0]} -ne 0 || ${PIPESTATUS[1]} -ne 0 ]]; then
    echo "Error: Failed to compress or split files."
    exit 1
fi

# Write instructions to a .txt file
INSTRUCTIONS_FILE="${OUTPUT_PREFIX}_join_instructions.txt"
cat > "$INSTRUCTIONS_FILE" << EOF
Instructions to Join and Decompress the Split Files:

1. Join the split files into a single .tar.gz file:
   cat ${TAR_FILE}.part* > ${TAR_FILE}

2. Decompress the joined file:
   tar -xzvf ${TAR_FILE}

3. The original directory will be restored.
EOF

echo "Done!"
echo "Split files are saved as: ${TAR_FILE}.part00, ${TAR_FILE}.part01, etc."
echo "Instructions to join and decompress are in: $INSTRUCTIONS_FILE"
