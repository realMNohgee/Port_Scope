#!/usr/bin/env python3
"""Port_Scope — Local port usage dashboard. See who's listening, find conflicts, suggest free ports. Zero deps."""
from __future__ import annotations

import argparse
import json
import platform
import re
import socket
import subprocess
import sys


def _get_listening_connections():
    """Get all listening TCP/UDP connections via lsof (macOS) or ss (Linux)."""
    system = platform.system()
    if system == "Darwin":
        return _lsof_connections()
    elif system == "Linux":
        return _ss_connections()
    else:
        try:
            return _lsof_connections()
        except Exception:
            return _ss_connections()


def _lsof_connections():
    """Parse lsof -i -P -n output (macOS)."""
    try:
        result = subprocess.run(
            ["lsof", "-i", "-P", "-n"],
            capture_output=True, text=True, timeout=15,
        )
    except FileNotFoundError:
        sys.exit("Error: lsof not found. Install lsof or run on macOS/Linux.")

    lines = result.stdout.strip().split("\n")
    if len(lines) < 2:
        return []

    connections: list[dict] = []
    for line in lines[1:]:
        if not line.strip():
            continue
        # Columns: COMMAND PID USER FD TYPE DEVICE SIZE/OFF NODE NAME
        parts = line.split(None, 8)
        if len(parts) < 9:
            continue

        command = parts[0]
        pid = parts[1]
        user = parts[2]
        fd = parts[3]
        typ = parts[4]
        proto_raw = parts[7]   # NODE column — "TCP" or "UDP"
        name = parts[8]        # NAME column — "*:8000 (LISTEN)"

        proto = proto_raw.upper()
        if proto not in ("TCP", "UDP"):
            continue

        # Parse NAME: "*:8000 (LISTEN)", "127.0.0.1:58793->34.158.255.62:4070"
        sm = re.match(r'^(.+?)(?:\s+\((.*?)\))?$', name)
        if not sm:
            continue
        addr = sm.group(1)
        state = sm.group(2) or ""

        # Determine local port
        if "->" in addr:
            # ESTABLISHED: "192.168.1.151:58793->34.158.255.62:4070"
            local_part, remote_part = addr.split("->", 1)
            local_port_m = re.search(r':(\d+)$', local_part)
            remote_port_m = re.search(r':(\d+)$', remote_part)
            if not local_port_m:
                continue
            port = int(local_port_m.group(1))
            host = local_part.rsplit(":", 1)[0]
            # We don't store remote info but keep it correct
        else:
            # LISTEN: "*:8000", "127.0.0.1:8000"
            pm = re.search(r':(\d+)$', addr)
            if not pm:
                continue
            port = int(pm.group(1))
            host = addr.rsplit(":", 1)[0]

        connections.append({
            "command": command,
            "pid": int(pid),
            "user": user,
            "fd": fd,
            "type": typ,
            "protocol": proto,
            "address": host,
            "port": port,
            "state": state,
        })

    return connections


def _ss_connections():
    """Parse ss -tuln -p output (Linux fallback)."""
    try:
        result = subprocess.run(
            ["ss", "-tuln", "-p"],
            capture_output=True, text=True, timeout=15,
        )
    except FileNotFoundError:
        sys.exit("Error: ss not found. Install iproute2 or run on macOS/Linux.")

    lines = result.stdout.strip().split("\n")
    if len(lines) < 2:
        return []

    connections: list[dict] = []
    for line in lines[1:]:
        if not line.strip():
            continue
        parts = line.split(None, 6)
        if len(parts) < 6:
            continue

        netid = parts[0].upper()
        state = parts[1]
        local = parts[4]
        process = parts[6] if len(parts) > 6 else ""

        proto = "TCP" if netid.startswith("TCP") else "UDP" if netid.startswith("UDP") else netid

        am = re.match(r'^\[?(.+?)\]?:(\d+)$', local)
        if not am:
            continue

        host = am.group(1)
        port = int(am.group(2))

        pid = 0
        command = "?"
        pm = re.search(r'users:\(\("([^"]+)",pid=(\d+)', process)
        if pm:
            command = pm.group(1)
            pid = int(pm.group(2))

        connections.append({
            "command": command,
            "pid": pid,
            "user": "?",
            "fd": "?",
            "type": proto,
            "protocol": proto,
            "address": host,
            "port": port,
            "state": state,
        })

    return connections


