#!/usr/bin/env python3
import glob
import os
import shutil
import subprocess
import sys

MOUNT_POINT = "/mnt/emmc"
LOG_TARGET = os.path.join(MOUNT_POINT, "var_log")


def run_cmd(cmd, check=True):
    """Run a shell command and return its stdout."""
    result = subprocess.run(
        cmd, stdout=subprocess.PIPE, stderr=subprocess.PIPE, text=True
    )
    if check and result.returncode != 0:
        print(f"Error running {' '.join(cmd)}:\n{result.stderr.strip()}")
        sys.exit(1)
    return result.stdout.strip()


def find_emmc_partition():
    """Find the first partition of an eMMC block device (type == MMC)."""
    for type_path in glob.glob("/sys/block/mmcblk*/device/type"):
        try:
            with open(type_path, "r") as f:
                dev_type = f.read().strip()
            if dev_type == "MMC":
                # Extract device name (e.g., mmcblk0 or mmcblk1)
                dev_name = type_path.split("/")[3]
                dev_path = f"/dev/{dev_name}"
                # Look for partitions like /dev/mmcblk0p1
                partitions = sorted(glob.glob(f"{dev_path}p*"))
                if partitions:
                    return partitions[0]
                return dev_path
        except IOError:
            continue
    return None


def get_uuid(partition):
    """Retrieve the filesystem UUID of the given partition."""
    return run_cmd(["blkid", "-s", "UUID", "-o", "value", partition])


def is_mounted(path):
    """Check if a directory is currently a mount point."""
    return os.path.ismount(path)


def setup_fstab_and_mount(uuid):
    """Add UUID entries to /etc/fstab and mount the eMMC and bind-mounted logs."""
    with open("/etc/fstab", "r") as f:
        fstab_content = f.read()

    emmc_entry = f"UUID={uuid}  {MOUNT_POINT}  ext4  defaults,noatime  0  2\n"
    bind_entry = f"{LOG_TARGET}  /var/log  none  bind  0  0\n"

    updated = False
    if uuid not in fstab_content:
        fstab_content += f"\n# eMMC Storage\n{emmc_entry}"
        updated = True

    if LOG_TARGET not in fstab_content:
        fstab_content += f"# Offload logs from SD card to eMMC\n{bind_entry}"
        updated = True

    if updated:
        shutil.copy("/etc/fstab", "/etc/fstab.bak")
        with open("/etc/fstab", "w") as f:
            f.write(fstab_content)
        print("Updated /etc/fstab (backup saved to /etc/fstab.bak).")

    os.makedirs(MOUNT_POINT, exist_ok=True)
    if not is_mounted(MOUNT_POINT):
        run_cmd(["mount", MOUNT_POINT])
        print(f"Mounted eMMC at {MOUNT_POINT}.")


def migrate_logs():
    """Copy existing logs to eMMC and bind-mount over /var/log."""
    if is_mounted("/var/log"):
        print("/var/log is already mounted. Migration complete.")
        return

    os.makedirs(LOG_TARGET, exist_ok=True)

    print("Stopping logging services...")
    run_cmd(["systemctl", "stop", "rsyslog", "systemd-journald"], check=False)

    print(f"Syncing /var/log to {LOG_TARGET}...")
    # Preserve permissions, ownership, and timestamps
    run_cmd(["rsync", "-aX", "/var/log/", f"{LOG_TARGET}/"])

    print("Mounting eMMC log directory over /var/log...")
    run_cmd(["mount", "--bind", LOG_TARGET, "/var/log"])

    print("Restarting logging services...")
    run_cmd(["systemctl", "start", "systemd-journald", "rsyslog"], check=False)


def main():
    if os.geteuid() != 0:
        print("This script must be run as root (use sudo).")
        sys.exit(1)

    print("Scanning for eMMC module...")
    partition = find_emmc_partition()
    if not partition:
        print("No eMMC module detected. Exiting without changes.")
        sys.exit(0)

    print(f"Found eMMC partition: {partition}")
    uuid = get_uuid(partition)
    if not uuid:
        print(
            f"No filesystem UUID found on {partition}. Format it with ext4 first (e.g., sudo mkfs.ext4 {partition})."
        )
        sys.exit(1)

    setup_fstab_and_mount(uuid)
    migrate_logs()
    print("\nSuccess! All system logs are now writing to the eMMC module.")


if __name__ == "__main__":
    main()
