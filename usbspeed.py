# test USB write and read speed (using file system operations on a mounted USB drive)
import os
import time
import argparse

def test_usb_speed(mount_point="/mnt/usb_test", file_size_mb=256):
    test_file_path = os.path.join(mount_point, "usb_speed_test_file.dat")
    data = os.urandom(1024 * 1024)  # 2 MB of random data

    # Write test
    start_time = time.time()
    with open(test_file_path, "wb") as f:
        for _ in range(file_size_mb):
            f.write(data)
    write_duration = time.time() - start_time
    write_speed = file_size_mb / write_duration  # MB/s

    # Read test
    start_time = time.time()
    with open(test_file_path, "rb") as f:
        while f.read(1024 * 1024):
            pass
    read_duration = time.time() - start_time
    read_speed = file_size_mb / read_duration  # MB/s

    # Clean up
    os.remove(test_file_path)

    return write_speed, read_speed


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description="Test USB write and read speed.")
    parser.add_argument("-m", default="/mnt/usb_test", help="Mount point of the USB drive")
    parser.add_argument("-s", type=int, default=256, help="Size of test file in MB")

    args = parser.parse_args()
    mount_point = args.m
    file_size_mb = args.s

    if not os.path.ismount(mount_point):
        print(f"Error: {mount_point} is not a valid mount point.")
        exit(1)

    write_speed, read_speed = test_usb_speed(mount_point=mount_point, file_size_mb=file_size_mb)
    print(f"USB Write Speed: {write_speed:.2f} MB/s")
    print(f"USB Read Speed: {read_speed:.2f} MB/s")