from concurrent.futures import ThreadPoolExecutor
from datetime import datetime
import getpass
import platform
import re
import socket
import subprocess
import threading
import time
import urllib.request
import webbrowser

# Optional external libraries (gracefully handled if not installed)
try:
    from zeroconf import ServiceBrowser, ServiceListener, Zeroconf

    HAS_ZEROCONF = True
except ImportError:
    HAS_ZEROCONF = False

try:
    from flask import Flask, jsonify, render_template_string, request

    HAS_FLASK = True
except ImportError:
    HAS_FLASK = False

# ==============================================================================
# CONFIGURATION
# ==============================================================================
SUBNET = "192.168.1."
DEVICES = {
    "Karthika (Router)": "192.168.1.1",
    "Internet_DNS": "8.8.8.8",
}

IS_WINDOWS = platform.system().lower() == "windows"
COUNT_FLAG = "-n" if IS_WINDOWS else "-c"
TIMEOUT_FLAG = "-w" if IS_WINDOWS else "-W"
TIMEOUT_VAL = "1000" if IS_WINDOWS else "1"


# ==============================================================================
# SHARED NETWORK HELPERS
# ==============================================================================
def get_local_ip():
    try:
        s = socket.socket(socket.AF_INET, socket.SOCK_DGRAM)
        s.connect(("8.8.8.8", 80))
        ip = s.getsockname()[0]
        s.close()
        return ip
    except Exception:
        return "127.0.0.1"


def ping_ip(ip):
    res = subprocess.run(
        ["ping", COUNT_FLAG, "1", TIMEOUT_FLAG, TIMEOUT_VAL, ip],
        stdout=subprocess.DEVNULL,
        stderr=subprocess.DEVNULL,
    )
    return ip, res.returncode == 0


def get_arp_clients():
    ips_to_scan = [f"{SUBNET}{i}" for i in range(1, 255)]
    with ThreadPoolExecutor(max_workers=50) as executor:
        executor.map(ping_ip, ips_to_scan)

    arp_output = subprocess.check_output(["arp", "-a"]).decode(errors="ignore")
    clients = []
    for line in arp_output.splitlines():
        match = re.search(
            r"(\d+\.\d+\.\d+\.\d+)\s+([0-9a-fA-F]{2}[:-]){5}[0-9a-fA-F]{2}", line
        )
        if match:
            ip = match.group(1)
            if ip.startswith(SUBNET) and not ip.endswith(".255"):
                mac = match.group(0).split()[-1].upper().replace("-", ":")
                clients.append((ip, mac))

    clients.sort(key=lambda item: int(item[0].split(".")[-1]))
    return clients


# ==============================================================================
# TOOL 1: INTERNET & ROUTER HEALTH MONITOR
# ==============================================================================
def tool_health_monitor():
    print("\n--- Internet & Router Health Monitor ---")
    mode = (
        input("Run [1] Single check or [2] Continuous loop (every 10s)? ")
        .strip()
    )
    print("Press Ctrl+C to return to main menu.\n")

    try:
        while True:
            timestamp = datetime.now().strftime("%Y-%m-%d %H:%M:%S")
            for name, ip in DEVICES.items():
                _, is_up = ping_ip(ip)
                status = "UP" if is_up else "DOWN <--- CHECK!"
                print(f"[{timestamp}] {name:<18} ({ip:<11}): {status}")
            if mode != "2":
                break
            print("-" * 55)
            time.sleep(10)
    except KeyboardInterrupt:
        print("\nStopped monitor.")


# ==============================================================================
# TOOL 2: CONNECTED DEVICE DISCOVERY & CLASSIFICATION (mDNS + MAC VENDOR)
# ==============================================================================
class MDNSCollector:

    def __init__(self):
        self.ip_to_name = {}
        self.ip_to_services = {}

    def add_service(self, zc, type_, name):
        info = zc.get_service_info(type_, name)
        if info:
            hostname = info.server.rstrip(".").replace(".local", "")
            for addr in info.parsed_addresses():
                self.ip_to_name[addr] = hostname
                self.ip_to_services.setdefault(addr, []).append(type_)

    def update_service(self, zc, type_, name):
        pass

    def remove_service(self, zc, type_, name):
        pass


def discover_mdns(duration=3):
    if not HAS_ZEROCONF:
        return {}, {}
    zc = Zeroconf()
    collector = MDNSCollector()
    services = [
        "_companion-link._tcp.local.",
        "_airplay._tcp.local.",
        "_raop._tcp.local.",
        "_googlecast._tcp.local.",
        "_hap._tcp.local.",
        "_smb._tcp.local.",
        "_ipp._tcp.local.",
        "_workstation._tcp.local.",
    ]
    browsers = [ServiceBrowser(zc, srv, collector) for srv in services]
    time.sleep(duration)
    zc.close()
    return collector.ip_to_name, collector.ip_to_services


