import subprocess
import time
from datetime import datetime

DEVICES = {
    "Netlink_Gateway": "192.168.30.1",
    "TPLink_AP1": "192.168.30.2",
    "DLink_AP2": "192.168.30.3",
    "DLink_AP3": "192.168.30.4",
    "Tenda_AP4": "192.168.30.5",
    "Internet_DNS": "8.8.8.8"
}

for name, ip in DEVICES.items():
    res = subprocess.run(["ping", "-n", "2", "-w", "1000", ip], stdout=subprocess.DEVNULL)
    status = "UP" if res.returncode == 0 else "DOWN <--- CHECK!"
    print(f"[{datetime.now().strftime('%H:%M:%S')}] {name} ({ip}): {status}")
