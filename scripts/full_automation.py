"""
Script 5: Full Legacy Automation Pipeline
Demonstrates the complete GAP closure workflow:
1. Connectivity check
2. Data collection
3. Configuration push
4. Compliance verification
All on legacy IOS devices with ZERO modern API support.
"""

import sys
import time
from datetime import datetime
from colorama import Fore, Style, init

# Import previous modules
from connect_test import test_device_connection, LEGACY_DEVICES
from collect_info import collect_device_data, print_interface_summary
from push_config import push_config_to_device, DEVICE_CONFIGS
from compliance_check import (run_compliance_check,
                              print_compliance_report,
                              save_compliance_report)

init(autoreset=True)


def print_stage_header(stage_num: int, title: str):
    print(f"\n{'=' * 60}")
    print(f"  STAGE {stage_num}: {title}")
    print(f"{'=' * 60}")


def main():
    start_time = time.time()

    print("\n" + "#" * 60)
    print("#  LEGACY NETWORK AUTOMATION PIPELINE")
    print("#  Demonstrating GAP closure without hardware upgrade")
    print(f"#  Started: {datetime.now().strftime('%Y-%m-%d %H:%M:%S')}")
    print("#" * 60)

    # Stage 1: Connectivity
    print_stage_header(1, "CONNECTIVITY CHECK")
    conn_results = []
    for device in LEGACY_DEVICES:
        result = test_device_connection(device)
        conn_results.append(result)
        if result["status"] != "SUCCESS":
            print(f"\n{Fore.RED}[ABORT] Cannot reach "
                  f"{result['hostname']}. Pipeline stopped.{Style.RESET_ALL}")
            sys.exit(1)

    print(f"\n  {Fore.GREEN}All devices reachable. "
          f"Proceeding...{Style.RESET_ALL}")

    # Stage 2: Data Collection
    print_stage_header(2, "DATA COLLECTION")
    all_collected = []
    for device in LEGACY_DEVICES:
        data = collect_device_data(device)
        all_collected.append(data)

    print_interface_summary(all_collected)

    # Stage 3: Configuration Push
    print_stage_header(3, "CONFIGURATION PUSH (OSPF via Jinja2)")
    push_results = []
    for device in DEVICE_CONFIGS:
        result = push_config_to_device(device)
        push_results.append(result)

    success_push = sum(1 for r in push_results
                       if r["status"] == "SUCCESS")
    print(f"\n  Config push: {success_push}/{len(push_results)} OK")

    # Stage 4: Compliance Check
    print_stage_header(4, "COMPLIANCE VERIFICATION")
    compliance_results = []
    for device in LEGACY_DEVICES:
        result = run_compliance_check(device)
        compliance_results.append(result)

    print_compliance_report(compliance_results)
    save_compliance_report(compliance_results)

    # Final Summary
    elapsed = round(time.time() - start_time, 1)
    scores = [r["summary"].get("compliance_score", 0)
              for r in compliance_results]
    avg_score = round(sum(scores) / len(scores), 1) if scores else 0

    print("\n" + "#" * 60)
    print("#  PIPELINE COMPLETE")
    print(f"#  Duration          : {elapsed} seconds")
    print(f"#  Devices processed : {len(LEGACY_DEVICES)}")
    print(f"#  Avg compliance    : {avg_score}%")
    print(f"#  Method used       : SSH + Python (no API needed)")
    print("#  GAP STATUS        : CLOSED")
    print("#" * 60 + "\n")


if __name__ == "__main__":
    main()
