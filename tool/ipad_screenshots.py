"""Codemagic-only iPad capture helpers; never change application source files."""

import argparse
import json
import os
from pathlib import Path
import platform
import shlex
import struct
import subprocess
import tarfile
import tempfile
import time
import zipfile

SOURCE_COMMIT = "8eba67423fe6d95bd666917f7f71f76bfe0a5c9b"
DEVICE_TYPE = "com.apple.CoreSimulator.SimDeviceType.iPad-Pro-13-inch-M4"
DEVICE_NAME = "Oynika Screenshots iPad Pro 13-inch (M4)"
SHOTS = ("01-home", "02-tabu", "03-charades", "04-undercover", "05-who-am-i")
SIZE = (2064, 2752)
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
    for name in SHOTS:
        file = output / f"{name}.png"
        if not file.is_file() or png_size(file) != SIZE:
            raise ValueError(f"Missing or wrong size: {name}.png; expected {SIZE}")


def select_runtime(runtimes):
    choices = [r for r in runtimes if r.get("isAvailable") and
               r["identifier"].startswith("com.apple.CoreSimulator.SimRuntime.iOS-")]
    if not choices:
        raise ValueError("No installed iOS Simulator runtime. No runtime will be downloaded automatically.")
    return max(choices, key=lambda r: tuple(int(n) for n in r["version"].split(".")))


def prepare(root):
    output, source = paths(root)
    if source.exists() or output.exists():
        raise ValueError("Screenshot working directory already exists; refusing to overwrite it.")
    # Fail early rather than spend minutes building for the wrong device.
    types = json.loads(run("xcrun", "simctl", "list", "devicetypes", "--json"))["devicetypes"]
    if not any(d["identifier"] == DEVICE_TYPE for d in types):
        raise ValueError("iPad Pro 13-inch (M4) simulator device type is unavailable.")
    runtime = select_runtime(json.loads(run("xcrun", "simctl", "list", "runtimes", "--json"))["runtimes"])
    try:
        run("git", "cat-file", "-e", f"{SOURCE_COMMIT}^{{commit}}", cwd=root)
    except subprocess.CalledProcessError:
        run("git", "fetch", "--depth=1", "origin", SOURCE_COMMIT, cwd=root)
    source.mkdir(parents=True)
    output.mkdir(parents=True)
    # Export only the approved commit, not the workflow checkout's working tree.
    with tempfile.TemporaryDirectory() as temporary:
        archive = Path(temporary) / "source.tar"
        run("git", "archive", "--format=tar", f"--output={archive}", SOURCE_COMMIT, cwd=root)
        with tarfile.open(archive) as bundle:
            for member in bundle.getmembers():
                destination = (source / member.name).resolve()
                if (not destination.is_relative_to(source.resolve()) or
                        not (member.isfile() or member.isdir())):
                    raise ValueError("Unsafe source archive entry")
            # Entries are checked above, including all link/special file types.
            # Avoid extractall(filter=...), absent in older macOS Python versions.
            bundle.extractall(source)
    udid = run("xcrun", "simctl", "create", DEVICE_NAME, DEVICE_TYPE, runtime["identifier"]).strip()
    run("xcrun", "simctl", "boot", udid)
    run("xcrun", "simctl", "bootstatus", udid, "-b", timeout=180)
    run("xcrun", "simctl", "ui", udid, "appearance", "light")
    run("xcrun", "simctl", "status_bar", udid, "override", "--time", "9:41",
        "--dataNetwork", "wifi", "--wifiMode", "active", "--wifiBars", "3",
        "--batteryState", "charged", "--batteryLevel", "100")
    write_json(output / "session.json", {
        "source_commit": SOURCE_COMMIT, "udid": udid, "runtime": runtime["identifier"],
        "device_type": DEVICE_TYPE, "expected_pixels": SIZE, "mode": "simulator debug",
        "xcode": run("xcodebuild", "-version").strip(),
        "flutter": run("flutter", "--version").strip(),
    })
    print(f"Pinned source ready: {SOURCE_COMMIT}; simulator: {udid}", flush=True)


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
    if png_size(temporary) != SIZE:
        temporary.unlink()
        raise ValueError("Expected portrait 2064 x 2752. Rotate Simulator to portrait, then retry.")
    temporary.replace(destination)
    print(f"Saved {destination} ({SIZE[0]} x {SIZE[1]})")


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
        subprocess.run(["xcrun", "simctl", "shutdown", state["udid"]], capture_output=True)
        # Persist native dependency resolution for this run; it was not locked in the old commit.
        lock = source / "ios/Podfile.lock"
        write_json(output / "result.json", {
            "result": outcome, "source_commit": SOURCE_COMMIT,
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
    args = parser.parse_args()
    if platform.system() != "Darwin":
        parser.error("Execution requires the Codemagic macOS builder; Windows is for static checks only.")
    if args.action == "capture":
        if not args.name:
            parser.error("capture requires --name")
        capture(args.root.resolve(), args.name)
    else:
        globals()[args.action](args.root.resolve())


if __name__ == "__main__":
    main()
