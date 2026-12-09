"""Codemagic-only iPad capture helpers; never change application source files."""

import argparse
import json
import os
from pathlib import Path
import platform
import re
import shlex
import struct
import subprocess
import tarfile
import tempfile
import time
import zipfile

SHOTS = ("01-home", "02-tabu", "03-charades", "04-undercover", "05-who-am-i")
SIZE = (2064, 2752)
ACCEPTED_SIZES = (SIZE, (2048, 2732))
SESSION_SECONDS = 15 * 60


def run(*args, **kwargs):
    return subprocess.run(args, check=True, text=True, capture_output=True, **kwargs).stdout


def write_json(path, data):
    path.write_text(json.dumps(data, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")


def paths(root):
    return root / "build/ipad_screenshots", root / "build/ipad-screenshot-source"


def png_size(path):
    with path.open("rb") as stream:
        header = stream.read(24)
    if len(header) != 24 or header[:8] != b"\x89PNG\r\n\x1a\n" or header[12:16] != b"IHDR":
        raise ValueError(f"Not a PNG: {path.name}")
    return struct.unpack(">II", header[16:24])


def validate_shots(output):
    state_file = output / "session.json"
    expected = tuple(json.loads(state_file.read_text())["expected_pixels"]) if state_file.exists() else None
    for name in SHOTS:
        file = output / f"{name}.png"
        if not file.is_file():
            raise ValueError(f"Missing screenshot: {name}.png")
        actual = png_size(file)
        if actual not in ACCEPTED_SIZES or (expected is not None and actual != expected):
            raise ValueError(f"Wrong size: {name}.png; expected {expected or ACCEPTED_SIZES}")
        expected = actual


def select_runtime(runtimes):
    choices = [r for r in runtimes if r.get("isAvailable") and
               r["identifier"].startswith("com.apple.CoreSimulator.SimRuntime.iOS-")]
    if not choices:
        raise ValueError("No installed iOS Simulator runtime. No runtime will be downloaded automatically.")
    return max(choices, key=lambda r: tuple(int(n) for n in r["version"].split(".")))


def model_family(value):
    """Normalize punctuation, but require both canonical name and ID to agree."""
    value = re.sub(r"[^a-z0-9]", "", value.lower())
    if "ipadpro" not in value:
        return None
    for chip in ("m4", "m5"):
        if "13inch" in value and chip in value:
            return chip
    for generation in ("6th", "5th", "4th", "3rd"):
        if "129inch" in value and generation + "generation" in value:
            return "12.9-" + generation
    return None


def runtime_number(version):
    parts = [int(n) for n in version.split(".")]
    parts = (parts + [0, 0])[:3]
    return (parts[0] << 16) | (parts[1] << 8) | parts[2]


def runtime_supported(device_type, runtime):
    number = runtime_number(runtime["version"])
    minimum = device_type.get("minRuntimeVersion", 0)
    maximum = device_type.get("maxRuntimeVersion", 0xFFFFFFFF)
    if "minRuntimeVersionString" in device_type:
        minimum = runtime_number(device_type["minRuntimeVersionString"])
    if "maxRuntimeVersionString" in device_type:
        maximum = runtime_number(device_type["maxRuntimeVersionString"])
    return minimum <= number <= maximum


def select_device(inventory):
    priorities = {name: rank for rank, name in enumerate(
        ("m4", "m5", "12.9-6th", "12.9-5th", "12.9-4th", "12.9-3rd"))}
    choices = []
    for device_type in inventory["devicetypes"]:
        identifier = device_type["identifier"]
        family = model_family(device_type.get("name", ""))
        if (family is None or family != model_family(identifier) or
                not identifier.startswith("com.apple.CoreSimulator.SimDeviceType.")):
            continue
        for runtime in inventory["runtimes"]:
            if (not runtime.get("isAvailable") or not runtime["identifier"].startswith(
                    "com.apple.CoreSimulator.SimRuntime.iOS-") or
                    not runtime_supported(device_type, runtime)):
                continue
            existing = [d for d in inventory["devices"].get(runtime["identifier"], [])
                        if d.get("isAvailable") and d.get("deviceTypeIdentifier") == identifier]
            existing.sort(key=lambda d: (d.get("state") != "Booted", d["udid"]))
            selected = existing[0] if existing else None
            key = (priorities[family], selected is None,
                   tuple(-int(n) for n in runtime["version"].split(".")))
            choices.append((key, device_type, runtime, selected, family))
    if not choices:
        raise ValueError("No compatible 13-inch M4/M5 or 12.9-inch iPad Pro (3rd-6th generation) "
                         "with an available iOS runtime. See simulator-inventory.json and inventory logs; "
                         "no runtime download or Flutter build was started.")
    _, device_type, runtime, existing, family = min(choices, key=lambda item: item[0])
    return device_type, runtime, existing, SIZE if family in ("m4", "m5") else ACCEPTED_SIZES[1]


def inventory_snapshot(output):
    inventory = {}
    for kind in ("devicetypes", "devices", "runtimes"):
        inventory[kind] = json.loads(run("xcrun", "simctl", "list", kind, "--json", timeout=30))[kind]
        print(f"SIMCTL {kind}:\n{json.dumps(inventory[kind], indent=2)}", flush=True)
    write_json(output / "simulator-inventory.json", inventory)
    return inventory


def resolve_source_commit(root, expected_commit):
    """Require an explicit full checkout SHA; never fetch or fall back to old code."""
    if not expected_commit or not re.fullmatch(r"[0-9a-fA-F]{40}", expected_commit):
        raise ValueError("A full 40-character source commit is required (--source-commit or CM_COMMIT). "
                         "Select the intended commit in Codemagic; no historical fallback is allowed.")
    expected_commit = expected_commit.lower()
    actual = run("git", "rev-parse", "--verify", "HEAD^{commit}", cwd=root).strip().lower()
    if actual != expected_commit:
        raise ValueError(f"Source commit mismatch: selected {expected_commit}, checkout {actual}. "
                         "Refusing to capture a different revision; no fetch/fallback will be attempted.")
    return actual


def prepare(root, source_commit=None):
    output, source = paths(root)
    if source.exists() or output.exists():
        raise ValueError("Screenshot working directory already exists; refusing to overwrite it.")
    output.mkdir(parents=True)
    # Persist all inventories even when model selection fails, before building.
    inventory = inventory_snapshot(output)
    device_type, runtime, existing, expected = select_device(inventory)
    identifier = device_type["identifier"]
    print(f"SELECTED: {device_type['name']} | {identifier} | {runtime['identifier']} | {expected}", flush=True)
    source_commit = resolve_source_commit(root, source_commit or os.environ.get("CM_COMMIT"))
    source.mkdir(parents=True)
    # Export the selected immutable checkout commit, never uncommitted/ignored files.
    with tempfile.TemporaryDirectory() as temporary:
        archive = Path(temporary) / "source.tar"
        run("git", "archive", "--format=tar", f"--output={archive}", source_commit, cwd=root)
        with tarfile.open(archive) as bundle:
            for member in bundle.getmembers():
                destination = (source / member.name).resolve()
                if (not destination.is_relative_to(source.resolve()) or
                        not (member.isfile() or member.isdir())):
                    raise ValueError("Unsafe source archive entry")
            # Entries are checked above, including all link/special file types.
            # Avoid extractall(filter=...), absent in older macOS Python versions.
            bundle.extractall(source)
    udid = existing["udid"] if existing else run(
        "xcrun", "simctl", "create", "Oynika Screenshots " + device_type["name"],
        identifier, runtime["identifier"], timeout=30).strip()
    if not existing or existing.get("state") != "Booted":
        run("xcrun", "simctl", "boot", udid, timeout=30)
    run("xcrun", "simctl", "bootstatus", udid, "-b", timeout=180)
    # Verify the actual framebuffer before spending minutes on Flutter build.
    probe = output / ".resolution-probe.png"
    run("xcrun", "simctl", "io", udid, "screenshot", "--type=png", str(probe), timeout=30)
    actual = png_size(probe)
    probe.unlink()
    if actual not in (expected, expected[::-1]):
        raise ValueError(f"Selected simulator framebuffer is {actual}, expected portrait {expected}; "
                         "no resize or Flutter build will be attempted. See inventory logs.")
    if actual == expected[::-1]:
        print("Existing simulator is landscape; rotate to portrait before taking the five captures.", flush=True)
    run("xcrun", "simctl", "ui", udid, "appearance", "light")
    run("xcrun", "simctl", "status_bar", udid, "override", "--time", "9:41",
        "--dataNetwork", "wifi", "--wifiMode", "active", "--wifiBars", "3",
        "--batteryState", "charged", "--batteryLevel", "100")
    write_json(output / "session.json", {
        "source_commit": source_commit, "udid": udid, "runtime": runtime["identifier"],
        "device_type": identifier, "device_name": device_type["name"],
        "reused_existing_device": existing is not None,
        "expected_pixels": expected, "mode": "simulator debug",
        "xcode": run("xcodebuild", "-version").strip(),
        "flutter": run("flutter", "--version").strip(),
    })
    print(f"Selected source ready: {source_commit}; simulator: {udid}", flush=True)


def desktop_helpers(root):
    desktop = Path.home() / "Desktop"
    desktop.mkdir(exist_ok=True)
    script = root / "tool/ipad_screenshots.py"
    for action in (*SHOTS, "finish"):
        command = "finish" if action == "finish" else f"capture --name {action}"
        helper = desktop / f"Oynika-{action}.command"
        helper.write_text(
            "#!/bin/bash\n" + f"python3 {shlex.quote(str(script))} {command} --root {shlex.quote(str(root))}\n"
            + "result=$?\nif [ $result -ne 0 ]; then read -r -p 'Capture failed. Press Enter to close.'; fi\nexit $result\n",
            encoding="utf-8",
        )
        helper.chmod(0o755)


def capture(root, name):
    output, _ = paths(root)
    state = json.loads((output / "session.json").read_text())
    if (output / "DONE").exists() or time.time() > state.get("deadline", 0):
        raise ValueError("Capture session is not active.")
    # Capture the simulator framebuffer, never the VNC desktop or window chrome.
    destination = output / f"{name}.png"
    temporary = output / f".{name}.png"
    run("xcrun", "simctl", "io", state["udid"], "screenshot", "--type=png", str(temporary))
    expected = tuple(state["expected_pixels"])
    if expected not in ACCEPTED_SIZES or png_size(temporary) != expected:
        temporary.unlink()
        raise ValueError(f"Expected portrait {expected}. Rotate Simulator to portrait, then retry.")
    temporary.replace(destination)
    print(f"Saved {destination} ({expected[0]} x {expected[1]})")


def finish(root):
    output, _ = paths(root)
    validate_shots(output)
    # Names and dimensions can be checked automatically; screen content needs human review.
    (output / "DONE").touch()
    print("Five PNG files validated. Session will close and publish artifacts shortly.")


def package(output):
    with zipfile.ZipFile(output.parent / "ipad_screenshots.zip", "w", zipfile.ZIP_DEFLATED) as bundle:
        for path in sorted(output.iterdir()):
            if path.suffix in (".png", ".json") and not path.name.startswith("."):
                bundle.write(path, path.name)


def session(root):
    output, source = paths(root)
    state = json.loads((output / "session.json").read_text())
    resolve_source_commit(root, state["source_commit"])
    app = source / "build/ios/iphonesimulator/Runner.app"
    if not app.is_dir():
        raise ValueError("Simulator .app is missing")
    # Do not forward production environment groups or extra Flutter build args.
    env = os.environ.copy()
    for key in ("DART_DEFINES", "FLUTTER_BUILD_ARGS", "FLUTTER_XCODE_CODE_SIGN_STYLE"):
        env.pop(key, None)
    desktop_helpers(root)
    run("open", "-a", "Simulator", "--args", "-CurrentDeviceUDID", state["udid"])
    log_path = source / "simulator-session.log"
    process = None
    outcome = "failed"
    try:
        with log_path.open("w") as log:
            # Keep Flutter attached: debug simulator launch does not rely on standalone launch.
            process = subprocess.Popen([
                "flutter", "run", "--debug", "--no-pub", "-d", state["udid"],
                f"--use-application-binary={app}",
            ], cwd=source, env=env, stdin=subprocess.PIPE, stdout=log, stderr=subprocess.STDOUT)
            state["deadline"] = time.time() + SESSION_SECONDS
            write_json(output / "session.json", state)
            print("VNC READY: open Simulator. Desktop Oynika-01..05 helpers capture PNGs.\n"
                  "Use Oynika-finish.command after reviewing all five images.\n"
                  "Session waits up to 15 minutes; finishes immediately on confirmation.", flush=True)
            while not (output / "DONE").exists():
                if process.poll() is not None:
                    raise RuntimeError("Flutter simulator process exited; inspect the live build step.")
                if time.time() >= state["deadline"]:
                    raise TimeoutError("15-minute screenshot window ended. Partial PNGs will be retained.")
                time.sleep(2)
            validate_shots(output)
            log.flush()
            content = log_path.read_text(errors="replace")
            overflow = any(marker in content for marker in
                           ("A RenderFlex overflowed", "EXCEPTION CAUGHT BY RENDERING LIBRARY"))
            if overflow:
                raise RuntimeError("Rendering overflow reported; screenshots require review.")
            outcome = "captured; manual visual review still required"
    finally:
        if process is not None and process.poll() is None:
            process.terminate()
            try:
                process.wait(timeout=10)
            except subprocess.TimeoutExpired:
                process.kill()
                process.wait()
        try:
            subprocess.run(["xcrun", "simctl", "shutdown", state["udid"]],
                           capture_output=True, timeout=20)
        except subprocess.TimeoutExpired:
            print("Simulator shutdown exceeded 20s; continuing artifact collection.", flush=True)
        # Persist native dependency resolution, which is not pinned by the Dart lockfile.
        lock = source / "ios/Podfile.lock"
        write_json(output / "result.json", {
            "result": outcome, "source_commit": state["source_commit"],
            "captured": [name for name in SHOTS if (output / f"{name}.png").exists()],
            "podfile_lock": lock.read_text() if lock.exists() else None,
            "note": "Simulator capture only; no signing, IPA, TestFlight or App Store upload.",
        })
        package(output)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("action", choices=("prepare", "session", "capture", "finish"))
    parser.add_argument("--root", type=Path, required=True)
    parser.add_argument("--name", choices=SHOTS)
    parser.add_argument("--source-commit", help="Full selected checkout SHA; prepare only, defaults to CM_COMMIT")
    args = parser.parse_args()
    if platform.system() != "Darwin":
        parser.error("Execution requires the Codemagic macOS builder; Windows is for static checks only.")
    if args.action == "capture":
        if not args.name:
            parser.error("capture requires --name")
        capture(args.root.resolve(), args.name)
    elif args.action == "prepare":
        prepare(args.root.resolve(), args.source_commit)
    else:
        globals()[args.action](args.root.resolve())


if __name__ == "__main__":
    main()
