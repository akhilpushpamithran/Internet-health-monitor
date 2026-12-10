# Internet Health Monitor & LAN Toolkit

A lightweight Python toolkit for monitoring router/internet uptime, discovering local Wi-Fi/LAN clients with mDNS & MAC vendor classification, hosting a serverless browser-based LAN chat, and bulk-renaming Windows desktops over a local network.

## Features

- **Internet & Gateway Health Monitor:** Continuously pings your router (`192.168.1.1`) and upstream DNS (`8.8.8.8`) with timestamped uptime/downtime alerts.
- **Network Device Discovery & Classification:** Scans the local subnet using parallel ICMP pings, ARP tables, reverse DNS, and mDNS/Bonjour (`zeroconf`) to identify hostnames, MAC vendors, and device types (Laptop/PC, Mobile, Network Device, Smart Home).
- **WhatsApp-Style Local Wi-Fi Chat:** A Flask-powered local web chat server (buildable as a standalone Windows `.exe`) allowing phones and PCs on the same Wi-Fi to chat via browser with zero client installation.
- **Bulk Windows Desktop Renamer:** Discovers Windows PCs on the subnet and remotely assigns sequential hostnames (`DESK-01`, `DESK-02`, etc.) via PowerShell Remoting.

## Prerequisites

- **Python 3.8+**
- **OS:** Windows (full feature support) or Linux/macOS (monitoring & discovery)

### Installation

1. Clone the repository:
   ```bash
   git clone https://github.com
   cd Internet-health-monitor
   ```

2. Install required dependencies:
   ```bash
   pip install zeroconf flask pyinstaller
   ```

## Usage

### 1. Monitor Internet & Scan Connected Devices
```bash
python monitor.py
```
- Pings target hosts and sweeps `192.168.1.1` – `192.168.1.254` to list active IP addresses, MACs, hostnames, and device classifications.

### 2. Launch Local Wi-Fi Chat
```bash
python wifi_chat.py
```
- Open the printed local URL (e.g., `http://192.168.1.100:5000`) on any phone or laptop connected to the same Wi-Fi.
- **Build standalone Windows `.exe`:**
  ```bash
  pyinstaller --onefile --name "WiFi_Chat" wifi_chat.py
  ```

### 3. Bulk Rename Windows Desktops (Admin Required)
Ensure `Enable-PSRemoting -Force` is enabled on target PCs, then run from an Administrator terminal:
```bash
python bulk_rename_desktops.py
```

## License

MIT License