def get_mac_vendor(mac):
    try:
        url = f"https://macvendors.com{mac}"
        req = urllib.request.Request(url, headers={"User-Agent": "Mozilla/5.0"})
        with urllib.request.urlopen(req, timeout=2) as resp:
            return resp.read().decode().strip()
    except Exception:
        return "Unknown Vendor"


def classify_device(ip, mac, hostname, vendor, services):
    text = f"{hostname} {vendor}".lower()
    srv_text = " ".join(services).lower()

    if ip.endswith(".1") or any(
        k in text
        for k in [
            "router",
            "gateway",
            "tp-link",
            "cisco",
            "netgear",
            "d-link",
            "ubiquiti",
            "huawei",
            "zte",
            "nokia",
            "mikrotik",
            "asus",
            "tenda",
        ]
    ):
        return "Network Device"

    if any(
        s in srv_text for s in ["_googlecast", "_hap", "_ipp", "_airplay"]
    ) and not any(k in text for k in ["macbook", "iphone"]):
        return "Smart Home / Media"

    if (
        any(
            k in text
            for k in [
                "desktop",
                "laptop",
                "macbook",
                "imac",
                "thinkpad",
                "dell",
                "lenovo",
                "hp",
                "acer",
                "intel",
                "microsoft",
                "pc",
                "workstation",
            ]
        )
        or "_workstation" in srv_text
        or "_smb" in srv_text
    ):
        return "Laptop / PC"

    if any(
        k in text
        for k in [
            "iphone",
            "ipad",
            "android",
            "galaxy",
            "samsung",
            "pixel",
            "oneplus",
            "xiaomi",
            "redmi",
            "oppo",
            "vivo",
            "realme",
            "poco",
            "motorola",
            "apple",
        ]
    ):
        return "Mobile / Tablet"

    if mac.replace(":", "")[1].upper() in ["2", "6", "A", "E"]:
        return "Mobile (Randomized MAC)"

    return "Other / IoT"


def tool_device_scanner():
    print("\nScanning subnet and listening for mDNS/Bonjour broadcasts...")
    if not HAS_ZEROCONF:
        print(
            "[Tip] Install 'zeroconf' (pip install zeroconf) for Apple/Smart TV hostname discovery."
        )

    with ThreadPoolExecutor(max_workers=2) as ex:
        mdns_future = ex.submit(discover_mdns, 3)
        clients = get_arp_clients()
        mdns_names, mdns_services = mdns_future.result()

    print("\n--- Connected Devices ---")
    print(
        f"{'IP Address':<15} | {'Hostname':<24} | {'Type':<23} | {'MAC / Vendor'}"
    )
    print("-" * 92)

    for ip, mac in clients:
        hostname = mdns_names.get(ip)
        if not hostname:
            try:
                hostname = socket.gethostbyaddr(ip)[0]
            except Exception:
                hostname = "Unknown"

        vendor = get_mac_vendor(mac)
        dev_type = classify_device(
            ip, mac, hostname, vendor, mdns_services.get(ip, [])
        )
        print(f"{ip:<15} | {hostname:<24} | {dev_type:<23} | {mac} ({vendor})")
        time.sleep(0.4)


# ==============================================================================
# TOOL 3: BULK WINDOWS DESKTOP RENAMER
# ==============================================================================
def is_windows_desktop(ip):
    for port in (445, 135):
        try:
            with socket.create_connection((ip, port), timeout=0.4):
                return True
        except Exception:
            pass
    return False


def is_valid_hostname(name):
    return (
        bool(re.match(r"^[a-zA-Z0-9-]{1,15}$", name))
        and not name.startswith("-")
        and not name.endswith("-")
    )


def rename_remote_desktop(ip, new_name, admin_user, admin_pass, reboot=False):
    reboot_flag = "-Restart" if reboot else ""
    safe_pass = admin_pass.replace("'", "''")
    ps_script = f"""
    $pass = ConvertTo-SecureString '{safe_pass}' -AsPlainText -Force
    $cred = New-Object System.Management.Automation.PSCredential ('{admin_user}', $pass)
    Set-Item WSMan:\\localhost\\Client\\TrustedHosts -Value '{ip}' -Force -Concatenate
    Rename-Computer -ComputerName '{ip}' -NewName '{new_name}' -DomainCredential $cred -Force {reboot_flag}
    """
    result = subprocess.run(
        ["powershell", "-NoProfile", "-Command", ps_script],
        capture_output=True,
        text=True,
    )
    if result.returncode == 0:
        status = "Rebooting..." if reboot else "Applies on next reboot."
        print(f"[SUCCESS] {ip} -> '{new_name}' ({status})")
    else:
        err = (
            result.stderr.strip().splitlines()[0]
            if result.stderr
            else "Unknown error"
        )
        print(f"[FAILED]  {ip} -> '{new_name}': {err}")


def tool_bulk_rename_desktops():
    if not IS_WINDOWS:
        print("\n[Error] Remote Windows desktop renaming requires a Windows host.")
        return

    print("\nScanning network for Windows desktops...")
    clients = get_arp_clients()
