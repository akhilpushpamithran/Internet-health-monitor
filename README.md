# Internet Health Monitor & LAN Toolkit

A Python utility suite for checking router and internet uptime, identifying local network devices via mDNS and MAC vendors, running a browser-based local Wi-Fi chat, and bulk-renaming Windows PCs across a subnet.

## Repository Files

- `networktool.py` — All-in-one interactive menu combining uptime monitoring, device classification, bulk desktop renaming, and local web chat.
- `maincode.py` — Core connectivity monitor and LAN device discovery script.
- `hostname.py` — Remote Windows desktop discovery and sequential hostname assignment utility.

## Setup

1. Clone this repository:
   ```bash
   git clone https://github.com
   cd Internet-health-monitor
   ```

2. Install dependencies:
   ```bash
   pip install -r requirements.txt
   ```

## Usage

### Run the All-in-One Toolkit
```bash
python networktool.py
```

### Run Standalone Scripts
- **Uptime & Client Scanner:** `python maincode.py`
- **Bulk Windows Desktop Renamer (Run Terminal as Admin):** `python hostname.py`

### Build Standalone Windows Executable
To package the toolkit or web chat as a portable `.exe` for Windows users without Python:
```bash
pyinstaller --onefile --name "LAN_Toolkit" networktool.py
```

## License

MIT License
