"""
Script 2: Legacy Device Information Collector
Automates collection of device state - replacing manual
CLI inspection on legacy hardware without any API support.
"""

from netmiko import ConnectHandler
from tabulate import tabulate
from datetime import datetime
import json
import os
from credentials import IOS_USERNAME, IOS_PASSWORD, IOS_SECRET

LEGACY_DEVICES = [
    {
        "device_type": "cisco_ios",
        "host": "192.168.121.129",
        "username": IOS_USERNAME,
        "password": IOS_PASSWORD,
        "secret": IOS_SECRET,
        "hostname": "R1"
    },
    {
        "device_type": "cisco_ios",
        "host": "192.168.121.130",
        "username": IOS_USERNAME,
        "password": IOS_PASSWORD,
        "secret": IOS_SECRET,
        "hostname": "R2"
    }
]

# Commands to run on each legacy device
COLLECTION_COMMANDS = {
    "interfaces": "show ip interface brief",
    "routing_table": "show ip route",
    "ospf_neighbors": "show ip ospf neighbor",
    "version": "show version",
    "cpu_usage": "show processes cpu sorted | head 10",
    "memory_usage": "show processes memory sorted | head 10"
}


def collect_device_data(device: dict) -> dict:
    """Connect to legacy device and collect all required data."""
    collected = {
        "hostname": device["hostname"],
        "host": device["host"],
        "timestamp": datetime.now().isoformat(),
        "data": {},
        "status": "SUCCESS"
    }

    try:
        print(f"  [*] Collecting data from {device['hostname']}...")

        conn = ConnectHandler(
            device_type=device["device_type"],
            host=device["host"],
            username=device["username"],
            password=device["password"],
            secret=device["secret"],
            timeout=30
        )
        conn.enable()

        for cmd_name, command in COLLECTION_COMMANDS.items():
            print(f"      Running: {command}")
            output = conn.send_command(command)
            collected["data"][cmd_name] = output

        conn.disconnect()
        print(f"  [+] {device['hostname']} - collection complete\n")

    except Exception as e:
        collected["status"] = "FAILED"
        collected["error"] = str(e)
        print(f"  [-] {device['hostname']} - FAILED: {e}\n")

    return collected


def parse_interface_status(interface_output: str) -> list:
    """
    Parse 'show ip interface brief' output into structured data.
    This replaces manual reading of CLI output.
    """
    interfaces = []
    lines = interface_output.strip().splitlines()

    for line in lines[1:]:  # skip header line
        parts = line.split()
        if len(parts) >= 6:
            interfaces.append({
                "interface": parts[0],
                "ip_address": parts[1],
                "ok": parts[2],
                "method": parts[3],
                "status": parts[4],
                "protocol": parts[5]
            })

    return interfaces


def save_report(all_data: list):
    """Save collected data to JSON file for further processing."""
    os.makedirs("reports", exist_ok=True)
    timestamp = datetime.now().strftime("%Y%m%d_%H%M%S")
    filename = f"reports/collection_{timestamp}.json"

    with open(filename, "w") as f:
        json.dump(all_data, f, indent=2)

    print(f"\n  [+] Raw data saved to: {filename}")
    return filename


def print_interface_summary(all_data: list):
    """Print formatted interface summary table."""
    print("\n" + "=" * 70)
    print("  INTERFACE STATUS SUMMARY - ALL LEGACY DEVICES")
    print("=" * 70)

    for device_data in all_data:
        if device_data["status"] != "SUCCESS":
            continue

        hostname = device_data["hostname"]
        iface_output = device_data["data"].get("interfaces", "")
        interfaces = parse_interface_status(iface_output)

        print(f"\n  Device: {hostname} ({device_data['host']})")
        print(f"  Collected: {device_data['timestamp']}\n")

        table_data = []
        for iface in interfaces:
            status_mark = "UP" if iface["protocol"] == "up" else "DOWN"
            table_data.append([
                iface["interface"],
                iface["ip_address"],
                status_mark,
                iface["method"]
            ])

        if table_data:
            print(tabulate(
                table_data,
                headers=["Interface", "IP Address", "Protocol", "Method"],
                tablefmt="grid"
            ))

    print("\n" + "=" * 70)


def main():
    print("\n[*] Legacy Device Information Collector")
    print("[*] Replacing manual CLI inspection with automation\n")

    all_collected = []

    for device in LEGACY_DEVICES:
        data = collect_device_data(device)
        all_collected.append(data)

    print_interface_summary(all_collected)
    save_report(all_collected)

    print("\n[+] Collection complete for all legacy devices\n")


if __name__ == "__main__":
    main()
