import os
import re
import shutil
import subprocess
from typing import Dict


def run_command(args: list[str], timeout: int = 10) -> str:
    try:
        result = subprocess.run(
            args,
            capture_output=True,
            text=True,
            timeout=timeout,
            check=True,
        )
        return result.stdout
    except Exception:
        return ""


def get_phone_status_text() -> str:
    lines = []
    
    # Battery check via termux if available
    if shutil.which("termux-battery-status"):
        try:
            res = subprocess.run(
                ["termux-battery-status"],
                capture_output=True,
                text=True,
                timeout=5,
                check=True,
            )
            import json
            bat = json.loads(res.stdout)
            lines.append(f"🔋 Battery: {bat.get('percentage')}% {bat.get('status')}")
        except Exception:
            pass
    else:
        lines.append("🔋 Battery: N/A (non-Termux environment)")

    # RAM
    try:
        mem: Dict[str, int] = {}
        if os.path.exists("/proc/meminfo"):
            with open("/proc/meminfo", "r", encoding="utf-8") as file:
                for line in file:
                    key, _, rest = line.partition(":")
                    mem[key] = int(rest.split()[0]) * 1024
            mem_total = mem.get("MemTotal", 0)
            mem_available = mem.get("MemAvailable", mem.get("MemFree", 0))
            mem_used = mem_total - mem_available
            if mem_total > 0:
                lines.append(f"💾 RAM: {mem_used / 1024 / 1024 / 1024:.1f} / {mem_total / 1024 / 1024 / 1024:.1f} GB")
    except Exception:
        pass

    # Disk
    try:
        disk = shutil.disk_usage(os.path.expanduser("~"))
        lines.append(f"💽 Disk: {disk.used / 1024 / 1024 / 1024:.1f} / {disk.total / 1024 / 1024 / 1024:.1f} GB")
    except Exception:
        pass

    # Uptime / Load
    uptime_output = run_command(["uptime"])
    if uptime_output:
        load_match = re.search(r"load average:\s*(.+?)\s*$", uptime_output)
        if load_match:
            lines.append(f"⚙️ Load: {load_match.group(1)}")

    if not lines:
        return "📱 Hardware Status: System metrics unavailable."
    return "\n".join(lines)
