from netmiko import ConnectHandler
from colorama import Fore, Style, init
import re
import time
from credentials import IOS_USERNAME, IOS_PASSWORD, IOS_SECRET

init(autoreset=True)

R1 = {
    "device_type": "cisco_ios",
    "host": "192.168.121.129",
    "username": IOS_USERNAME,
    "password": IOS_PASSWORD,
    "secret": IOS_SECRET,
}

R2 = {
    "device_type": "cisco_ios",
    "host": "192.168.121.130",
    "username": IOS_USERNAME,
    "password": IOS_PASSWORD,
    "secret": IOS_SECRET,
}

PRIMARY_NEXT_HOP_R1 = "10.0.0.2"
BACKUP_NEXT_HOP_R1  = "10.0.1.2"
PRIMARY_NEXT_HOP_R2 = "10.0.0.1"
BACKUP_NEXT_HOP_R2  = "10.0.1.1"

PC1_NETWORK = "192.168.122.0"
PC1_MASK    = "255.255.255.0"

SLA_ID             = 1
SLA_SOURCE_IFACE   = "GigabitEthernet0/0"
SLA_FREQUENCY      = 5
SLA_TIMEOUT        = 3000
TRACK_DELAY_DOWN   = 5
TRACK_DELAY_UP     = 10

MAX_RTT          = 100
MAX_FAILURES     = 2
CHECK_INTERVAL   = 3
CONFIRM_PINGS    = 3

# ---------- SLA CONFIGURATION & VERIFICATION ----------

def _sla_is_correctly_configured(cfg: str) -> bool:
    return (
        PRIMARY_NEXT_HOP_R1 in cfg
        and SLA_SOURCE_IFACE.lower() in cfg.lower()
        and "forever" in cfg.lower()
        and "active" in cfg.lower()
    )


def configure_sla(conn_r1):
    print(f"{Fore.CYAN}[*] Configuring IP SLA {SLA_ID} on R1...{Style.RESET_ALL}")
    conn_r1.send_config_set([
        f"no ip sla schedule {SLA_ID}",
        f"no ip sla {SLA_ID}",
        f"ip sla {SLA_ID}",
        f" icmp-echo {PRIMARY_NEXT_HOP_R1} source-interface {SLA_SOURCE_IFACE}",
        f" frequency {SLA_FREQUENCY}",
        f" timeout {SLA_TIMEOUT}",
        f"ip sla schedule {SLA_ID} life forever start-time now",
    ])
    wait = SLA_FREQUENCY + 3
    print(f"{Fore.CYAN}[*] Waiting {wait}s for first SLA probe...{Style.RESET_ALL}")
    time.sleep(wait)
    print(f"{Fore.GREEN}[+] IP SLA {SLA_ID} configured and started{Style.RESET_ALL}")


def configure_track(conn_r1):
    print(f"{Fore.CYAN}[*] Configuring Track {SLA_ID}...{Style.RESET_ALL}")
    conn_r1.send_config_set([
        f"track {SLA_ID} ip sla {SLA_ID} reachability",
        f" delay down {TRACK_DELAY_DOWN} up {TRACK_DELAY_UP}",
    ])
    print(f"{Fore.GREEN}[+] Track {SLA_ID} configured{Style.RESET_ALL}")


