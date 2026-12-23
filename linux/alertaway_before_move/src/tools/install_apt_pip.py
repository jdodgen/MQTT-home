# MIT licence copyright 2026 Jim Dodgen
# rrun this from the directory you want the alertaway python files to live
#!/usr/bin/env python3
import os
import pwd
import subprocess
import sys

APT_PACKAGES = [
    "python3-pip",
    "mosquitto",
    "mosquitto-clients",
    "curl",
    "git",
    "make",
    "g++",
    "gcc",
    "libsystemd-dev",
]

PIP_PACKAGES = [
    "aiohttp",
    "aiohttp_jinja2",
    "aiosqlite",
    "paho-mqtt",
    "suntime",
    "timezonefinder",
    "aiomqtt",
    "pillow",
    "fauxmo",
    "zonefinder",
]

Z2M_DIR = "/opt/zigbee2mqtt"
Z2M_SERVICE_FILE = "/etc/systemd/system/zigbee2mqtt.service"


def run_cmd(cmd: list[str] | str, cwd: str | None = None, shell: bool = False) -> None:
    display = cmd if isinstance(cmd, str) else " ".join(cmd)
    print(f"\n>>> Running: {display}")
    try:
        subprocess.run(cmd, cwd=cwd, shell=shell, check=True)
    except subprocess.CalledProcessError as e:
        print(f"ERROR: Command failed with exit code {e.returncode}: {display}", file=sys.stderr)
        sys.exit(e.returncode)
    except FileNotFoundError as e:
        print(f"ERROR: Executable not found: {e}", file=sys.stderr)
        sys.exit(1)


def get_target_user() -> str:
    """Gets the non-root user even if the script was invoked with sudo."""
    sudo_user = os.environ.get("SUDO_USER")
    if sudo_user:
        return sudo_user
    return pwd.getpwuid(os.getuid()).pw_name


def install_zigbee2mqtt(sudo_prefix: list[str], target_user: str) -> None:
    print("\n=== Installing Node.js 22 LTS & Zigbee2MQTT ===")

    # 1. Add NodeSource Node.js 22.x repository and install nodejs
    node_setup = "curl -fsSL https://nodesource.com | sudo -E bash -" if sudo_prefix else "curl -fsSL https://nodesource.com | bash -"
    run_cmd(node_setup, shell=True)
    run_cmd([*sudo_prefix, "apt-get", "install", "-y", "nodejs"])

    # 2. Enable corepack (or install pnpm) so pnpm matches package.json
    run_cmd([*sudo_prefix, "npm", "install", "-g", "pnpm"])

    # 3. Create /opt/zigbee2mqtt and clone repository
    if not os.path.exists(Z2M_DIR):
        run_cmd([*sudo_prefix, "mkdir", "-p", Z2M_DIR])
        run_cmd([*sudo_prefix, "chown", "-R", f"{target_user}:{target_user}", Z2M_DIR])
        run_cmd(
            ["git", "clone", "--depth", "1", "https://github.com/Koenkk/zigbee2mqtt.git", Z2M_DIR]
        )
    else:
        print(f"{Z2M_DIR} already exists; pulling latest changes...")
        run_cmd([*sudo_prefix, "chown", "-R", f"{target_user}:{target_user}", Z2M_DIR])
        run_cmd(["git", "pull"], cwd=Z2M_DIR)

    # 4. Install dependencies and build Zigbee2MQTT
    run_cmd(["pnpm", "install", "--frozen-lockfile"], cwd=Z2M_DIR)
    run_cmd(["pnpm", "run", "build"], cwd=Z2M_DIR)

    # 5. Add user to dialout group for USB Zigbee coordinator access (/dev/ttyUSB0 or /dev/ttyACM0)
    run_cmd([*sudo_prefix, "usermod", "-aG", "dialout", target_user])

    # 6. Create systemd service unit
    service_content = f"""[Unit]
Description=zigbee2mqtt
After=network.target mosquitto.service

[Service]
Environment=NODE_ENV=production
Type=notify
ExecStart=/usr/bin/pnpm start
WorkingDirectory={Z2M_DIR}
StandardOutput=inherit
StandardError=inherit
WatchdogSec=10s
Restart=always
RestartSec=10s
User={target_user}

[Install]
WantedBy=multi-user.target
"""
    tmp_service = "/tmp/zigbee2mqtt.service"
    with open(tmp_service, "w", encoding="utf-8") as f:
        f.write(service_content)

    run_cmd([*sudo_prefix, "mv", tmp_service, Z2M_SERVICE_FILE])
    run_cmd([*sudo_prefix, "systemctl", "daemon-reload"])
    run_cmd([*sudo_prefix, "systemctl", "enable", "mosquitto"])
    run_cmd([*sudo_prefix, "systemctl", "start", "mosquitto"])
    run_cmd([*sudo_prefix, "systemctl", "enable", "zigbee2mqtt"])


def main() -> None:
    if sys.platform != "linux":
        print("This install script is intended for Linux (Debian/Ubuntu).", file=sys.stderr)
        sys.exit(1)

    sudo_prefix = [] if os.geteuid() == 0 else ["sudo"]
    target_user = get_target_user()

    # 1. Update apt and install system packages
    run_cmd([*sudo_prefix, "apt-get", "update"])
    for pkg in APT_PACKAGES:
        run_cmd([*sudo_prefix, "apt-get", "install", "-y", pkg])

    # 2. Install Python packages
    for pkg in PIP_PACKAGES:
        run_cmd([sys.executable, "-m", "pip", "install", pkg, "--break-system-packages"])

    # 3. Install Zigbee2MQTT
    install_zigbee2mqtt(sudo_prefix, target_user)

    print("\n=== Installation Complete ===")
    print(f"1. User '{target_user}' was added to 'dialout' (log out and back in for USB permissions).")
    print(f"2. Run Zigbee2MQTT once manually to complete onboarding at http://localhost:8080 :")
    print(f"   cd {Z2M_DIR} && pnpm start")
    print("3. Once configured, start the background service with:")
    print("   sudo systemctl start zigbee2mqtt")


if __name__ == "__main__":
    main()

notes = '''
cd /home/jim/MQTT-home/linux/alertaway/src
ubuntu inside w11 pull in test db
cp /mnt/c/Users/jim/Dropbox/wip/alertaway/devices.db .
'''






