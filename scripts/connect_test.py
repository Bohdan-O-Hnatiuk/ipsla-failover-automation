"""
Script 1: Legacy Device Connectivity Test
Demonstrates that Python can connect to old IOS devices without
any modern API - only SSH/Telnet via Netmiko library.
"""

from netmiko import ConnectHandler
from netmiko.exceptions import NetmikoTimeoutException, \
    AuthenticationException
from colorama import Fore, Style, init
from datetime import datetime
import time
from credentials import IOS_USERNAME, IOS_PASSWORD, IOS_SECRET

init(autoreset=True)

# Legacy device inventory - no REST API, no NETCONF, only SSH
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


def test_device_connection(device: dict) -> dict:
    """
    Attempt SSH connection to a legacy device.
    Returns connection result with timing information.
    """
    result = {
        "hostname": device["hostname"],
        "host": device["host"],
        "status": "FAILED",
        "response_time_ms": None,
        "ios_version": None,
        "error": None
    }

    start_time = time.time()

    try:
        print(f"  Connecting to {device['hostname']} "
              f"({device['host']}) via SSH...")

        connection = ConnectHandler(
            device_type=device["device_type"],
            host=device["host"],
            username=device["username"],
            password=device["password"],
            secret=device["secret"],
            timeout=30
        )

        connection.enable()

        # Get IOS version to confirm it is legacy
        version_output = connection.send_command("show version")

        elapsed_ms = round((time.time() - start_time) * 1000)

        # Parse IOS version from output
        for line in version_output.splitlines():
            if "Cisco IOS Software" in line or \
               "IOS (tm)" in line:
                result["ios_version"] = line.strip()
                break

        result["status"] = "SUCCESS"
        result["response_time_ms"] = elapsed_ms

        connection.disconnect()

    except AuthenticationException:
        result["error"] = "Authentication failed"
    except NetmikoTimeoutException:
        result["error"] = "Connection timeout"
    except Exception as e:
        result["error"] = str(e)

    return result


def print_connection_report(results: list):
    """Print formatted connectivity report."""
    print("\n" + "=" * 60)
    print("  LEGACY DEVICE CONNECTIVITY REPORT")
    print(f"  Generated: {datetime.now().strftime('%Y-%m-%d %H:%M:%S')}")
    print("=" * 60)

    success_count = 0

    for res in results:
        if res["status"] == "SUCCESS":
            success_count += 1
            print(f"\n  {Fore.GREEN}[OK]{Style.RESET_ALL} "
                  f"{res['hostname']} ({res['host']})")
            print(f"       Response time : {res['response_time_ms']} ms")
            print(f"       IOS Version   : {res['ios_version']}")
        else:
            print(f"\n  {Fore.RED}[FAIL]{Style.RESET_ALL} "
                  f"{res['hostname']} ({res['host']})")
            print(f"       Error: {res['error']}")

    print("\n" + "-" * 60)
    print(f"  Total devices : {len(results)}")
    print(f"  Reachable     : {Fore.GREEN}{success_count}{Style.RESET_ALL}")
    print(f"  Unreachable   : "
          f"{Fore.RED}{len(results) - success_count}{Style.RESET_ALL}")
    print("=" * 60 + "\n")


def main():
    print("\n[*] Starting Legacy Device Connectivity Test")
    print("[*] Protocol: SSH (no REST API, no NETCONF)")
    print("[*] Library : Netmiko\n")

    results = []
    for device in LEGACY_DEVICES:
        result = test_device_connection(device)
        results.append(result)

    print_connection_report(results)


if __name__ == "__main__":
    main()
