from concurrent.futures import ThreadPoolExecutor
import getpass
import re
import socket
import subprocess

SUBNET = "192.168.1."

def ping_ip(ip):
    subprocess.run(
        ["ping", "-n", "1", "-w", "800", ip],
        stdout=subprocess.DEVNULL,
        stderr=subprocess.DEVNULL,
    )

def is_windows_desktop(ip):
    """Checks if Windows SMB/RPC ports (445 or 135) are open to filter only Windows PCs."""
    for port in (445, 135):
        try:
            with socket.create_connection((ip, port), timeout=0.4):
                return True
        except Exception:
            pass
    return False

def get_current_hostname(ip):
    try:
        return socket.gethostbyaddr(ip)[0]
    except Exception:
        return "Unknown-PC"

def scan_desktops():
    print("Scanning network for Windows desktops...")
    ips = [f"{SUBNET}{i}" for i in range(1, 255)]
    with ThreadPoolExecutor(max_workers=50) as executor:
        executor.map(ping_ip, ips)

    arp_output = subprocess.check_output(["arp", "-a"]).decode(errors="ignore")
    candidate_ips = []

    for line in arp_output.splitlines():
        match = re.search(
            r"(\d+\.\d+\.\d+\.\d+)\s+([0-9a-fA-F]{2}-){5}[0-9a-fA-F]{2}", line
        )
        if match:
            ip = match.group(1)
            if (
                ip.startswith(SUBNET)
                and not ip.endswith(".1")
                and not ip.endswith(".255")
            ):
                candidate_ips.append(ip)

    # Sort IPs numerically so DESK-01, DESK-02 follow IP order
    candidate_ips.sort(key=lambda ip: int(ip.split(".")[-1]))

    desktops = []
    with ThreadPoolExecutor(max_workers=20) as executor:
        results = list(executor.map(is_windows_desktop, candidate_ips))
        for ip, is_win in zip(candidate_ips, results):
            if is_win:
                desktops.append((ip, get_current_hostname(ip)))

    return desktops

def is_valid_hostname(name):
    """Validates NetBIOS/Windows hostname rules (1-15 chars, letters, digits, hyphens)."""
    return bool(re.match(r"^[a-zA-Z0-9-]{1,15}$", name)) and not name.startswith("-") and not name.endswith("-")

def rename_remote_desktop(ip, new_name, admin_user, admin_pass, reboot=False):
    reboot_flag = "-Restart" if reboot else ""
    # Escape single quotes in password safely for PowerShell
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
        status = "Rebooting now..." if reboot else "Will apply after reboot."
        print(f"[SUCCESS] {ip} -> '{new_name}' ({status})")
    else:
        err = result.stderr.strip().splitlines()[0] if result.stderr else "Unknown error"
        print(f"[FAILED]  {ip} -> '{new_name}': {err}")

def main():
    desktops = scan_desktops()
    if not desktops:
        print("No Windows desktops found on the network.")
        return

    print("\n--- Discovered Windows Desktops ---")
    for idx, (ip, name) in enumerate(desktops, start=1):
        print(f"{idx}. {ip:<15} | Current Hostname: {name}")

    print("\nOptions:")
    print("  [1] Bulk Auto-Name ALL desktops (e.g., DESK-01, DESK-02, ...)")
    print("  [2] Rename a single desktop")
    mode = input("\nChoose an option (1 or 2): ").strip()

    rename_plan = []

    if mode == "1":
        prefix = input("Enter prefix (default 'DESK-'): ").strip() or "DESK-"
        start_num_str = input("Starting number (default 1): ").strip()
        start_num = int(start_num_str) if start_num_str.isdigit() else 1

        for idx, (ip, old_name) in enumerate(desktops, start=start_num):
            new_name = f"{prefix}{idx:02d}"
            if not is_valid_hostname(new_name):
                print(f"Error: '{new_name}' exceeds 15 chars or has invalid characters.")
                return
            rename_plan.append((ip, old_name, new_name))

        print("\n--- Proposed Bulk Rename Plan ---")
        for ip, old_name, new_name in rename_plan:
            print(f"  {ip:<15} : {old_name:<18} ---> {new_name}")

        confirm = input("\nProceed with renaming all listed desktops? (y/n): ").strip().lower()
        if confirm != "y":
            print("Cancelled.")
            return

    elif mode == "2":
        choice = input("Enter desktop # to rename: ").strip()
        if choice.isdigit() and 1 <= int(choice) <= len(desktops):
            ip, old_name = desktops[int(choice) - 1]
            new_name = input(f"Enter new hostname for {ip} ({old_name}): ").strip()
            if not is_valid_hostname(new_name):
                print("Invalid hostname (max 15 chars, letters/numbers/hyphens only).")
                return
            rename_plan.append((ip, old_name, new_name))
        else:
            print("Invalid selection.")
            return
    else:
        print("Invalid option.")
        return

    admin_user = input("\nEnter Desktop Admin Username (e.g., Administrator): ").strip()
    admin_pass = getpass.getpass("Enter Desktop Admin Password (hidden): ")
    reboot_ans = input("Reboot desktop(s) immediately to apply? (y/n): ").strip().lower() == "y"

    print("\nApplying hostnames...")
    for ip, _, new_name in rename_plan:
        rename_remote_desktop(ip, new_name, admin_user, admin_pass, reboot_ans)

if __name__ == "__main__":
    main()
