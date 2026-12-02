# IP SLA Failover Automation for Legacy Cisco IOS

Python automation that gives legacy Cisco IOS routers automatic WAN link failover, templated configuration and compliance checks, using only SSH and the CLI (no NETCONF, RESTCONF or new hardware).

Bachelor's thesis project, National Aviation University (Kyiv Aviation Institute), June 2026: *Automated System for Communication Channel Reservation Using IP SLA and Automation Scripts*. Full text: [docs/Hnatiuk_2026_bachelor_thesis.pdf](docs/Hnatiuk_2026_bachelor_thesis.pdf).

## Lab

Built in **EVE-NG** with Cisco IOSv routers.

![Topology](docs/screenshots/0-topology.png)

| Device | Role |
| --- | --- |
| R1, R2 | Cisco IOSv routers, managed over SSH from the `Net` cloud (Gi0/2) |
| Gi0/0 link | Primary channel between R1 and R2 (10.0.0.0) |
| Gi0/1 link | Backup channel between R1 and R2 (10.0.1.0) |
| VPC2, VPC4 | End hosts behind R1 and R2 (Gi0/3) |

## Scripts

| Script | What it does |
| --- | --- |
| `connect_test.py` | Opens SSH sessions with Netmiko, reads the IOS version and measures response time |
| `collect_info.py` | Collects device state and interface status, prints a summary and saves a JSON report |
| `push_config.py` | Renders an OSPF configuration from a Jinja2 template per device and pushes it |
| `compliance_check.py` | Checks 7 rules: SSH v2, Telnet not the only transport, OSPF running, password encryption, NTP, logging, interface descriptions; saves a JSON report |
| `full_automation.py` | Runs the whole pipeline: connectivity → collection → configuration → compliance |
| `sla_failover.py` | Configures IP SLA and tracking on R1, then monitors the primary link and switches routes on both routers |

### How the failover works

1. `sla_failover.py` configures **IP SLA 1** on R1: ICMP echo to the primary next hop (10.0.0.2) from Gi0/0 every 5 s, plus **track 1** on its reachability.
2. Every 3 s the script reads the SLA statistics. A probe counts as bad if it fails or the RTT is above 100 ms.
3. After **2 bad probes in a row** it confirms with a ping from the source interface, so a single SLA glitch does not cause a switch.
4. If the link is really down, it moves the static routes on **both R1 and R2** to the backup link, and keeps R2 in sync if it lags behind.
5. When the SLA probe recovers and the confirmation ping succeeds, traffic goes back to the primary link.

Example output when the primary link fails:

```text
--------------------------------------------
  R1 active route : PRIMARY
  R2 active route : PRIMARY
  SLA ret.code    : OK
  SLA RTT         : 3 ms
  Successes       : 531
  Failures        : 1
[+] PRIMARY OK: RTT=3 ms

--------------------------------------------
  R1 active route : BACKUP
  R2 active route : PRIMARY  ← DESYNC!
  SLA ret.code    : Timeout
  SLA RTT         : N/A (timeout/down)
  Successes       : 531
  Failures        : 2
[!] R2 still on PRIMARY while R1 on BACKUP — force syncing R2...
[~] On BACKUP, primary still DOWN (SLA: Timeout)

--------------------------------------------
  R1 active route : BACKUP
  R2 active route : BACKUP
  SLA ret.code    : Timeout
  SLA RTT         : N/A (timeout/down)
  Successes       : 531
  Failures        : 3
[~] On BACKUP, primary still DOWN (SLA: Timeout)
```

Thresholds (probe frequency, RTT limit, failures before switching, check interval) are constants at the top of `scripts/sla_failover.py`.

More output for every script is in [docs/screenshots](docs/screenshots).

## Running it

```bash
pip install -r requirements.txt
cp .env.example .env        # fill in the router credentials
cd scripts
python connect_test.py
python full_automation.py
python sla_failover.py      # Ctrl+C to stop
```

Router addresses (192.168.121.129 and .130) and next hops are set at the top of each script; change them to match your lab. Reports are written to `scripts/reports/`.

## Tech

Python 3, Netmiko, Jinja2, Colorama, Tabulate · Cisco IOS, IP SLA, object tracking, static routing, OSPF · EVE-NG

## License

MIT
