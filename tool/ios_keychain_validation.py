"""Read-only, baseline-bound checks. Profile authorization is not claimed access."""

import json
from pathlib import Path
import re

BUNDLE = "com.oynika.app"
TOKEN = "com.apple.token"
SELECTED = ("application-identifier", "com.apple.developer.team-identifier",
            "keychain-access-groups", "get-task-allow")
CONTAINERS = ("com.apple.security.application-groups", "com.apple.developer.icloud-container-identifiers")


def safe_value(value):
    """Only bounded entitlement identifiers, never raw profile/cert/device data."""
    if isinstance(value, bool) or value is None:
        return value
    if isinstance(value, str):
        return value if re.fullmatch(r"[A-Za-z0-9.*_-]{1,255}", value) else "<invalid-redacted>"
    if isinstance(value, list):
        return [safe_value(v) for v in value[:32]] + (["<truncated>"] if len(value) > 32 else [])
    return "<invalid-type>"


class EntitlementError(ValueError):
    def __init__(self, stage, key, value, reason):
        self.diagnostic = {"stage": stage, "entitlement": key, "value": safe_value(value), "reason": reason}
        super().__init__(f"{stage}: {key}={json.dumps(safe_value(value))}: {reason}")


def check(condition, stage, key, value, reason):
    if not condition:
        raise EntitlementError(stage, key, value, reason)


def groups(entitlements, *, stage, implicit=True):
    if "keychain-access-groups" not in entitlements and implicit:
        return [entitlements.get("application-identifier")]
    value = entitlements.get("keychain-access-groups")
    check(isinstance(value, list) and 0 < len(value) <= 32, stage, "keychain-access-groups", value,
          "Expected a nonempty bounded group array when explicitly present")
    check(all(isinstance(v, str) and re.fullmatch(r"[A-Za-z0-9.*_-]{1,255}", v) for v in value),
          stage, "keychain-access-groups", value, "Malformed group identifier")
    check(len(set(value)) == len(value), stage, "keychain-access-groups", value, "Duplicate groups")
    return value


def selected_summary(entitlements):
    if not isinstance(entitlements, dict):
        return {"invalid_type": True}
    result = {key: safe_value(entitlements[key]) for key in SELECTED if key in entitlements}
    result["implicit_default_group"] = "keychain-access-groups" not in entitlements
    result["effective_keychain_access_groups"] = safe_value(
        entitlements.get("keychain-access-groups", [entitlements.get("application-identifier")]))
    for key in CONTAINERS:
        result[key + "_present"] = bool(entitlements.get(key))
    return result


def profile_summary(profile):
    if not isinstance(profile, dict):
        return {"invalid_type": True}
    return {"TeamIdentifier": safe_value(profile.get("TeamIdentifier")),
            "ApplicationIdentifierPrefix": safe_value(profile.get("ApplicationIdentifierPrefix")),
            "Entitlements": selected_summary(profile.get("Entitlements", {}))}


def load_baseline(path):
    baseline = json.loads(Path(path).read_text(encoding="utf-8"))
    check(baseline.get("schema") == 1 and baseline.get("bundle") == BUNDLE
          and baseline.get("version") == "1.0.0" and baseline.get("build") == "7",
          "baseline", "identity", None, "Expected reviewed Oynika Build 7 baseline")
    check(bool(re.fullmatch(r"[a-f0-9]{64}", baseline.get("ipa_sha256", ""))),
          "baseline", "ipa_sha256", None, "Missing artifact provenance")
    identity = baseline.get("signed_entitlements", {}).get("application-identifier", "")
    check(bool(re.fullmatch(r"[A-Z0-9]{10}\.com\.oynika\.app", identity)),
          "baseline", "application-identifier", identity, "Invalid baseline App ID")
    groups(baseline["signed_entitlements"], stage="baseline")
    return baseline


