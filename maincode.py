from concurrent.futures import ThreadPoolExecutor
from datetime import datetime
import platform
import re
import socket
import subprocess
import time
import urllib.request
from zeroconf import ServiceBrowser, ServiceListener, Zeroconf

DEVICES = {"Karthika": "192.168.1.1", "Internet_DNS": "8.8.8.8"}

is_windows = platform.system().lower() == "windows"
count_flag = "-n" if is_windows else "-c"
timeout_flag = "-w" if is_windows else "-W"
timeout_val = "1000" if is_windows else "1"


# --- mDNS / Bonjour Discovery ---
class MDNSCollector(ServiceListener):

    def __init__(self):
        self.ip_to_name = {}
        self.ip_to_services = {}

    def add_service(self, zc: Zeroconf, type_: str, name: str):
        info = zc.get_service_info(type_, name)
        if info:
            # Clean up server name (e.g., "Karthiks-iPhone.local." -> "Karthiks-iPhone")
            hostname = info.server.rstrip(".").replace(".local", "")
            for addr in info.parsed_addresses():
                self.ip_to_name[addr] = hostname
                self.ip_to_services.setdefault(addr, []).append(type_)

    def update_service(self, zc: Zeroconf, type_: str, name: str):
        pass

    def remove_service(self, zc: Zeroconf, type_: str, name: str):
        pass


def discover_mdns_devices(scan_duration=3):
    zc = Zeroconf()
    collector = MDNSCollector()

    # Common mDNS service types broadcasted by Apple, Android, PCs, and Smart Home devices
    services = [
        "_companion-link._tcp.local.",  # Apple iPhones, iPads, Macs
        "_airplay._tcp.local.",  # Apple TV, Mac, Smart TVs
        "_raop._tcp.local.",  # AirPlay Audio
        "_googlecast._tcp.local.",  # Chromecast, Google Home, Android TV
        "_hap._tcp.local.",  # Apple HomeKit IoT devices
        "_smb._tcp.local.",  # Windows / Mac file sharing
        "_ipp._tcp.local.",  # Network Printers
        "_workstation._tcp.local.",  # Linux / macOS workstations
        "_device-info._tcp.local.",  # General device info
    ]

    browsers = [ServiceBrowser(zc, srv, collector) for srv in services]
    time.sleep(scan_duration)  # Listen for multicast responses
    zc.close()
    return collector.ip_to_name, collector.ip_to_services


# --- Standard Network Helpers ---
def ping_ip(ip):
    res = subprocess.run(
        ["ping", count_flag, "1", timeout_flag, timeout_val, ip],
        stdout=subprocess.DEVNULL,
        stderr=subprocess.DEVNULL,
    )
    return ip, res.returncode == 0


def get_hostname(ip, mdns_names):
    # 1. Prefer mDNS/Bonjour name (much better for Apple/Smart devices)
    if ip in mdns_names:
        return mdns_names[ip]
    # 2. Fallback to standard reverse DNS / NetBIOS
    try:
        return socket.gethostbyaddr(ip)[0]
    except Exception:
        return "Unknown"


def get_mac_vendor(mac):
    try:
        url = f"https://macvendors.com{mac}"
        req = urllib.request.Request(url, headers={"User-Agent": "Mozilla/5.0"})
        with urllib.request.urlopen(req, timeout=2) as response:
            return response.read().decode().strip()
    except Exception:
        return "Unknown Vendor"


def classify_device(ip, mac, hostname, vendor, services):
    text = f"{hostname} {vendor}".lower()
    srv_text = " ".join(services).lower()

    # 1. Network Devices
    network_keywords = [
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
    if ip.endswith(".1") or any(k in text for k in network_keywords):
        return "Network Device"

    # 2. Smart Home / IoT / Printers (via mDNS services)
    if (
        "_googlecast" in srv_text
        or "_hap" in srv_text
        or "_ipp" in srv_text
        or "_airplay" in srv_text
    ):
        if "macbook" not in text and "iphone" not in text:
            return "Smart Home / Media"

    # 3. Laptops / Desktops
    laptop_keywords = [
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
    if (
        any(k in text for k in laptop_keywords)
        or "_workstation" in srv_text
        or "_smb" in srv_text
    ):
        return "Laptop / PC"

    # 4. Mobile Devices
    mobile_keywords = [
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
    if any(k in text for k in mobile_keywords):
        return "Mobile / Tablet"

    # 5. Randomized MAC check (Modern iOS/Android Wi-Fi privacy)
    second_char = mac.replace(":", "").replace("-", "")[1].upper()
    if second_char in ["2", "6", "A", "E"]:
        return "Mobile (Randomized MAC)"

    return "Other / IoT"


# --- Execution ---
print(f"--- Status Check [{datetime.now().strftime('%H:%M:%S')}] ---")
for name, ip in DEVICES.items():
    _, is_up = ping_ip(ip)
    status = "UP" if is_up else "DOWN <--- CHECK!"
    print(f"{name} ({ip}): {status}")

print("\nScanning subnet & listening for mDNS/Bonjour broadcasts (~5 seconds)...")
subnet = "192.168.1."
ips_to_scan = [f"{subnet}{i}" for i in range(1, 255)]

# Run ping sweep and mDNS listener concurrently
with ThreadPoolExecutor(max_workers=55) as executor:
    mdns_future = executor.submit(discover_mdns_devices, 3)
    executor.map(ping_ip, ips_to_scan)
    mdns_names, mdns_services = mdns_future.result()

# Read ARP table
arp_output = subprocess.check_output(["arp", "-a"]).decode(errors="ignore")
clients = []

for line in arp_output.splitlines():
    match = re.search(
        r"(\d+\.\d+\.\d+\.\d+)\s+([0-9a-fA-F]{2}[:-]){5}[0-9a-fA-F]{2}", line
    )
    if match:
        ip = match.group(1)
        if ip.startswith(subnet) and not ip.endswith(".255"):
            mac = match.group(0).split()[-1]
            clients.append((ip, mac))

print("\n--- Connected Devices ---")
print(
    f"{'IP Address':<15} | {'Hostname':<24} | {'Type':<23} | {'MAC / Vendor'}"
)
print("-" * 90)

for ip, mac in clients:
    hostname = get_hostname(ip, mdns_names)
    vendor = get_mac_vendor(mac)
    services = mdns_services.get(ip, [])
    dev_type = classify_device(ip, mac, hostname, vendor, services)
    print(f"{ip:<15} | {hostname:<24} | {dev_type:<23} | {mac} ({vendor})")
    time.sleep(0.5)  # Prevents rate-limiting from macvendors.com API

