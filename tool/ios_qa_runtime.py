"""Use the existing Codemagic CLI's verified Python environment; never install tools."""

import argparse
from contextlib import redirect_stderr, redirect_stdout
import importlib
import importlib.metadata
import json
import logging
import os
from pathlib import Path
import platform
import re
import shlex
import shutil
import subprocess
import sys
import tempfile

MODULE_ROOTS = frozenset(("codemagic", "jwt", "requests", "urllib3", "cryptography", "packaging",
                          "yaml", "PIL", "pydantic", "lxml", "dateutil", "typing_extensions",
                          "certifi", "charset_normalizer", "idna", "asn1crypto", "cffi", "pycparser"))
TARGETS = {
    "diagnostic": ("ios-denied-qa-apple-diagnostic", "ios_qa_apple_diagnostic.py", "ios_qa_apple_diagnostic/apple-diagnostic-report.json"),
    "upload": ("ios-denied-qa-upload", "ios_qa_upload.py", "ios_qa_upload/upload-report.json"),
}
VERSION = r"\d+\.\d+(?:\.\d+)?(?:[a-z]+\d+)?"


class RuntimeCheckError(ValueError):
    def __init__(self, reason):
        self.reason = reason
        super().__init__("QA runtime verification stopped.")


def require(condition, reason):
    if not condition:
        raise RuntimeCheckError(reason)


def safe_missing_module(error):
    name = getattr(error, "name", None)
    if isinstance(name, str) and re.fullmatch(r"[A-Za-z_][A-Za-z0-9_.]{0,149}", name) and name.split(".")[0] in MODULE_ROOTS:
        return name
    return "UNRECOGNIZED_REDACTED"


def parse_cli_version(stdout, stderr=b""):
    require(len(stdout) + len(stderr) <= 16384, "CLI_VERSION_OUTPUT_LIMIT")
    text = (stdout + b"\n" + stderr).decode("utf-8", errors="replace")
    text = re.sub(r"\x1b\[[0-?]*[ -/]*[@-~]", "", text)
    matches = []
    for line in text.splitlines():
        match = re.fullmatch(r"app-store-connect\s+(" + VERSION + r")", line.strip())
        if match:
            matches.append(match[1])
    require(len(matches) == 1, "CLI_VERSION_FORMAT_UNKNOWN")
    return matches[0]


class NullOutput:
    def write(self, value): return len(value)
    def flush(self): pass


def probe():
    result = {"status": "FAIL", "python": platform.python_version(), "sdk_distribution_version": None,
              "missing_module": None, "exception_class": None}
    logging.disable(logging.CRITICAL)
    try:
        with redirect_stdout(NullOutput()), redirect_stderr(NullOutput()):
            for module in ("codemagic", "codemagic.apple", "codemagic.utilities.auditing"):
                importlib.import_module(module)
            value = importlib.metadata.version("codemagic-cli-tools")
            require(bool(re.fullmatch(VERSION, value)), "SDK_VERSION_FORMAT_UNKNOWN")
            result["sdk_distribution_version"] = value
        result["status"] = "PASS"
    except Exception as error:
        name = type(error).__name__
        result["exception_class"] = name if re.fullmatch(r"[A-Za-z_][A-Za-z0-9_]{0,63}", name) else "REDACTED"
        if isinstance(error, ModuleNotFoundError):
            result["missing_module"] = safe_missing_module(error)
        if isinstance(error, RuntimeCheckError): result["reason"] = error.reason
    return result


def clean_environment(env, *, credentials=False):
    if credentials:
        return {k: v for k, v in env.items() if k not in ("PYTHONPATH", "PYTHONHOME", "PYTHONSTARTUP", "PYTHONINSPECT")}
    return {k: env[k] for k in ("PATH", "HOME", "TMPDIR", "LANG", "LC_ALL", "DEVELOPER_DIR") if k in env}


def run(command, env, *, cwd=None, timeout=30):
    # All command output is captured and discarded unless it is a constrained JSON/version protocol.
    return subprocess.run(command, env=env, cwd=cwd, capture_output=True, timeout=timeout)


def probe_interpreter(interpreter, env):
    with tempfile.TemporaryDirectory(prefix="oynika-python-probe-") as empty:
        result = run([str(interpreter), "-I", str(Path(__file__).absolute()), "--probe"],
                     clean_environment(env), cwd=empty)
    require(result.returncode == 0 and len(result.stdout) <= 4096, "INTERPRETER_PROBE_FAILED")
    value = json.loads(result.stdout)
    require(isinstance(value, dict) and value.get("status") in ("PASS", "FAIL")
            and isinstance(value.get("python"), str) and re.fullmatch(VERSION, value["python"]), "PROBE_FORMAT_INVALID")
    # Reconstruct a whitelist rather than persisting arbitrary child output.
    result = {"status": value["status"], "python": value["python"],
              "sdk_distribution_version": value.get("sdk_distribution_version") if isinstance(value.get("sdk_distribution_version"), str)
              and re.fullmatch(VERSION, value["sdk_distribution_version"]) else None}
    for key in ("exception_class", "missing_module"):
        item = value.get(key)
        if item is not None:
            if key == "missing_module":
                item = safe_missing_module(ModuleNotFoundError(name=item))
            else:
                item = item if isinstance(item, str) and re.fullmatch(r"[A-Za-z_][A-Za-z0-9_]{0,63}", item) else "REDACTED"
            result[key] = item
    return result