def _find_free_port(start=8000, count=1):
    """Find free ports by attempting to bind."""
    free_ports: list[int] = []
    port = start
    while len(free_ports) < count and port <= 65535:
        try:
            sock = socket.socket(socket.AF_INET, socket.SOCK_STREAM)
            sock.setsockopt(socket.SOL_SOCKET, socket.SO_REUSEADDR, 1)
            sock.bind(("127.0.0.1", port))
            sock.close()
            free_ports.append(port)
        except OSError:
            pass
        port += 1
    return free_ports


# ─── Subcommand handlers ─────────────────────────────────────────────────

def cmd_list(args):
    """Show all listening ports with process details."""
    connections = _get_listening_connections()

    if args.format == "json":
        print(json.dumps({"connections": connections}, indent=2))
        return

    if not connections:
        print("No listening connections found.")
        return

    max_cmd = max(len(c["command"]) for c in connections)
    max_pid = max(len(str(c["pid"])) for c in connections)
    max_addr = max(len(c["address"]) for c in connections)
    addr_width = max(max_addr, 7)

    header = (
        f"{'COMMAND':<{max_cmd}}  {'PID':>{max_pid}}  "
        f"{'PROTO':<5}  {'ADDRESS':<{addr_width}}  PORT     STATE"
    )
    print(header)
    print("-" * len(header))

    for c in connections:
        cmd = c["command"]
        pid = str(c["pid"])
        proto = c["protocol"]
        addr = c["address"]
        port = str(c["port"])
        state = c["state"] if c["state"] else "LISTEN"
        print(
            f"{cmd:<{max_cmd}}  {pid:>{max_pid}}  "
            f"{proto:<5}  {addr:<{addr_width}}  {port:<8} {state}"
        )


def cmd_who(args):
    """Identify what process is using a specific port."""
    port = args.port
    connections = _get_listening_connections()
    matches = [c for c in connections if c["port"] == port]

    if args.format == "json":
        print(json.dumps({"port": port, "connections": matches}, indent=2))
        return

    if not matches:
        print(f"No process found on port {port}.")
        return

    for c in matches:
        state = f" ({c['state']})" if c["state"] else ""
        print(
            f"Port {port}: {c['command']} "
            f"(PID {c['pid']}, {c['protocol']}/{c['address']}){state}"
        )


def cmd_free(args):
    """Suggest free ports."""
    count = args.count
    start = args.start
    free_ports = _find_free_port(start, count)

    if args.format == "json":
        print(json.dumps({
            "start": start,
            "count": count,
            "free_ports": free_ports,
            "found": len(free_ports),
        }, indent=2))
        return

    if not free_ports:
        print(f"No free ports found starting from {start}.")
        return

    print(f"Free ports starting from {start}:")
    for p in free_ports:
        print(f"  {p}")


def cmd_conflicts(args):
    """Detect port conflicts: multiple processes on the same LISTEN port."""
    connections = _get_listening_connections()
    # Only LISTEN matters for port conflicts
    listening = [c for c in connections if c["state"] in ("LISTEN", "")]

    by_port: dict[int, list[dict]] = {}
    for c in listening:
        by_port.setdefault(c["port"], []).append(c)

    conflicts = {port: procs for port, procs in by_port.items() if len(procs) > 1}

    if args.format == "json":
        output = []
        for port, procs in conflicts.items():
            output.append({
                "port": port,
                "processes": [
                    {"command": p["command"], "pid": p["pid"]} for p in procs
                ],
            })
        print(json.dumps({"conflicts": output}, indent=2))
        return

    if not conflicts:
        print("No port conflicts detected.")
        return

    print(f"Found {len(conflicts)} port conflict(s):\n")
    for port, procs in sorted(conflicts.items()):
        print(f"  Port {port}:")
        for p in procs:
            print(f"    {p['command']} (PID {p['pid']}, {p['protocol']})")