def verify_and_fix_sla(conn_r1):
    print(f"\n{Fore.CYAN}[*] Verifying IP SLA {SLA_ID} configuration...{Style.RESET_ALL}")

    cfg = conn_r1.send_command(f"show ip sla configuration {SLA_ID}")
    if "not currently configured" in cfg.lower() or "invalid" in cfg.lower():
        print(f"{Fore.YELLOW}[!] IP SLA {SLA_ID} does not exist - creating...{Style.RESET_ALL}")
        configure_sla(conn_r1)
    elif not _sla_is_correctly_configured(cfg):
        issues = []
        if PRIMARY_NEXT_HOP_R1 not in cfg:
            issues.append(f"wrong target (expected {PRIMARY_NEXT_HOP_R1})")
        if SLA_SOURCE_IFACE.lower() not in cfg.lower():
            issues.append(f"wrong source interface (expected {SLA_SOURCE_IFACE})")
        if "forever" not in cfg.lower():
            issues.append("schedule not set to forever")
        if "active" not in cfg.lower():
            issues.append("entry not Active")
        print(f"{Fore.YELLOW}[!] SLA misconfigured: {', '.join(issues)} - reconfiguring...{Style.RESET_ALL}")
        configure_sla(conn_r1)
    else:
        print(f"{Fore.GREEN}[+] IP SLA {SLA_ID} OK "
              f"(target={PRIMARY_NEXT_HOP_R1}, src={SLA_SOURCE_IFACE}){Style.RESET_ALL}")

    track_out = conn_r1.send_command(f"show track {SLA_ID}")
    if f"Track {SLA_ID}" not in track_out:
        print(f"{Fore.YELLOW}[!] Track {SLA_ID} missing - creating...{Style.RESET_ALL}")
        configure_track(conn_r1)
    elif f"ip sla {SLA_ID}" not in track_out.lower():
        print(f"{Fore.YELLOW}[!] Track {SLA_ID} linked to wrong SLA - reconfiguring...{Style.RESET_ALL}")
        conn_r1.send_config_set([f"no track {SLA_ID}"])
        configure_track(conn_r1)
    else:
        print(f"{Fore.GREEN}[+] Track {SLA_ID} OK{Style.RESET_ALL}")

    stats_out = conn_r1.send_command(f"show ip sla statistics {SLA_ID}")
    if "not currently scheduled" in stats_out.lower():
        print(f"{Fore.YELLOW}[!] SLA not scheduled - restarting...{Style.RESET_ALL}")
        conn_r1.send_config_set([
            f"no ip sla schedule {SLA_ID}",
            f"ip sla schedule {SLA_ID} life forever start-time now",
        ])
        time.sleep(SLA_FREQUENCY + 2)

    print(f"{Fore.GREEN}[+] IP SLA verification complete{Style.RESET_ALL}\n")


# ---------- SLA STATISTICS READING ----------

def read_sla_stats(conn_r1) -> dict:
    output = conn_r1.send_command(f"show ip sla statistics {SLA_ID}")

    rtt_match = re.search(r"Latest RTT:\s*(\d+)", output)
    rtt = int(rtt_match.group(1)) if rtt_match else None

    rc_match = re.search(r"Latest operation return code:\s*(\S+)", output, re.IGNORECASE)
    return_code = rc_match.group(1) if rc_match else "Unknown"
    is_ok = return_code.lower() == "ok"

    succ_match = re.search(r"Number of successes:\s*(\d+)", output)
    fail_match = re.search(r"Number of failures:\s*(\d+)", output)

    return {
        "rtt": rtt,
        "is_ok": is_ok,
        "successes": int(succ_match.group(1)) if succ_match else 0,
        "failures":  int(fail_match.group(1)) if fail_match else 0,
        "return_code": return_code,
    }


def confirm_primary_via_ping(conn_r1) -> bool:
    output = conn_r1.send_command(
        f"ping {PRIMARY_NEXT_HOP_R1} source {SLA_SOURCE_IFACE} "
        f"repeat {CONFIRM_PINGS} timeout 2",
        read_timeout=30,
    )
    match = re.search(r"Success rate is (\d+) percent", output)
    rate = int(match.group(1)) if match else 0
    print(f"{Fore.CYAN}[?] Ping via {SLA_SOURCE_IFACE}: {rate}% success{Style.RESET_ALL}")
    return rate >= 60


# ---------- ROUTE MANAGEMENT ----------

def setup_initial_routes(conn_r1, conn_r2):
    print(f"{Fore.CYAN}[*] Configuring initial routes on both routers...{Style.RESET_ALL}")
    conn_r1.send_config_set([
        f"no ip route 0.0.0.0 0.0.0.0 {PRIMARY_NEXT_HOP_R1}",
        f"no ip route 0.0.0.0 0.0.0.0 {PRIMARY_NEXT_HOP_R1} 1",
        f"no ip route 0.0.0.0 0.0.0.0 {BACKUP_NEXT_HOP_R1}",
        f"no ip route 0.0.0.0 0.0.0.0 {BACKUP_NEXT_HOP_R1} 200",
        f"ip route 0.0.0.0 0.0.0.0 {PRIMARY_NEXT_HOP_R1} 1",
        f"ip route 0.0.0.0 0.0.0.0 {BACKUP_NEXT_HOP_R1} 200",
    ])
    conn_r2.send_config_set([
        f"no ip route {PC1_NETWORK} {PC1_MASK} {PRIMARY_NEXT_HOP_R2}",
        f"no ip route {PC1_NETWORK} {PC1_MASK} {PRIMARY_NEXT_HOP_R2} 1",
        f"no ip route {PC1_NETWORK} {PC1_MASK} {BACKUP_NEXT_HOP_R2}",
        f"no ip route {PC1_NETWORK} {PC1_MASK} {BACKUP_NEXT_HOP_R2} 200",
        f"ip route {PC1_NETWORK} {PC1_MASK} {PRIMARY_NEXT_HOP_R2} 1",
        f"ip route {PC1_NETWORK} {PC1_MASK} {BACKUP_NEXT_HOP_R2} 200",
    ])
    print(f"{Fore.CYAN}[*] Routes ready: primary AD=1, backup AD=200{Style.RESET_ALL}")


