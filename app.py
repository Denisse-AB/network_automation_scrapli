import os
import time
import threading
import yaml
from concurrent.futures import ThreadPoolExecutor
from flask import Flask, render_template, request, jsonify
from metrics import fetch_device_metrics
from scrapli_utils import get_session

app = Flask(__name__)

# Global in-memory store for the latest device metrics
METRICS_LOCK = threading.Lock()
LATEST_METRICS = {
    "devices": [],
    "total": 0,
    "up": "--",
    "down": "--",
    "ready": False,
}
POLL_INTERVAL = 5  # seconds between background polls


def load_devices():
    """Loads and expands variables in the YAML inventory."""
    with open("devices.yaml", "r") as f:
        expanded = os.path.expandvars(f.read())
        return yaml.safe_load(expanded)


def get_flattened_devices():
    """Flattens nested Routers/Switches into a single list."""
    inventory = load_devices()
    all_devices = []

    for category, device_group in inventory.items():
        if isinstance(device_group, dict):
            for dev_name, dev_config in device_group.items():
                dev_config["name"] = dev_name
                dev_config["category"] = category
                dev_config["ip"] = dev_config.get("host", "N/A")
                all_devices.append(dev_config)

    return all_devices


def poll_single_device(dev):
    metrics = fetch_device_metrics(dev)
    dev.update(metrics)
    dev.pop("auth_password", None)
    dev.pop("auth_secondary", None)
    return dev


def background_poller():
    """Continuously polls all devices in the background and updates LATEST_METRICS."""
    while True:
        try:
            devices = get_flattened_devices()
            with ThreadPoolExecutor(max_workers=max(1, len(devices))) as executor:
                updated_devices = list(
                    executor.map(poll_single_device, devices))

            payload = {
                "devices": updated_devices,
                "total": len(updated_devices),
                "up": sum(1 for d in updated_devices if d["status"] == "up"),
                "down": sum(1 for d in updated_devices if d["status"] == "down"),
                "ready": True,
            }

            with METRICS_LOCK:
                LATEST_METRICS.update(payload)

        except Exception as e:
            print(f"[Poller Error] {e}")

        time.sleep(POLL_INTERVAL)


@app.route("/")
def index():
    with METRICS_LOCK:
        if LATEST_METRICS["ready"]:
            return render_template(
                "index.html",
                devices=LATEST_METRICS["devices"],
                total_devices=LATEST_METRICS["total"],
                up_devices=LATEST_METRICS["up"],
                down_devices=LATEST_METRICS["down"],
            )

    # Fallback during the first 2-3 seconds right after server startup
    devices = get_flattened_devices()
    return render_template(
        "index.html",
        devices=devices,
        total_devices=len(devices),
        up_devices="--",
        down_devices="--",
    )


@app.route("/api/metrics")
def api_metrics():
    # Returns cached metrics from memory in <5ms
    with METRICS_LOCK:
        if LATEST_METRICS["ready"]:
            return jsonify(LATEST_METRICS)

    # If the very first poll hasn't finished yet, fall back to a live poll
    devices = get_flattened_devices()
    with ThreadPoolExecutor(max_workers=max(1, len(devices))) as executor:
        updated_devices = list(executor.map(poll_single_device, devices))

    return jsonify({
        "devices": updated_devices,
        "total": len(updated_devices),
        "up": sum(1 for d in updated_devices if d["status"] == "up"),
        "down": sum(1 for d in updated_devices if d["status"] == "down"),
        "ready": True,
    })


@app.route("/run", methods=["POST"])
def run():
    device_group = request.form.get("device_group")
    device_name = request.form.get("device_name")
    command = request.form.get("command")

    inventory = load_devices()

    try:
        device_params = inventory[device_group][device_name]
    except KeyError:
        return f"[ERROR] Device {device_group}/{device_name} not found."

    session = get_session(f"{device_group}_{device_name}", device_params)

    try:
        response = session.send_command(command)
        output = response.result
    except Exception as e:
        output = f"[ERROR] Command failed: {e}"

    return render_template(
        "results.html",
        device_group=device_group,
        device_name=device_name,
        command=command,
        output=output,
    )


if __name__ == "__main__":
    # Guard against Flask's debug reloader spawning two background threads
    if not app.debug or os.environ.get("WERKZEUG_RUN_MAIN") == "true":
        threading.Thread(target=background_poller, daemon=True).start()

    app.run(host="0.0.0.0", port=5000, debug=True)
