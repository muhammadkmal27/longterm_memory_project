"""Desktop and Audio Notification Module for Trade Alerts."""

import subprocess
import winsound
import time
from datetime import datetime

def play_alert_sound(frequency: int = 1000, duration_ms: int = 600) -> None:
    """Play alert sound through Windows audio system."""
    try:
        # High-pitch beep pattern to catch trader's attention
        for _ in range(3):
            winsound.Beep(frequency, duration_ms)
            time.sleep(0.1)
    except Exception:
        try:
            # Fallback to system exclamation sound
            winsound.MessageBeep(winsound.MB_ICONEXCLAMATION)
        except Exception:
            pass

def send_desktop_notification(title: str, message: str, sound: bool = True) -> None:
    """Trigger a native Windows notification toast and console alert."""
    timestamp = datetime.now().strftime("%H:%M:%S")
    banner = f"\n{'='*60}\n🚨 [ISYARAT BELIAN SAHAM - {timestamp}]\n{title.upper()}\n{message}\n{'='*60}\n"
    print(banner)

    # Trigger Windows PowerShell Balloon / Toast Notification
    ps_cmd = (
        f"[reflection.assembly]::loadwithpartialname('System.Windows.Forms');"
        f"$notify = new-object system.windows.forms.notifyicon;"
        f"$notify.icon = [system.drawing.systemicons]::Information;"
        f"$notify.visibletotaskbar = $true;"
        f"$notify.visible = $true;"
        f"$notify.showballoontip(10000, '{title}', '{message}', [system.windows.forms.tooltipicon]::Info);"
    )
    try:
        subprocess.run(["powershell", "-Command", ps_cmd], capture_output=True, timeout=5)
    except Exception:
        pass

    if sound:
        play_alert_sound()

if __name__ == "__main__":
    send_desktop_notification("PWRWELL (0217)", "Setup Terkena Aras Kemasukan! Sedia Masuk!")