def validate_profile_permissions(profile, team, baseline):
    """Accept Apple standard profile token permission; do not grant it to app."""
    stage = "provisioning-profile"
    reference = baseline["signed_entitlements"]
    identity = reference["application-identifier"]
    prefix = identity.removesuffix("." + BUNDLE)
    check(reference.get("com.apple.developer.team-identifier") == team,
          stage, "com.apple.developer.team-identifier", team, "Signing team changed from Build 7")
    check(profile.get("TeamIdentifier") == [team], stage, "TeamIdentifier", profile.get("TeamIdentifier"),
          "Provisioning team differs from expected team")
    # App ID Prefix is validated separately; never assume it equals Team ID.
    check(profile.get("ApplicationIdentifierPrefix") == [prefix], stage, "ApplicationIdentifierPrefix",
          profile.get("ApplicationIdentifierPrefix"), "App ID Prefix changed from Build 7; Keychain access risk")
    ent = profile.get("Entitlements", {})
    check(isinstance(ent, dict), stage, "Entitlements", None, "Malformed entitlement dictionary")
    check(ent.get("application-identifier") == identity, stage, "application-identifier",
          ent.get("application-identifier"), "Profile does not authorize the existing explicit App ID")
    check(ent.get("com.apple.developer.team-identifier") == team, stage,
          "com.apple.developer.team-identifier", ent.get("com.apple.developer.team-identifier"), "Profile team mismatch")
    check(ent.get("get-task-allow", False) is False, stage, "get-task-allow", ent.get("get-task-allow"), "Debug entitlement forbidden")
    permissions = groups(ent, stage=stage, implicit=False)
    for permission in permissions:
        # Same-prefix exact permissions in a profile remain permissions only.
        valid = permission in (prefix + ".*", TOKEN) or bool(re.fullmatch(
            re.escape(prefix) + r"\.[A-Za-z0-9_-]+(?:\.[A-Za-z0-9_-]+)*", permission))
        check(valid, stage, "keychain-access-groups", permission,
              "Foreign prefix or unsupported profile wildcard/permission")
    return permissions


def validate_signed_app(entitlements, team, baseline, profile_permissions):
    stage = "signed-application"
    reference = baseline["signed_entitlements"]
    identity = reference["application-identifier"]
    check(entitlements.get("application-identifier") == identity, stage, "application-identifier",
          entitlements.get("application-identifier"), "Signed App ID/Prefix changed from Build 7")
    check(entitlements.get("com.apple.developer.team-identifier") == team, stage,
          "com.apple.developer.team-identifier", entitlements.get("com.apple.developer.team-identifier"), "Signed team mismatch")
    check(entitlements.get("get-task-allow", False) is False, stage, "get-task-allow",
          entitlements.get("get-task-allow"), "Debug entitlement forbidden")
    for key in CONTAINERS:
        check(entitlements.get(key, []) == reference.get(key, []), stage, key, entitlements.get(key),
              "Shared container access differs from Build 7")
    claimed = groups(entitlements, stage=stage)
    previous = groups(reference, stage="baseline")
    for group in claimed:
        check("*" not in group, stage, "keychain-access-groups", group, "Wildcard in signed app forbidden")
        check(group in previous, stage, "keychain-access-groups", group,
              "App requests a group not claimed by Build 7; profile permission alone is insufficient")
        authorized = any(group == permission or
                         (permission.endswith(".*") and group.startswith(permission[:-1]))
                         for permission in profile_permissions)
        check(authorized, stage, "keychain-access-groups", group, "Group not authorized by provisioning profile")
    # Preserve all existing access and the default group's order, not just subset.
    check(claimed == previous, stage, "keychain-access-groups", claimed,
          "Existing groups/default-group order changed; Keychain access must be preserved")


def compare_entitlements(entitlements, profile, team, baseline):
    permissions = validate_profile_permissions(profile, team, baseline)
    validate_signed_app(entitlements, team, baseline, permissions)
    return {"baseline_effective_groups": groups(baseline["signed_entitlements"], stage="baseline"),
            "candidate_effective_groups": groups(entitlements, stage="signed-application"),
            "profile_standard_token_permission": TOKEN in permissions,
            "signed_app_claims_token": TOKEN in groups(entitlements, stage="signed-application"),
            "access_preserved": True}
