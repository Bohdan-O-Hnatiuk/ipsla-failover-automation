"""
Script 4: Legacy Device Compliance Checker
The core of the GAP closure concept - automated verification
of security and operational policies on legacy devices
that have NO native compliance tools or APIs.
"""

from netmiko import ConnectHandler
from colorama import Fore, Style, init
from datetime import datetime
import json
import os
from credentials import IOS_USERNAME, IOS_PASSWORD, IOS_SECRET

init(autoreset=True)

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

# Compliance policy definition
# These rules replace the need for expensive NMS systems
COMPLIANCE_POLICY = {
    "ssh_v2_required": {
        "description": "SSH version 2 must be enabled",
        "command": "show running-config | include ip ssh version",
        "expected_contains": "ip ssh version 2",
        "severity": "CRITICAL"
    },
    "telnet_disabled": {
        "description": "Telnet must NOT be the only transport",
        "command": "show running-config | include transport input",
        "expected_not_contains": "transport input telnet",
        "severity": "HIGH"
    },
    "ospf_running": {
        "description": "OSPF routing protocol must be active",
        "command": "show ip ospf",
        "expected_contains": "Routing Process",
        "severity": "HIGH"
    },
    "password_encryption": {
        "description": "Service password-encryption must be on",
        "command": "show running-config | include service password",
        "expected_contains": "service password-encryption",
        "severity": "CRITICAL"
    },
    "ntp_configured": {
        "description": "NTP server must be configured",
        "command": "show running-config | include ntp server",
        "expected_contains": "ntp server",
        "severity": "MEDIUM"
    },
    "logging_configured": {
        "description": "Logging must be configured",
        "command": "show running-config | include logging host",
        "expected_contains": "logging host",
        "severity": "MEDIUM"
    },
    "interfaces_have_description": {
        "description": "Main interfaces must have descriptions",
        "command": "show running-config | include description",
        "expected_contains": "description",
        "severity": "LOW"
    }
}


def check_single_rule(conn, rule_name: str, rule: dict) -> dict:
    """Execute a single compliance check on connected device."""
    check_result = {
        "rule": rule_name,
        "description": rule["description"],
        "severity": rule["severity"],
        "status": "UNKNOWN",
        "actual_output": ""
    }

    try:
        output = conn.send_command(rule["command"])
        check_result["actual_output"] = output.strip()

        if "expected_contains" in rule:
            if rule["expected_contains"].lower() in output.lower():
                check_result["status"] = "PASS"
            else:
                check_result["status"] = "FAIL"

        elif "expected_not_contains" in rule:
            if rule["expected_not_contains"].lower() not in output.lower():
                check_result["status"] = "PASS"
            else:
                check_result["status"] = "FAIL"

    except Exception as e:
        check_result["status"] = "ERROR"
        check_result["actual_output"] = str(e)

    return check_result


def run_compliance_check(device: dict) -> dict:
    """Run full compliance policy against one legacy device."""
    device_result = {
        "hostname": device["hostname"],
        "host": device["host"],
        "timestamp": datetime.now().isoformat(),
        "checks": [],
        "summary": {
            "total": 0,
            "passed": 0,
            "failed": 0,
            "errors": 0,
            "compliance_score": 0.0
        },
        "connection_status": "SUCCESS"
    }

    try:
        print(f"\n  [*] Running compliance check on "
              f"{device['hostname']} ({device['host']})")

        conn = ConnectHandler(
            device_type=device["device_type"],
            host=device["host"],
            username=device["username"],
            password=device["password"],
            secret=device["secret"],
            timeout=30
        )
        conn.enable()

        for rule_name, rule in COMPLIANCE_POLICY.items():
            result = check_single_rule(conn, rule_name, rule)
            device_result["checks"].append(result)
            status_char = "PASS" if result["status"] == "PASS" else "FAIL"
            print(f"      [{status_char}] {rule['description']}")

        conn.disconnect()

    except Exception as e:
        device_result["connection_status"] = "FAILED"
        device_result["error"] = str(e)
        print(f"  [-] Connection failed: {e}")
        return device_result

    # Calculate summary
    total = len(device_result["checks"])
    passed = sum(1 for c in device_result["checks"]
                 if c["status"] == "PASS")
    failed = sum(1 for c in device_result["checks"]
                 if c["status"] == "FAIL")
    errors = total - passed - failed

    score = round((passed / total * 100), 1) if total > 0 else 0.0

    device_result["summary"] = {
        "total": total,
        "passed": passed,
        "failed": failed,
        "errors": errors,
        "compliance_score": score
    }

    return device_result


def print_compliance_report(all_results: list):
    """Print detailed compliance report with color coding."""
    print("\n" + "=" * 70)
    print("  COMPLIANCE CHECK REPORT - LEGACY DEVICES")
    print(f"  Generated: {datetime.now().strftime('%Y-%m-%d %H:%M:%S')}")
    print("=" * 70)

    for device_result in all_results:
        hostname = device_result["hostname"]
        summary = device_result["summary"]

        score = summary.get("compliance_score", 0)
        if score >= 80:
            score_color = Fore.GREEN
        elif score >= 50:
            score_color = Fore.YELLOW
        else:
            score_color = Fore.RED

        print(f"\n  Device: {hostname} ({device_result['host']})")
        print(f"  Compliance Score: "
              f"{score_color}{score}%{Style.RESET_ALL}")
        print(f"  Checks: {summary['total']} total | "
              f"{Fore.GREEN}{summary['passed']} PASS{Style.RESET_ALL} | "
              f"{Fore.RED}{summary['failed']} FAIL{Style.RESET_ALL}\n")

        # Show failures by severity
        failures = [c for c in device_result["checks"]
                    if c["status"] == "FAIL"]

        if failures:
            print(f"  {Fore.RED}FAILED CHECKS:{Style.RESET_ALL}")
            for check in failures:
                severity = check["severity"]
                if severity == "CRITICAL":
                    sev_color = Fore.RED
                elif severity == "HIGH":
                    sev_color = Fore.YELLOW
                else:
                    sev_color = Fore.CYAN

                print(f"    [{sev_color}{severity}{Style.RESET_ALL}] "
                      f"{check['description']}")
        else:
            print(f"  {Fore.GREEN}All checks passed!{Style.RESET_ALL}")

        print("  " + "-" * 65)

    # Overall summary
    all_scores = [r["summary"].get("compliance_score", 0)
                  for r in all_results
                  if r["connection_status"] == "SUCCESS"]

    if all_scores:
        avg_score = round(sum(all_scores) / len(all_scores), 1)
        print(f"\n  NETWORK AVERAGE COMPLIANCE SCORE: "
              f"{Fore.CYAN}{avg_score}%{Style.RESET_ALL}")

    print("=" * 70 + "\n")


def save_compliance_report(all_results: list):
    """Save compliance results to JSON for audit trail."""
    os.makedirs("reports", exist_ok=True)
    timestamp = datetime.now().strftime("%Y%m%d_%H%M%S")
    filename = f"reports/compliance_{timestamp}.json"

    with open(filename, "w") as f:
        json.dump(all_results, f, indent=2)

    print(f"  [+] Compliance report saved: {filename}\n")


def main():
    print("\n[*] Legacy Device Compliance Checker")
    print("[*] Closing the automation GAP on legacy hardware")
    print("[*] No NETCONF, no REST API - pure SSH + Python\n")

    all_results = []
    for device in LEGACY_DEVICES:
        result = run_compliance_check(device)
        all_results.append(result)

    print_compliance_report(all_results)
    save_compliance_report(all_results)


if __name__ == "__main__":
    main()