def cli_interpreter(entrypoint, root, env):
    # Resolve the CLI symlink, but preserve the Python executable's venv path when launching it.
    entrypoint = Path(entrypoint).resolve(strict=True)
    require(entrypoint.is_file() and entrypoint.stat().st_size <= 65536
            and not entrypoint.is_relative_to(root), "CLI_ENTRYPOINT_UNTRUSTED")
    with entrypoint.open("rb") as source:
        first = source.readline(1025)
    require(len(first) <= 1024 and first.startswith(b"#!"), "CLI_ENTRYPOINT_UNSUPPORTED")
    parts = shlex.split(first[2:].decode("utf-8").strip())
    if parts and parts[0] == "/usr/bin/env":
        require(len(parts) == 2 and bool(re.fullmatch(r"python(?:3(?:\.\d+)?)?", parts[1])), "CLI_ENV_SHEBANG_UNSUPPORTED")
        interpreter = shutil.which(parts[1], path=env.get("PATH"))
        require(interpreter is not None, "CLI_PYTHON_NOT_FOUND")
        kind = "env-python-shebang"
    else:
        require(len(parts) == 1, "CLI_ENTRYPOINT_UNSUPPORTED")
        interpreter = parts[0]
        kind = "absolute-python-shebang"
    python = Path(interpreter)
    require(python.is_absolute() and bool(re.fullmatch(r"python(?:3(?:\.\d+)?)?", python.name))
            and python.is_file() and os.access(python, os.X_OK)
            and not python.resolve().is_relative_to(root), "CLI_PYTHON_UNTRUSTED")
    return python, kind


CHILD = """import pathlib, runpy, sys
root = pathlib.Path(sys.argv[1]).resolve()
targets = {'diagnostic': 'ios_qa_apple_diagnostic.py', 'upload': 'ios_qa_upload.py'}
target = root / 'tool' / targets[sys.argv[2]]
sys.path.insert(0, str(root / 'tool'))
sys.argv = [str(target), '--root', str(root)]
runpy.run_path(str(target), run_name='__main__')
"""


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--root", type=Path, required=True)
    parser.add_argument("--task", choices=tuple(TARGETS), required=True)
    args = parser.parse_args()
    root = args.root.resolve()
    output = root / "build" / ("ios_qa_apple_diagnostic" if args.task == "diagnostic" else "ios_qa_upload")
    output.mkdir(parents=True, exist_ok=True)
    report = {"status": "FAIL", "stage": "preflight", "task": args.task,
              "environment_installed": False, "application_build_performed": False,
              "upload_performed_by_bootstrap": False}
    try:
        env = dict(os.environ)
        require(platform.system() == "Darwin", "MACOS_REQUIRED")
        require(env.get("CM_BRANCH") == "qa/ios-denied-ads" and env.get("CM_TRIGGER_SOURCE") == "api"
                and env.get("CM_WORKFLOW_NAME") == TARGETS[args.task][0], "WORKFLOW_SCOPE_MISMATCH")
        require((root / "tool" / TARGETS[args.task][1]).is_file(), "APPROVED_TARGET_MISSING")
        report["stage"] = "cli-discovery"
        executable = shutil.which("app-store-connect", path=env.get("PATH"))
        require(executable is not None, "CLI_NOT_FOUND")
        python, kind = cli_interpreter(executable, root, env)
        report["entrypoint_kind"] = kind
        report["same_interpreter_path_as_launcher"] = os.path.abspath(python) == os.path.abspath(sys.executable)
        report["stage"] = "cli-version"
        result = run([str(Path(executable).resolve()), "--version"], clean_environment(env), timeout=15)
        require(result.returncode == 0, "CLI_VERSION_FAILED")
        report["cli_version"] = parse_cli_version(result.stdout, result.stderr)
        report["stage"] = "python-sdk-probes"
        report["launcher_python"] = probe_interpreter(Path(sys.executable), env)
        report["cli_python"] = probe_interpreter(python, env)
        selected = report["cli_python"]
        require(selected["status"] == "PASS", "CLI_PYTHON_SDK_UNAVAILABLE")
        require(selected["sdk_distribution_version"] == report["cli_version"], "CLI_SDK_VERSION_MISMATCH")
        numbers = tuple(int(n) for n in selected["python"].split("."))
        require(numbers[0] == 3 and numbers >= (3, 11), "CLI_PYTHON_VERSION_UNSUPPORTED")
        report["stage"] = "approved-child"
        child = run([str(python), "-I", "-c", CHILD, str(root), args.task],
                    clean_environment(env, credentials=True), cwd=root, timeout=600)
        report["child_exit_code"] = child.returncode
        report["child_report_available"] = (root / "build" / TARGETS[args.task][2]).is_file()
        require(child.returncode == 0, "CHILD_FAILED_INSPECT_SAFE_REPORT")
        require(report["child_report_available"], "CHILD_REPORT_MISSING")
        report.update(status="PASS", stage="complete")
    except Exception as error:
        report["exception_class"] = type(error).__name__ if re.fullmatch(r"[A-Za-z_][A-Za-z0-9_]{0,63}", type(error).__name__) else "REDACTED"
        if isinstance(error, RuntimeCheckError): report["reason"] = error.reason
        if isinstance(error, ModuleNotFoundError): report["missing_module"] = safe_missing_module(error)
    finally:
        (output / "runtime-bootstrap-report.json").write_text(json.dumps(report, indent=2) + "\n", encoding="utf-8")
    print("QA runtime bootstrap: " + report["status"] + "; " + report["stage"])
    return 0 if report["status"] == "PASS" else 1


if __name__ == "__main__":
    if sys.argv[1:] == ["--probe"]:
        print(json.dumps(probe()))
    else:
        raise SystemExit(main())
