"""Local, USB-only Pixel test harness. Python 3.10+, standard library."""
import argparse
import hashlib
import json
from pathlib import Path
import re
import subprocess
import sys
import uuid

class TestError(Exception):
    pass

def require(condition, message):
    if not condition:
        raise TestError(message)

def run(argv, timeout=30):
    try:
        p = subprocess.run(argv, capture_output=True, text=True,
                           encoding="utf-8", errors="replace", timeout=timeout,
                           shell=False)
    except (OSError, subprocess.TimeoutExpired):
        raise TestError("Command unavailable or timed out") from None
    require(p.returncode == 0, "Command failed (raw output withheld)")
    return p.stdout

def executable(value):
    p = Path(value)
    require(p.is_absolute() and p.is_file(), "Executable must be an existing absolute path")
    return str(p)

def checked_file(value, sha):
    p = Path(value)
    require(p.is_absolute() and p.is_file() and p.suffix.lower() == ".apk",
            "APK must be an existing absolute .apk path")
    require(re.fullmatch(r"[0-9a-fA-F]{64}", sha), "Invalid SHA256")
    h = hashlib.sha256()
    with p.open("rb") as f:
        for chunk in iter(lambda: f.read(1024 * 1024), b""):
            h.update(chunk)
    require(h.hexdigest() == sha.lower(), "APK SHA256 mismatch")
    return str(p)

def package_name(value):
    require(re.fullmatch(r"[A-Za-z][A-Za-z0-9_]*(\.[A-Za-z][A-Za-z0-9_]*)+", value),
            "Invalid package name")
    return value

class PixelLab:
    def __init__(self, config, runner=run):
        self.config = config
        self.run = runner
        self.adb = executable(config["adb_path"])
        self.serial = config["device_serial"]
        require(re.fullmatch(r"[A-Za-z0-9_-]{4,128}", self.serial)
                and not self.serial.startswith("emulator-"), "Invalid physical USB serial")

    def device(self, *args, timeout=30):
        return self.run([self.adb, "-s", self.serial, *args], timeout)

    def preflight(self):
        lines = self.run([self.adb, "devices", "-l"], 30).splitlines()
        matches = [line.split() for line in lines if line.split()
                   and line.split()[0] == self.serial]
        require(len(matches) == 1 and len(matches[0]) >= 2
                and matches[0][1] == "device", "Configured device absent, offline or unauthorized")
        require(self.run([self.adb, "-d", "get-serialno"], 30).strip() == self.serial,
                "Exactly one matching physical USB device required")
        require(self.device("get-state").strip() == "device", "Device unavailable")
        maker = self.device("shell", "getprop", "ro.product.manufacturer").strip()
        model = self.device("shell", "getprop", "ro.product.model").strip()
        require(maker.lower() == "google" and model.startswith("Pixel")
                and model == self.config["expected_model"], "Unexpected device manufacturer/model")
        sdk = self.device("shell", "getprop", "ro.build.version.sdk").strip()
        require(sdk.isdecimal(), "Invalid Android SDK response")
        battery = self.device("shell", "dumpsys", "battery")
        level = re.search(r"^\s*level:\s*(\d+)\s*$", battery, re.M)
        temp = re.search(r"^\s*temperature:\s*(-?\d+)\s*$", battery, re.M)
        report = {"status": "passed", "mode": "preflight", "model": model,
                  "sdk": int(sdk), "usb": True,
                  "battery_percent": int(level.group(1)) if level else None,
                  "battery_celsius": int(temp.group(1))/10 if temp else None}
        return report

    def app_smoke(self):
        # Only explicitly approved local APKs; no remote downloading or APK input.
        cfg = self.config
        app = checked_file(cfg["apk_path"], cfg["apk_sha256"])
        test = checked_file(cfg["test_apk_path"], cfg["test_apk_sha256"])
        pkg = package_name(cfg["app_package"])
        test_pkg = package_name(cfg["test_package"])
        require(test_pkg != pkg, "App and test package must differ")
        aapt = executable(cfg["aapt_path"])
        for path, expected in ((app, pkg), (test, test_pkg)):
            out = self.run([aapt, "dump", "badging", path], 60)
            require(re.search(r"^package: name='" + re.escape(expected) + r"'", out, re.M),
                    "APK package mismatch")
        # Recheck USB immediately before installing.
        report = self.preflight()
        run_id = uuid.uuid4().hex
        for path in (app, test):
            result = self.device("install", "-r", path, timeout=180)
            require(re.search(r"^Success\s*$", result, re.M), "APK installation failed")
        out = self.device("shell", "am", "instrument", "-w", "-r",
                          "-e", "pixelLabRunId", run_id,
                          test_pkg + "/androidx.test.runner.AndroidJUnitRunner", timeout=1800)
        count = re.search(r"OK \((\d+) tests?\)", out)
        require(count and int(count.group(1)) > 0
                and re.search(r"^INSTRUMENTATION_CODE: -1\s*$", out, re.M)
                and not re.search(r"FAILURES!!!|INSTRUMENTATION_FAILED|INSTRUMENTATION_ABORTED|shortMsg=|^INSTRUMENTATION_STATUS_CODE: -[12]\s*$", out, re.M),
                "Instrumentation failed or no tests executed")
        report.update(mode="app-smoke", tests=int(count.group(1)),
                      status="passed", generation_verified=False)
        return report

def load_config(path):
    p = Path(path)
    require(p.is_absolute() and p.is_file(), "Config must be an existing absolute path")
    return json.loads(p.read_text(encoding="utf-8-sig"))

def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--config", required=True)
    parser.add_argument("--mode", choices=("preflight", "app-smoke"), default="preflight")
    args = parser.parse_args()
    try:
        lab = PixelLab(load_config(args.config))
        report = lab.preflight() if args.mode == "preflight" else lab.app_smoke()
        print(json.dumps(report, ensure_ascii=True))
        return 0
    except TestError as exc:
        print(json.dumps({"status": "failed", "error": str(exc)}))
    except (KeyError, ValueError, TypeError, OSError):
        print(json.dumps({"status": "failed", "error": "Invalid configuration or local file"}))
    return 1

if __name__ == "__main__":
    sys.exit(main())
