import os
import sys

def prep_pi_card(boot_path, station_number, wifi_ssid, wifi_password):
    if not os.path.exists(boot_path):
        print(f"Error: Path {boot_path} not found. Is the SD card mounted?")
        return False
    
    hostname = f"lab-pi-{int(station_number):02d}"
    print(f"\n[*] Prepping card for station: {hostname}")

    # 1. Write the custom hostname deployment flag
    # Custom script that the Pi's /etc/rc.local can read on first boot to change its name
    try:
        with open(os.path.join(boot_path, "hostname.txt"), "w") as f:
            f.write(hostname)
        print(f" -> Set target hostname flag to: {hostname}")
        
        # 2. Pre-configure wireless network via NetworkManager (Bookworm standard)
        # We create a pre-configured connection file structure
        nm_dir = os.path.join(boot_path, "network-config")
        # For completely frictionless native flashing, standard user-data files can be used
        with open(os.path.join(boot_path, "user-data"), "w") as f:
            f.write(f"#cloud-config\n")
            f.write(f"hostname: {hostname}\n")
            f.write(f"chpasswd:\n  list: |\n    pi:raspberry\n  expire: False\n")
            
        print(" -> user-data configuration generated.")
        return True
        
    except Exception as e:
        print(f"Error writing to card: {e}")
        return False

if __name__ == "__main__":
    print("=== Raspberry Pi Lab Deployment Card Prepper ===")
    # Example paths: Windows 'E:\\', Mac '/Volumes/bootfs', Linux '/media/user/bootfs'
    card_path = input("Enter the path to the mounted BOOT partition: ").strip()
    station = input("Enter Station Number (e.g., 1, 2, 15): ").strip()
    
    prep_pi_card(card_path, station, "Lab_Network_SSID", "Lab_Password_2026")
