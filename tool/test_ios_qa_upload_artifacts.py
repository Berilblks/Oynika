"""Codemagic glob ZIP layout and hostile archive regression tests; no network/upload."""

import ast
import copy
import io
import json
from pathlib import Path
import stat
import subprocess
import unittest
from unittest.mock import patch
import warnings
import zipfile

from tool.test_ios_qa_upload import qa, metadata, proofs, ROOT


def package(entries, *, compression=zipfile.ZIP_DEFLATED):
    output = io.BytesIO()
    with warnings.catch_warnings():
        warnings.simplefilter("ignore", UserWarning)  # duplicate ZIP names are deliberate negative fixtures
        with zipfile.ZipFile(output, "w", compression=compression) as archive:
            for name, value in entries: archive.writestr(name, value)
    return output.getvalue()


def reports():
    return {name: json.dumps(value).encode() for name, value in zip(qa.REPORT_NAMES, proofs())}


def paired():
    return [(qa.REPORT_DIRECTORY + name, value) for name, value in reports().items()]


def packed_metadata(body, *, name="Oynika_2_artifacts.zip", artifact_type="bundle"):
    value = metadata()
    value["data"]["artifacts"] = [value["data"]["artifacts"][0],
        {"name": name, "type": artifact_type, "size_in_bytes": len(body),
         "short_lived_download_url": "https://api.codemagic.io/artifacts/" + name}]
    return value


