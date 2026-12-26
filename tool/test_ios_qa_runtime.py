"""Offline interpreter-discovery regressions. Never installs, uploads or calls Apple."""
import copy
from contextlib import redirect_stdout
import importlib.util
import io
import json
import os
from pathlib import Path
import subprocess
import sys
import tempfile
from types import SimpleNamespace
import unittest
from unittest.mock import patch

spec = importlib.util.spec_from_file_location("qa_runtime", Path(__file__).with_name("ios_qa_runtime.py"))
runtime = importlib.util.module_from_spec(spec)
spec.loader.exec_module(runtime)
SECRET = "SYNTHETIC_CREDENTIAL_MUST_NOT_APPEAR"


def expected_workflow(name, config):
    """Allow only the two exact, reviewed workflow mutations; compare everything else."""
    result = copy.deepcopy(config)
    tasks = {"ios-denied-qa-upload": ("upload", "ios_qa_upload", "ios_qa_upload"),
             "ios-denied-qa-apple-diagnostic": ("diagnostic", "ios_qa_apple_diagnostic", "ios_qa_apple_diagnostic")}
    if name in tasks:
        task, script, folder = tasks[name]
        old = 'python3 tool/' + script + '.py --root "$CM_BUILD_DIR"'
        new = 'python3 tool/ios_qa_runtime.py --root "$CM_BUILD_DIR" --task ' + task
        body = result["scripts"][0]["script"]
        if old in body:
            result["scripts"][0]["script"] = body.replace(old, new)
        artifact = "build/" + folder + "/runtime-bootstrap-report.json"
        if artifact not in result["artifacts"]:
            result["artifacts"].append(artifact)
    return result


