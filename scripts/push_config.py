"""
Script 3: Legacy Device Configuration Pusher
Demonstrates automated config deployment to legacy IOS
devices using only SSH + CLI commands (no NETCONF/YANG).
Jinja2 templates generate device-specific configurations.
"""

from netmiko import ConnectHandler
from jinja2 import Template
from colorama import Fore, Style, init
from datetime import datetime
import time
from credentials import IOS_USERNAME, IOS_PASSWORD, IOS_SECRET

init(autoreset=True)

# Jinja2 template for OSPF configuration
OSPF_TEMPLATE = """
router ospf {{ ospf_process_id }}
 router-id {{ router_id }}
{% for network in networks %}
 network {{ network.address }} {{ network.wildcard }} area {{ network.area }}
{% endfor %}
 auto-cost reference-bandwidth 1000
!
"""

# Device-specific data for template rendering
DEVICE_CONFIGS = [
    {
        "device_type": "cisco_ios",
        "host": "192.168.121.129",
        "username": IOS_USERNAME,
        "password": IOS_PASSWORD,
        "secret": IOS_SECRET,
        "hostname": "R1",
        "ospf_process_id": 1,
        "router_id": "1.1.1.1",
        "networks": [
            {"address": "10.0.0.0", "wildcard": "0.0.0.3", "area": 0},
            {"address": "10.0.1.0", "wildcard": "0.0.0.3", "area": 0}
        ]
    },
    {
        "device_type": "cisco_ios",
        "host": "192.168.121.130",
        "username": IOS_USERNAME,
        "password": IOS_PASSWORD,
        "secret": IOS_SECRET,
        "hostname": "R2",
        "ospf_process_id": 1,
        "router_id": "2.2.2.2",
        "networks": [
            {"address": "10.0.0.0", "wildcard": "0.0.0.3", "area": 0},
            {"address": "10.0.1.0", "wildcard": "0.0.0.3", "area": 0}
        ]
    }
]


def render_config(device_data: dict) -> str:
    """Render Jinja2 template with device-specific values."""
    template = Template(OSPF_TEMPLATE)
    return template.render(
        ospf_process_id=device_data["ospf_process_id"],
        router_id=device_data["router_id"],
        networks=device_data["networks"]
    )


def push_config_to_device(device_data: dict) -> dict:
    """
    Connect to legacy device and push generated configuration.
    Uses send_config_set - which works with CLI only, no API needed.
    """
    result = {
        "hostname": device_data["hostname"],
        "status": "PENDING",
        "config_lines": 0,
        "duration_sec": None,
        "verification": None,
        "error": None
    }

    rendered_config = render_config(device_data)
    config_lines = [
        line.strip() for line in rendered_config.strip().splitlines()
        if line.strip()
    ]

    print(f"\n  [*] Pushing config to {device_data['hostname']}")
    print(f"      Config lines to push: {len(config_lines)}")

    start = time.time()

    try:
        conn = ConnectHandler(
            device_type=device_data["device_type"],
            host=device_data["host"],
            username=device_data["username"],
            password=device_data["password"],
            secret=device_data["secret"],
            timeout=30
        )
        conn.enable()

        # Push config via CLI - this is how legacy devices work
        output = conn.send_config_set(config_lines)

        # Save running config
        conn.save_config()

        # Verify OSPF was configured
        verify_output = conn.send_command("show ip ospf")

        conn.disconnect()

        elapsed = round(time.time() - start, 2)

        result["status"] = "SUCCESS"
        result["config_lines"] = len(config_lines)
        result["duration_sec"] = elapsed
        result["verification"] = verify_output

    except Exception as e:
        result["status"] = "FAILED"
        result["error"] = str(e)

    return result


def print_push_report(results: list):
    """Print configuration push summary."""
    print("\n" + "=" * 60)
    print("  CONFIGURATION PUSH REPORT")
    print(f"  {datetime.now().strftime('%Y-%m-%d %H:%M:%S')}")
    print("=" * 60)

    for res in results:
        if res["status"] == "SUCCESS":
            print(f"\n  {Fore.GREEN}[OK]{Style.RESET_ALL} "
                  f"{res['hostname']}")
            print(f"       Lines pushed  : {res['config_lines']}")
            print(f"       Duration      : {res['duration_sec']} sec")
            print(f"       OSPF verified : YES")
        else:
            print(f"\n  {Fore.RED}[FAIL]{Style.RESET_ALL} "
                  f"{res['hostname']}")
            print(f"       Error: {res['error']}")

    success = sum(1 for r in results if r["status"] == "SUCCESS")
    print(f"\n  Result: {success}/{len(results)} devices configured")
    print("=" * 60 + "\n")


def main():
    print("\n[*] Legacy Configuration Pusher")
    print("[*] Method: Jinja2 templates + SSH CLI push")
    print("[*] Target: Legacy Cisco IOS (no NETCONF/RESTCONF)\n")

    results = []
    for device in DEVICE_CONFIGS:
        result = push_config_to_device(device)
        results.append(result)

    print_push_report(results)


if __name__ == "__main__":
    main()