class ArtifactZipTests(unittest.TestCase):
    def test_actual_safe_api_inventory_selects_bundle_before_download(self):
        fixture = json.loads((ROOT / "tool/fixtures/ios_build8_qa_artifact_layout.json").read_text())
        value = metadata()
        value["data"]["artifacts"] = [
            {**row, "short_lived_download_url": "https://api.codemagic.io/artifacts/" + row["name"]}
            for row in fixture["reported_api_inventory"]]
        diagnostic = {}
        artifacts = qa.source_artifacts(value, "a" * 24, diagnostic)
        self.assertEqual(diagnostic["inventory"], fixture["reported_api_inventory"])
        self.assertEqual(artifacts["report_archives"][0]["type"], "bundle")
        self.assertEqual(artifacts["report_archives"][0]["size_in_bytes"], 18482)
        self.assertEqual(diagnostic["zip_selection"]["candidates"][0]["status"], "SELECTED")
        self.assertEqual(diagnostic["zip_selection"]["status"], "PASS")

    def test_archive_types_are_bounded_not_arbitrary_zip_mime_acceptance(self):
        self.assertEqual(qa.REPORT_ARCHIVE_TYPES, frozenset(("bundle", "glob_matched")))
        for kind in ("ipa", "directory", "log", "unknown", None, ["bundle"]):
            value = packed_metadata(package(paired()), artifact_type=kind)
            diagnostic = {}
            with self.subTest(kind=kind), self.assertRaises(qa.UploadCheckError):
                qa.source_artifacts(value, "a" * 24, diagnostic)
            self.assertEqual(diagnostic["zip_selection"]["candidates"][0]["status"], "REJECTED")

    def test_bundle_type_without_zip_extension_does_not_select_report_archive(self):
        value = packed_metadata(package(paired()), name="payload.bundle")
        with self.assertRaises(qa.UploadCheckError): qa.source_artifacts(value, "a" * 24)

    def test_approved_identity_signature_consent_and_internal_only_guards_unchanged(self):
        old = ast.parse(subprocess.check_output(["git", "show", "HEAD:tool/ios_qa_upload.py"], cwd=ROOT).decode())
        current = ast.parse((ROOT / "tool/ios_qa_upload.py").read_text())
        def guard_ast(node):
            node = copy.deepcopy(node)
            if node.name == "assert_no_automatic_distribution":
                # Only operation markers are permitted; constructor/query/policy AST remains identical.
                node.body = [statement for statement in node.body if not (
                    isinstance(statement, ast.Expr) and isinstance(statement.value, ast.Call)
                    and isinstance(statement.value.func, ast.Attribute) and statement.value.func.attr == "step"
                    and isinstance(statement.value.func.value, ast.Name)
                    and statement.value.func.value.id == "apple_api_diagnostics")]
            return ast.dump(node)
        before = {node.name: guard_ast(node) for node in old.body if isinstance(node, ast.FunctionDef)}
        after = {node.name: guard_ast(node) for node in current.body if isinstance(node, ast.FunctionDef)}
        for name in ("checked_url", "fetch", "manifest", "inputs", "validate_reports", "command", "sha256",
                     "validate_ipa", "resources", "assert_absent", "validate_groups", "assert_no_automatic_distribution"):
            self.assertEqual(before[name], after[name], name)

    def test_actual_downloaded_archive_layout_fixture_has_both_exact_paths(self):
        layout = json.loads((ROOT / "tool/fixtures/ios_build8_qa_artifact_layout.json").read_text())
        self.assertEqual(layout["source_commit"], qa.SOURCE)
        self.assertEqual(layout["source_build_id"], qa.BUILD_ID)
        self.assertEqual(layout["archive_name"], "Oynika_2_artifacts.zip")
        self.assertEqual(len(layout["entries"]), 24)
        source_reports = reports()
        entries = []
        for row in layout["entries"]:
            if row["name"].endswith(tuple(qa.REPORT_NAMES)):
                data = source_reports[Path(row["name"]).name]
            else:
                # Preserve measured directory/log layout, never copy actual log contents.
                data = b"x" * row["size"]
            entries.append((row["name"], data))
        body = package(entries, compression=zipfile.ZIP_STORED)
        discovery = {}
        artifacts = qa.source_artifacts(packed_metadata(body), "a" * 24, discovery)
        with patch.object(qa, "fetch", return_value=body) as request:
            docs = qa.load_source_reports(artifacts, discovery)
        qa.validate_reports(docs["report.json"], docs["entitlements-summary.json"])
        self.assertEqual(request.call_count, 1)
        self.assertNotIn("token", request.call_args.kwargs)
        self.assertEqual(discovery["zip_checks"][0]["entries_checked"], 24)
        self.assertEqual(discovery["report_match_counts"], {name: 1 for name in qa.REPORT_NAMES})

    def test_direct_report_artifacts_still_work(self):
        docs = reports(); m = metadata()
        for a in m["data"]["artifacts"]:
            if a["name"] in docs: a["size_in_bytes"] = len(docs[a["name"]])
        discovery = {}
        artifacts = qa.source_artifacts(m, "a" * 24, discovery)
        with patch.object(qa, "fetch", side_effect=lambda url, **kw: docs[url.rsplit("/", 1)[1]]):
            resolved = qa.load_source_reports(artifacts, discovery)
        qa.validate_reports(resolved["report.json"], resolved["entitlements-summary.json"])
        self.assertEqual(discovery["zip_checks"], [])

    def test_explicit_direct_paths_supported_but_no_arbitrary_basename_search(self):
        m = metadata()
        for a in m["data"]["artifacts"]: a["name"] = qa.REPORT_DIRECTORY + a["name"]
        qa.source_artifacts(m, "a" * 24)
        for value in ("other/report.json", "REPORT.JSON", "./report.json", "a/../report.json"):
            m = metadata(); m["data"]["artifacts"][1]["name"] = value
            with self.subTest(value=value), self.assertRaises(qa.UploadCheckError):
                qa.source_artifacts(m, "a" * 24)

    def test_source_provenance_still_required_in_zip_mode(self):
        m = packed_metadata(package(paired())); m["data"]["commit"]["hash"] = "f" * 40
        diagnostic = {}
        with self.assertRaisesRegex(qa.UploadCheckError, "provenance"):
            qa.source_artifacts(m, "a" * 24, diagnostic)
        self.assertEqual(len(diagnostic["inventory"]), 2)

    def test_inventory_has_only_safe_names_types_and_sizes_not_urls(self):
        m = packed_metadata(package(paired()))
        m["data"]["artifacts"].append({"name": "https://evil.test/?token=secret-value", "type": "log",
                                        "short_lived_download_url": "https://evil.test/?private=sentinel"})
        diagnostic = {}; qa.source_artifacts(m, "a" * 24, diagnostic)
        encoded = json.dumps(diagnostic)
        for secret in ("secret-value", "private=sentinel", "https://", "short_lived_download_url"):
            self.assertNotIn(secret, encoded)
        self.assertIn("bundle", encoded); self.assertIn("Oynika_2_artifacts.zip", encoded)

    def test_duplicate_direct_and_packaged_report_is_ambiguous_even_when_identical(self):
        body = package(paired()); m = packed_metadata(body); direct = reports()["report.json"]
        a = metadata()["data"]["artifacts"][1]; a["size_in_bytes"] = len(direct)
        m["data"]["artifacts"].append(a); diagnostic = {}
        artifacts = qa.source_artifacts(m, "a" * 24, diagnostic)
        with patch.object(qa, "fetch", side_effect=lambda url, **kw: direct if url.endswith("report.json") else body):
            with self.assertRaisesRegex(qa.UploadCheckError, "ambiguous report"):
                qa.load_source_reports(artifacts, diagnostic)
        self.assertEqual(diagnostic["report_match_counts"]["report.json"], 2)

    def test_multiple_archives_cannot_duplicate_reports(self):
        body = package(paired()); m = packed_metadata(body)
        second = copy.deepcopy(m["data"]["artifacts"][1]); second["name"] = "Other_artifacts.zip"
        m["data"]["artifacts"].append(second); diagnostic = {}
        artifacts = qa.source_artifacts(m, "a" * 24, diagnostic)
        with patch.object(qa, "fetch", return_value=body), self.assertRaisesRegex(qa.UploadCheckError, "ambiguous report"):
            qa.load_source_reports(artifacts, diagnostic)

    def test_missing_report_in_zip_fails_without_fallback(self):
        body = package(paired()[:1]); diagnostic = {}
        artifacts = qa.source_artifacts(packed_metadata(body), "a" * 24, diagnostic)
        with patch.object(qa, "fetch", return_value=body), self.assertRaisesRegex(qa.UploadCheckError, "entitlements-summary"):
            qa.load_source_reports(artifacts, diagnostic)
        self.assertEqual(diagnostic["report_match_counts"]["entitlements-summary.json"], 0)

    def test_unknown_zip_type_is_not_an_accepted_fallback(self):
        m = packed_metadata(package(paired())); m["data"]["artifacts"][1]["type"] = "ipa"
        diagnostic = {}
        with self.assertRaises(qa.UploadCheckError): qa.source_artifacts(m, "a" * 24, diagnostic)
        self.assertEqual(diagnostic["inventory"][1]["type"], "ipa")

    def test_archive_and_inventory_count_and_size_limits(self):
        for size in (0, True, qa.MAX_ZIP + 1):
            m = packed_metadata(package(paired())); m["data"]["artifacts"][1]["size_in_bytes"] = size
            with self.subTest(size=size), self.assertRaises(qa.UploadCheckError):
                qa.source_artifacts(m, "a" * 24)
        m = packed_metadata(package(paired()))
        for index in range(qa.MAX_ARCHIVES):
            a = copy.deepcopy(m["data"]["artifacts"][1]); a["name"] = f"Other_{index}_artifacts.zip"
            m["data"]["artifacts"].append(a)
        with self.assertRaisesRegex(qa.UploadCheckError, "Too many"): qa.source_artifacts(m, "a" * 24)
        m = metadata(); m["data"]["artifacts"] *= 34
        diagnostic = {}
        with self.assertRaises(qa.UploadCheckError): qa.source_artifacts(m, "a" * 24, diagnostic)
        self.assertTrue(diagnostic["inventory_truncated"])

    def test_duplicate_api_artifact_names_are_rejected(self):
        m = packed_metadata(package(paired()))
        a = copy.deepcopy(m["data"]["artifacts"][1]); a["name"] = a["name"].upper()
        m["data"]["artifacts"].append(a)
        with self.assertRaisesRegex(qa.UploadCheckError, "Duplicate"):
            qa.source_artifacts(m, "a" * 24)

    def test_traversal_absolute_windows_paths_and_empty_components_rejected(self):
        for path in ("../secret", "/tmp/secret", "C:/secret", "a\\secret", "a/./secret", "a//secret", "a/../../secret"):
            diagnostic = {}
            body = package(paired() + [(path, b"x")])
            if "\\" in path:
                # Windows zipfile normalizes separators while writing; preserve hostile header bytes explicitly.
                body = body.replace(path.replace("\\", "/").encode(), path.encode())
            with self.subTest(path=path), self.assertRaises(qa.UploadCheckError):
                qa.zip_reports(body, diagnostic)
            self.assertEqual(diagnostic["status"], "FAIL")

    def test_duplicate_and_case_alias_zip_members_rejected(self):
        for path in (qa.REPORT_DIRECTORY + "report.json", qa.REPORT_DIRECTORY.upper() + "REPORT.JSON"):
            with self.subTest(path=path), self.assertRaises(qa.UploadCheckError):
                qa.zip_reports(package(paired() + [(path, b"{}")]), {})

    def test_wrong_folder_or_root_report_rejected(self):
        for path in ("report.json", "other/report.json", "build/old/report.json", "build/ios_testflight_qa/REPORT.JSON"):
            with self.subTest(path=path), self.assertRaisesRegex(qa.UploadCheckError, "unexpected ZIP"):
                qa.zip_reports(package([(path, b"{}")]), {})

    def test_symlinks_and_special_files_rejected_without_extracting(self):
        for mode in (stat.S_IFLNK, stat.S_IFIFO, stat.S_IFCHR):
            entry = zipfile.ZipInfo("build/link"); entry.create_system = 3
            entry.external_attr = (mode | 0o777) << 16
            with self.subTest(mode=mode), self.assertRaisesRegex(qa.UploadCheckError, "special-file"):
                qa.zip_reports(package(paired() + [(entry, b"../secret")]), {})

    def test_file_parent_collision_rejected(self):
        with self.assertRaisesRegex(qa.UploadCheckError, "collision"):
            qa.zip_reports(package(paired() + [("build/collision", b"x"), ("build/collision/file", b"x")]), {})

    def test_entry_count_total_unpacked_and_per_file_limits(self):
        body = package(paired())
        for key, value in (("MAX_ZIP_ENTRIES", 1), ("MAX_UNPACKED", 1), ("MAX_ENTRY", 1), ("MAX_JSON", 1)):
            with self.subTest(key=key), patch.object(qa, key, value), self.assertRaises(qa.UploadCheckError):
                qa.zip_reports(body, {})

    def test_compression_bomb_and_compressed_download_limit_rejected(self):
        with self.assertRaisesRegex(qa.UploadCheckError, "ratio"):
            qa.zip_reports(package(paired() + [("build/large.log", b"0" * 1024 * 1024)]), {})
        with patch.object(qa, "MAX_ZIP", 1), self.assertRaises(qa.UploadCheckError):
            qa.zip_reports(package(paired()), {})

    def test_encrypted_member_rejected(self):
        body = package(paired())
        # Set encryption bit in both ZIP headers. No encrypted payload is generated/decoded.
        changed = bytearray(body)
        for signature, offset in ((b"PK\x03\x04", 6), (b"PK\x01\x02", 8)):
            at = changed.find(signature); changed[at + offset] |= 1
        with self.assertRaisesRegex(qa.UploadCheckError, "Encrypted"):
            qa.zip_reports(bytes(changed), {})

    def test_corrupt_zip_is_a_safe_diagnostic_failure(self):
        diagnostic = {}
        with self.assertRaisesRegex(qa.UploadCheckError, "Corrupt"):
            qa.zip_reports(b"not-a-zip secret-url-sentinel", diagnostic)
        self.assertEqual(diagnostic["status"], "FAIL")
        self.assertEqual(diagnostic["open_status"], "FAIL")
        self.assertEqual(diagnostic["validation_status"], "NOT_RUN")
        self.assertEqual(diagnostic["report_matching_status"], "NOT_RUN")
        self.assertNotIn("secret-url-sentinel", json.dumps(diagnostic))

    def test_short_download_fails_and_records_zip_stage(self):
        body = package(paired()); diagnostic = {}
        artifacts = qa.source_artifacts(packed_metadata(body), "a" * 24, diagnostic)
        with patch.object(qa, "fetch", return_value=body[:-1]), self.assertRaisesRegex(qa.UploadCheckError, "size mismatch"):
            qa.load_source_reports(artifacts, diagnostic)
        self.assertEqual(diagnostic["zip_checks"][0]["status"], "FAIL")
        self.assertEqual(diagnostic["zip_checks"][0]["download_status"], "FAIL")
        self.assertEqual(diagnostic["zip_checks"][0]["open_status"], "NOT_RUN")
        self.assertEqual(diagnostic["report_matching"]["status"], "NOT_RUN")

    def test_broken_or_nonobject_json_is_never_treated_as_pass(self):
        for bad in (b"{private-sentinel", b"[]"):
            entries = paired(); entries[0] = (entries[0][0], bad)
            body = package(entries); diagnostic = {}
            artifacts = qa.source_artifacts(packed_metadata(body), "a" * 24, diagnostic)
            with patch.object(qa, "fetch", return_value=body), self.assertRaises(qa.UploadCheckError) as error:
                qa.load_source_reports(artifacts, diagnostic)
            self.assertNotIn("private-sentinel", str(error.exception))

    def test_failed_report_still_fails_unchanged_validator(self):
        r, d = proofs(); r["signature_verified"] = False
        entries = [(qa.REPORT_DIRECTORY + "report.json", json.dumps(r).encode()),
                   (qa.REPORT_DIRECTORY + "entitlements-summary.json", json.dumps(d).encode())]
        body = package(entries); diagnostic = {}
        artifacts = qa.source_artifacts(packed_metadata(body), "a" * 24, diagnostic)
        with patch.object(qa, "fetch", return_value=body):
            docs = qa.load_source_reports(artifacts, diagnostic)
        with self.assertRaisesRegex(qa.UploadCheckError, "signature_verified"):
            qa.validate_reports(docs["report.json"], docs["entitlements-summary.json"])


if __name__ == "__main__":
    unittest.main()