class RuntimeTests(unittest.TestCase):
    def test_official_two_line_version_stdout_stderr_and_ansi(self):
        for stdout, stderr in ((b"AppStoreConnect installed at /private/tool\napp-store-connect 0.70.0\n", b""),
                               (b"", b"AppStoreConnect installed at /private/tool\napp-store-connect 0.70.0\n"),
                               (b"\x1b[32mapp-store-connect 0.70.0\x1b[0m\n", b"")):
            self.assertEqual(runtime.parse_cli_version(stdout, stderr), "0.70.0")

    def test_ambiguous_unknown_and_oversized_versions_fail(self):
        for output in (b"0.70.0", b"app-store-connect 0.70.0\napp-store-connect 0.69.0", b"a" * 16385):
            with self.assertRaises(runtime.RuntimeCheckError): runtime.parse_cli_version(output)

    def test_missing_module_uses_name_never_exception_message(self):
        self.assertEqual(runtime.safe_missing_module(ModuleNotFoundError(SECRET, name="codemagic.apple")), "codemagic.apple")
        for name in (SECRET, "https://private.invalid", None):
            self.assertEqual(runtime.safe_missing_module(ModuleNotFoundError(SECRET, name=name)), "UNRECOGNIZED_REDACTED")

    def test_probe_suppresses_import_output_and_captures_exact_missing_module(self):
        def importing(name):
            print(SECRET)
            raise ModuleNotFoundError(SECRET, name="codemagic")
        stream = io.StringIO()
        with patch.object(runtime.importlib, "import_module", side_effect=importing), patch.object(runtime.logging, "disable"), redirect_stdout(stream):
            result = runtime.probe()
        self.assertEqual(stream.getvalue(), "")
        self.assertEqual(result["missing_module"], "codemagic")
        self.assertNotIn(SECRET, json.dumps(result))

    def test_probe_success_checks_all_required_imports_and_metadata(self):
        with patch.object(runtime.importlib, "import_module") as module, patch.object(runtime.importlib.metadata, "version", return_value="0.70.0"), patch.object(runtime.logging, "disable"):
            self.assertEqual(runtime.probe()["status"], "PASS")
        self.assertEqual([c.args[0] for c in module.call_args_list], ["codemagic", "codemagic.apple", "codemagic.utilities.auditing"])

    def test_clean_environment_removes_injection_and_separates_credentials(self):
        env = {"PATH": "system", "HOME": "home", "APP_STORE_CONNECT_PRIVATE_KEY": SECRET,
               "PYTHONPATH": SECRET, "PYTHONHOME": SECRET, "PYTHONSTARTUP": SECRET, "PYTHONINSPECT": "1"}
        self.assertNotIn(SECRET, str(runtime.clean_environment(env)))
        child = runtime.clean_environment(env, credentials=True)
        self.assertEqual(child["APP_STORE_CONNECT_PRIVATE_KEY"], SECRET)
        self.assertFalse(any(k.startswith("PYTHON") for k in child))

    def test_absolute_and_env_python_entrypoints_preserve_python_path(self):
        with tempfile.TemporaryDirectory() as directory:
            base = Path(directory); root = base / "repo"; root.mkdir()
            python = base / "python3"; python.write_bytes(b"placeholder"); python.chmod(0o755)
            cli = base / "app-store-connect"
            for shebang in ("#!" + python.as_posix(), "#!/usr/bin/env python3"):
                cli.write_text(shebang + "\n", encoding="utf-8")
                with patch.object(runtime.shutil, "which", return_value=str(python)), patch.object(runtime.os, "access", return_value=True):
                    selected, _ = runtime.cli_interpreter(cli, root, {})
                self.assertEqual(selected, python)

    def test_repo_shadow_binary_shell_wrapper_and_env_options_fail_closed(self):
        with tempfile.TemporaryDirectory() as directory:
            base = Path(directory); root = base / "repo"; root.mkdir()
            for content in (b"binary", b"#!/bin/sh\n", b"#!/usr/bin/env -S python3\n", b"#!/bin/sh python3\n"):
                cli = base / "app-store-connect"; cli.write_bytes(content)
                with self.assertRaises(runtime.RuntimeCheckError): runtime.cli_interpreter(cli, root, {})
            cli = root / "app-store-connect"; cli.write_bytes(b"#!/usr/bin/env python3\n")
            with self.assertRaises(runtime.RuntimeCheckError): runtime.cli_interpreter(cli, root, {})

    def test_probe_interpreter_is_isolated_without_credentials_or_extra_output(self):
        value = {"status": "FAIL", "python": "3.12.7", "missing_module": "codemagic", "secret": SECRET}
        with patch.object(runtime, "run", return_value=SimpleNamespace(returncode=0, stdout=json.dumps(value).encode())) as run:
            result = runtime.probe_interpreter(Path(sys.executable), {"APP_STORE_CONNECT_PRIVATE_KEY": SECRET})
        self.assertIn("-I", run.call_args.args[0]); self.assertNotIn(SECRET, str(run.call_args))
        self.assertEqual(result["missing_module"], "codemagic"); self.assertNotIn(SECRET, json.dumps(result))

    def bootstrap(self, task="diagnostic", *, status="PASS", version="0.70.0", python="3.12.7", workflow=None, child_rc=0):
        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory); (root / "tool").mkdir()
            (root / "tool" / runtime.TARGETS[task][1]).touch()
            report_path = root / "build" / runtime.TARGETS[task][2]
            report_path.parent.mkdir(parents=True); report_path.write_text('{}')
            env = {"CM_BRANCH": "qa/ios-denied-ads", "CM_TRIGGER_SOURCE": "api", "PATH": "system",
                   "CM_WORKFLOW_NAME": workflow or runtime.TARGETS[task][0], "APP_STORE_CONNECT_PRIVATE_KEY": SECRET, "PYTHONPATH": SECRET}
            calls = []
            def run(command, env, **kwargs):
                calls.append((command, env))
                return SimpleNamespace(returncode=child_rc if "-c" in command else 0,
                                       stdout=(SECRET.encode() if "-c" in command else b"AppStoreConnect installed at /tool\napp-store-connect 0.70.0\n"), stderr=SECRET.encode() if "-c" in command else b"")
            probes = [{"status": "FAIL", "python": "3.12.7", "sdk_distribution_version": None, "missing_module": "codemagic"},
                      {"status": status, "python": python, "sdk_distribution_version": version, "missing_module": "codemagic" if status == "FAIL" else None}]
            output = io.StringIO()
            with patch.object(sys, "argv", ["runtime", "--root", str(root), "--task", task]), patch.dict(os.environ, env, clear=True), patch.object(runtime.platform, "system", return_value="Darwin"), patch.object(runtime.shutil, "which", return_value=sys.executable), patch.object(runtime, "cli_interpreter", return_value=(Path(sys.executable), "absolute-python-shebang")), patch.object(runtime, "probe_interpreter", side_effect=probes), patch.object(runtime, "run", side_effect=run), redirect_stdout(output):
                code = runtime.main()
            result = json.loads((report_path.parent / "runtime-bootstrap-report.json").read_text())
            self.assertNotIn(SECRET, json.dumps(result) + output.getvalue())
            return code, result, calls

    def test_both_workflows_use_cli_sdk_when_launcher_cannot_import(self):
        for task in runtime.TARGETS:
            code, report, calls = self.bootstrap(task)
            self.assertEqual(code, 0); self.assertEqual(report["status"], "PASS")
            self.assertEqual(report["launcher_python"]["missing_module"], "codemagic")
            command, env = calls[-1]
            self.assertIn("-I", command); self.assertEqual(command[-1], task)
            self.assertEqual(env["APP_STORE_CONNECT_PRIVATE_KEY"], SECRET); self.assertNotIn("PYTHONPATH", env)
            self.assertNotIn(SECRET, str(calls[0]))
            self.assertFalse(any(token in str(calls) for token in ("pip install", "uv tool install", "pipx install")))

    def test_missing_sdk_version_mismatch_and_unsupported_python_never_launch_child(self):
        for options, reason in (({"status": "FAIL"}, "CLI_PYTHON_SDK_UNAVAILABLE"),
                                ({"version": "0.69.0"}, "CLI_SDK_VERSION_MISMATCH"),
                                ({"python": "3.10.9"}, "CLI_PYTHON_VERSION_UNSUPPORTED")):
            code, report, calls = self.bootstrap(**options)
            self.assertEqual(code, 1); self.assertEqual(report["reason"], reason)
            self.assertFalse(any("-c" in cmd for cmd, _ in calls))

    def test_diagnostic_cannot_select_upload_workflow(self):
        code, report, calls = self.bootstrap(workflow="ios-denied-qa-upload")
        self.assertEqual(code, 1); self.assertEqual(report["reason"], "WORKFLOW_SCOPE_MISMATCH"); self.assertEqual(calls, [])

    def test_child_failure_is_reported_without_raw_output(self):
        code, report, _ = self.bootstrap(child_rc=1)
        self.assertEqual(code, 1); self.assertEqual(report["reason"], "CHILD_FAILED_INSPECT_SAFE_REPORT")


if __name__ == "__main__": unittest.main()