def switch_to_backup(conn_r1, conn_r2):
    print(f"{Fore.RED}[!] Switching to BACKUP link...{Style.RESET_ALL}")
    conn_r1.send_config_set([
        f"no ip route 0.0.0.0 0.0.0.0 {PRIMARY_NEXT_HOP_R1} 1",
    ])
    conn_r2.send_config_set([
        f"no ip route {PC1_NETWORK} {PC1_MASK} {PRIMARY_NEXT_HOP_R2} 1",
    ])
    print(f"{Fore.RED}[!] Both routers now use BACKUP "
          f"({BACKUP_NEXT_HOP_R1} / {BACKUP_NEXT_HOP_R2}){Style.RESET_ALL}")


def restore_primary(conn_r1, conn_r2):
    print(f"{Fore.GREEN}[+] Restoring PRIMARY link...{Style.RESET_ALL}")
    conn_r1.send_config_set([f"ip route 0.0.0.0 0.0.0.0 {PRIMARY_NEXT_HOP_R1} 1"])
    conn_r2.send_config_set([f"ip route {PC1_NETWORK} {PC1_MASK} {PRIMARY_NEXT_HOP_R2} 1"])
    print(f"{Fore.GREEN}[+] Both routers now use PRIMARY "
          f"({PRIMARY_NEXT_HOP_R1} / {PRIMARY_NEXT_HOP_R2}){Style.RESET_ALL}")


def get_active_route(conn_r1) -> str:
    output = conn_r1.send_command("show ip route 0.0.0.0")
    if PRIMARY_NEXT_HOP_R1 in output:
        return "PRIMARY"
    if BACKUP_NEXT_HOP_R1 in output:
        return "BACKUP"
    return "UNKNOWN"


def get_r2_active_route(conn_r2) -> str:
    output = conn_r2.send_command(f"show ip route {PC1_NETWORK}")
    if PRIMARY_NEXT_HOP_R2 in output:
        return "PRIMARY"
    if BACKUP_NEXT_HOP_R2 in output:
        return "BACKUP"
    return "UNKNOWN"


# ---------- STATUS DISPLAY ----------

def print_status(active: str, r2_active: str, stats: dict):
    r1_color = Fore.GREEN if active == "PRIMARY" else Fore.YELLOW
    r2_color = Fore.GREEN if r2_active == active else Fore.RED
    rc_color = Fore.GREEN if stats["is_ok"] else Fore.RED

    print(f"\n{'---' * 14}")
    print(f"  R1 active route : {r1_color}{active}{Style.RESET_ALL}")
    print(f"  R2 active route : {r2_color}{r2_active}{Style.RESET_ALL}", end="")
    if r2_active != active:
        print(f"  {Fore.RED}← DESYNC!{Style.RESET_ALL}", end="")
    print()
    print(f"  SLA ret.code    : {rc_color}{stats['return_code']}{Style.RESET_ALL}")
    if stats["rtt"] is not None:
        rtt_color = Fore.GREEN if stats["rtt"] <= MAX_RTT else Fore.RED
        print(f"  SLA RTT         : {rtt_color}{stats['rtt']} ms{Style.RESET_ALL}")
    else:
        print(f"  SLA RTT         : {Fore.RED}N/A (timeout/down){Style.RESET_ALL}")
    print(f"  Successes       : {stats['successes']}")
    print(f"  Failures        : {stats['failures']}")


# ---------- MAIN ----------