def cmd_scan(args):
    """Scan a port range and report open/closed/filtered."""
    start, end = args.range
    timeout = args.timeout

    results: list[dict] = []
    for port in range(start, end + 1):
        try:
            sock = socket.socket(socket.AF_INET, socket.SOCK_STREAM)
            sock.settimeout(timeout)
            result = sock.connect_ex(("127.0.0.1", port))
            sock.close()

            if result == 0:
                status = "open"
            elif result in (61, 111):
                status = "closed"
            else:
                status = "filtered"
        except socket.timeout:
            status = "filtered"
        except OSError:
            status = "error"

        results.append({"port": port, "status": status})

    if args.format == "json":
        print(json.dumps({"range": f"{start}-{end}", "results": results}, indent=2))
        return

    counts: dict[str, int] = {}
    for r in results:
        s = r["status"]
        counts[s] = counts.get(s, 0) + 1

    print(f"Scan {start}-{end} ({len(results)} ports):")
    for status, count in sorted(counts.items()):
        print(f"  {status}: {count}")

    print()
    for r in results:
        if r["status"] == "open":
            print(f"  {r['port']:<6} {r['status']}")


def _parse_range(s):
    """Parse a port range string like '8000-8010' or '8000'."""
    if "-" in s:
        parts = s.split("-", 1)
        start, end = int(parts[0]), int(parts[1])
    else:
        start = end = int(s)

    if not (1 <= start <= 65535 and 1 <= end <= 65535):
        raise argparse.ArgumentTypeError(f"Ports must be 1-65535, got {s}")
    if start > end:
        raise argparse.ArgumentTypeError(f"Start port must be <= end port, got {s}")

    return (start, end)


# ─── Main ─────────────────────────────────────────────────────────────────

def main(argv=None):
    common = argparse.ArgumentParser(add_help=False)
    common.add_argument("--format", choices=["text", "json"], default="text",
                        help="Output format (default: text)")

    p = argparse.ArgumentParser(
        description="Port_Scope — Local port usage dashboard. "
                    "See who's listening, find conflicts, suggest free ports. Zero deps.",
        formatter_class=argparse.RawDescriptionHelpFormatter,
        epilog="""Examples:
  port_scope.py list
  port_scope.py who 8000
  port_scope.py free --count 5 --start 3000
  port_scope.py conflicts
  port_scope.py scan --range 8000-8010""",
    )
    sub = p.add_subparsers(dest="cmd", required=True)

    # list
    sub.add_parser("list", parents=[common],
                   help="Show all listening ports with process details")

    # who
    sp_who = sub.add_parser("who", parents=[common],
                            help="Identify what process is using a specific port")
    sp_who.add_argument("port", type=int, help="Port number to check")

    # free
    sp_free = sub.add_parser("free", parents=[common],
                             help="Suggest free ports")
    sp_free.add_argument("--count", type=int, default=5,
                         help="Number of free ports to find (default: 5)")
    sp_free.add_argument("--start", type=int, default=8000,
                         help="Starting port to search from (default: 8000)")

    # conflicts
    sub.add_parser("conflicts", parents=[common],
                   help="Detect port conflicts: multiple processes on same port")

    # scan
    sp_scan = sub.add_parser("scan", parents=[common],
                             help="Scan a port range, report open/closed/filtered")
    sp_scan.add_argument("--range", type=_parse_range, required=True, dest="range",
                         help="Port range to scan (e.g., 8000-8010)")
    sp_scan.add_argument("--timeout", type=float, default=0.5,
                         help="Connection timeout in seconds (default: 0.5)")

    args = p.parse_args(argv)

    handlers = {
        "list": cmd_list,
        "who": cmd_who,
        "free": cmd_free,
        "conflicts": cmd_conflicts,
        "scan": cmd_scan,
    }

    handler = handlers.get(args.cmd)
    if handler:
        handler(args)
    else:
        p.print_help()


if __name__ == "__main__":
    main()
