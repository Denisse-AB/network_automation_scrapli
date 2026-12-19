import re
from scrapli.exceptions import ScrapliException
from scrapli_utils import get_session, get_device_lock

COMMANDS = [
    "show version | include uptime",
    "show processes cpu | include CPU utilization",
    "show processes memory | include Processor",
    "show ip interface brief",
]


def fetch_device_metrics(device_config):
    metrics = {
        "ip": device_config.get("host", "N/A"),
        "status": "down",
        "cpu": "N/A",
        "memory": "N/A",
        "interfaces_down": "N/A",
        "uptime": "N/A"
    }

    device_key = f"{device_config['category']}_{device_config['name']}"
    lock = get_device_lock(device_key)

    with lock:
        try:
            conn = get_session(device_key, device_config)
            try:
                responses = conn.send_commands(COMMANDS)
            except Exception:
                # Session dropped mid-flight; force a fresh reconnect once
                conn = get_session(device_key, device_config, force_new=True)
                responses = conn.send_commands(COMMANDS)

            metrics["status"] = "up"

            # 0: Uptime
            uptime_match = re.search(
                r"uptime is\s+(.*)", responses[0].result, re.IGNORECASE)
            if uptime_match:
                metrics["uptime"] = uptime_match.group(1).strip()

            # 1: CPU %
            cpu_match = re.search(
                r"five seconds:\s*(\d+)%", responses[1].result)
            if cpu_match:
                metrics["cpu"] = f"{cpu_match.group(1)}%"

            # 2: Memory %
            mem_match = re.search(
                r"Total:\s*(\d+)\s+Used:\s*(\d+)", responses[2].result)
            if mem_match:
                total_bytes = int(mem_match.group(1))
                used_bytes = int(mem_match.group(2))
                if total_bytes > 0:
                    metrics["memory"] = f"{round((used_bytes / total_bytes) * 100, 1)}%"

            # 3: Interfaces Down
            down_count = len(re.findall(
                r"\bdown\b", responses[3].result, re.IGNORECASE))
            metrics["interfaces_down"] = down_count

        except ScrapliException:
            metrics["status"] = "down"

    return metrics