def main():
    print("\n" + "=" * 44)
    print("  AUTOMATED CHANNEL RESERVATION SYSTEM")
    print(f"  IP SLA {SLA_ID} | src={SLA_SOURCE_IFACE}")
    print(f"  Primary  : {PRIMARY_NEXT_HOP_R1} | Backup : {BACKUP_NEXT_HOP_R1}")
    print(f"  RTT limit: {MAX_RTT} ms | Interval: {CHECK_INTERVAL} s")
    print("=" * 44 + "\n")

    conn_r1 = conn_r2 = None
    consecutive_failures = 0

    try:
        print(f"{Fore.CYAN}[*] Connecting to routers...{Style.RESET_ALL}")
        conn_r1 = ConnectHandler(**R1)
        conn_r1.enable()
        print(f"{Fore.GREEN}[+] Connected to R1 ({R1['host']}){Style.RESET_ALL}")
        conn_r2 = ConnectHandler(**R2)
        conn_r2.enable()
        print(f"{Fore.GREEN}[+] Connected to R2 ({R2['host']}){Style.RESET_ALL}")

        verify_and_fix_sla(conn_r1)
        setup_initial_routes(conn_r1, conn_r2)

        print(f"{Fore.CYAN}[*] Monitoring started (Ctrl+C to stop){Style.RESET_ALL}")

        while True:
            stats    = read_sla_stats(conn_r1)
            active   = get_active_route(conn_r1)
            r2_route = get_r2_active_route(conn_r2)
            print_status(active, r2_route, stats)

            sla_bad = (
                not stats["is_ok"]
                or stats["rtt"] is None
                or (stats["rtt"] is not None and stats["rtt"] > MAX_RTT)
            )

            if active == "BACKUP" and r2_route == "PRIMARY":
                print(f"{Fore.RED}[!] R2 still on PRIMARY while R1 on BACKUP — force syncing R2...{Style.RESET_ALL}")
                conn_r2.send_config_set([
                    f"no ip route {PC1_NETWORK} {PC1_MASK} {PRIMARY_NEXT_HOP_R2} 1",
                ])

            if active == "PRIMARY":
                if sla_bad:
                    consecutive_failures += 1
                    print(f"{Fore.RED}[!] SLA problem on PRIMARY "
                          f"(count: {consecutive_failures}/{MAX_FAILURES}){Style.RESET_ALL}")

                    if consecutive_failures >= MAX_FAILURES:
                        print(f"{Fore.YELLOW}[?] Confirming via source-interface ping...{Style.RESET_ALL}")
                        if confirm_primary_via_ping(conn_r1):
                            print(f"{Fore.YELLOW}[?] Physical link OK - SLA glitch, resetting counter{Style.RESET_ALL}")
                            consecutive_failures = 0
                        else:
                            print(f"{Fore.RED}[!] Physical link confirmed DOWN - switching{Style.RESET_ALL}")
                            switch_to_backup(conn_r1, conn_r2)
                            consecutive_failures = 0
                else:
                    if consecutive_failures > 0:
                        print(f"{Fore.CYAN}[*] SLA recovered, resetting counter{Style.RESET_ALL}")
                    consecutive_failures = 0
                    print(f"{Fore.GREEN}[+] PRIMARY OK: RTT={stats['rtt']} ms{Style.RESET_ALL}")

            elif active == "BACKUP":
                conn_r1.send_config_set([
                    f"no ip route 0.0.0.0 0.0.0.0 {PRIMARY_NEXT_HOP_R1} 1",
                ])

                consecutive_failures = 0

                if sla_bad:
                    print(f"{Fore.YELLOW}[~] On BACKUP, primary still DOWN "
                          f"(SLA: {stats['return_code']}){Style.RESET_ALL}")
                else:
                    print(f"{Fore.GREEN}[+] SLA recovered! Verifying via ping before restoring...{Style.RESET_ALL}")
                    if confirm_primary_via_ping(conn_r1):
                        restore_primary(conn_r1, conn_r2)
                    else:
                        print(f"{Fore.YELLOW}[?] SLA OK but ping failed - waiting one more cycle{Style.RESET_ALL}")

            else:
                print(f"{Fore.RED}[!] Active route UNKNOWN - check routing table manually{Style.RESET_ALL}")

            time.sleep(CHECK_INTERVAL)

    except KeyboardInterrupt:
        print(f"\n{Fore.YELLOW}[*] Stopped by user{Style.RESET_ALL}")
    except Exception as e:
        print(f"\n{Fore.RED}[!] Error: {e}{Style.RESET_ALL}")
    finally:
        for label, conn in [("R1", conn_r1), ("R2", conn_r2)]:
            if conn:
                try:
                    conn.disconnect()
                    print(f"[*] Disconnected from {label}")
                except Exception:
                    pass


if __name__ == "__main__":
    main()
