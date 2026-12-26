#!/usr/bin/env python3
"""Validate the public Enterprise projection and its mirrors stay inside the
public/private boundary: only operations with a complete success contract may
ship as available, and no private release identity may leak into this repo."""

from __future__ import annotations

import hashlib
import re
import subprocess
from pathlib import Path
from typing import Any

import yaml


ROOT = Path(__file__).resolve().parents[1]
PUBLIC_SPEC = ROOT / "openapi/enterprise-v1.yaml"
PUBLIC_COMPONENTS = ROOT / "openapi/components.yaml"
# fern/openapi and fern/apis/enterprise/openapi are symlinks to the two files above
# (single source of truth) -- these hash checks are defense-in-depth against a symlink
# ever being replaced by a real, driftable copy.
FERN_SPEC = ROOT / "fern/apis/enterprise/openapi/enterprise-v1.yaml"
FERN_COMPONENTS = ROOT / "fern/apis/enterprise/openapi/components.yaml"
RELEASE_MANIFEST = ROOT / "release/current.yaml"
EXPECTED_AVAILABLE_OPERATION_IDS = {
    "enterprise_status",
    "enterprise_capabilities",
    "enterprise_registry_autocomplete",
    "enterprise_registry_search",
    "enterprise_registry_resolve",
    "enterprise_registry_product_detail",
    # 4.0.0: separate lists, generic equivalents and therapeutic peers.
    "enterprise_registry_generic_equivalents",
    "enterprise_registry_therapeutic_peers",
    "enterprise_registry_ingredients",
    "enterprise_safety_capabilities",
    "enterprise_safety_check",
    "enterprise_safety_pregnancy_lactation_peers",
    "enterprise_erx_safety_check",
    "enterprise_ocr_prescription_create",
    "enterprise_ocr_prescription_read",
    "enterprise_ocr_prescription_events",
    "enterprise_ocr_prescription_resolve",
    "enterprise_ocr_prescription_safety",
    "enterprise_ocr_prescription_review",
    # 2.1.0 (2026-10-25): the five formerly deferred operations are live.
    "enterprise_safety_check_read",
    "enterprise_safety_check_batch",
    "enterprise_allergy_resolve",
    "enterprise_allergy_families",
    "enterprise_allergy_substances",
}
# These operations exist in the maintained backend OpenAPI with no non-403 success
# response yet (live-confirmed 2026-08-15: no backend implements them and no key on
# any plan is entitled to call them). They stay present in the public spec (so the
# API surface and its migration state are honestly documented) but must never carry
# an invented 200/202 and must never appear as available in the release manifest,
# SDKs, or docs.
EXPECTED_DEFERRED_OPERATION_IDS: set[str] = set()
EXPECTED_OPERATION_IDS = EXPECTED_AVAILABLE_OPERATION_IDS | EXPECTED_DEFERRED_OPERATION_IDS
FORBIDDEN_PUBLIC_PATTERNS = (
    r"(?i)(private[_-]?key|client[_-]?secret|password|credential)",
    r"-----BEGIN [A-Z0-9 ]*PRIVATE KEY-----",
    r"(?i)(api[_-]?key|client[_-]?secret|password)\s*[:=]\s*['\"](?=[^'\"]*[a-z])(?=[^'\"]*[0-9])[A-Za-z0-9_\-]{12,}['\"]",
    r"\bsk_(?:live|prod)_[A-Za-z0-9_\-]{12,}\b",
    r"(?i)\bBearer\s+(?=\S*[a-z])(?=\S*[0-9])[A-Za-z0-9_\-\.]{20,}\b",
    r"(?i)(storage|model|resolver)[_-]?id\b",
)

# Publicly shipped artifacts (SDK packages and Fern docs pages)
# are scanned against secret-shaped patterns so documentation vocabulary like
# "credential" or "API key" does not false-positive.
PUBLIC_SHIPPED_ROOTS = (
    ROOT / "packages/python/src",
    ROOT / "packages/python/pyproject.toml",
    ROOT / "packages/typescript/src",
    ROOT / "packages/typescript/package.json",
    ROOT / "packages/csharp",
    ROOT / "packages/release-manifest.json",
    ROOT / "fern/docs/pages",
    ROOT / "release/current.yaml",
)
PUBLIC_SHIPPED_EXCLUDE_DIRS = {"node_modules", "dist", "obj", "bin", "__pycache__"}
PUBLIC_SHIPPED_EXTENSIONS = {".py", ".ts", ".tsx", ".cs", ".json", ".toml", ".csproj", ".mdx", ".md"}
FORBIDDEN_SHIPPED_PATTERNS = (
    # Requiring a lowercase letter and a digit avoids false positives on doc placeholders
    # like "PLACEHOLDER_API_KEY" while catching secret-shaped literals.
    r"(?i)(api[_-]?key|client[_-]?secret|password)\s*[:=]\s*['\"](?=[^'\"]*[a-z])(?=[^'\"]*[0-9])[A-Za-z0-9_\-]{12,}['\"]",
    r"-----BEGIN [A-Z0-9 ]*PRIVATE KEY-----",
    r"\bsk_(?:live|prod)_[A-Za-z0-9_\-]{12,}\b",
    r"(?i)\bBearer\s+(?=\S*[a-z])(?=\S*[0-9])[A-Za-z0-9_\-\.]{20,}\b",
)
# Pre-2.0 candidate versions are forbidden in anything shipped to a public registry:
# see RELEASE_CHECKLIST.md ("all releases from now on are v2.0.0+").
LEGACY_VERSION_PATTERN = re.compile(r'"version"\s*:\s*"0\.|version\s*=\s*"0\.|<Version>0\.')

# Repo-wide guard across every tracked text file in this public repository to block
# accidental leaks of hardcoded secret-shaped values or private keys.
REPO_WIDE_FORBIDDEN_PATTERNS = (
    re.compile(
        r"(?i)(api[_-]?key|client[_-]?secret|password)\s*[:=]\s*['\"](?=[^'\"]*[a-z])(?=[^'\"]*[0-9])[A-Za-z0-9_\-]{12,}['\"]"
    ),
    re.compile(r"-----BEGIN [A-Z0-9 ]*PRIVATE KEY-----"),
    re.compile(r"\bsk_(?:live|prod)_[A-Za-z0-9_\-]{12,}\b"),
    re.compile(r"(?i)\bBearer\s+(?=\S*[a-z])(?=\S*[0-9])[A-Za-z0-9_\-\.]{20,}\b"),
    # Drug honeypot canary identifiers must never appear in public documentation, SDKs, or fixtures.
    re.compile(r"\bSRX-(?:[SN]-)?(?:099|999)-[0-9]{6}\b"),
)
FORBIDDEN_CDSS_PATTERN = re.compile(
    r"(?i)\bCDSS\b|clinical[- ]decision[- ]support|decision[- ]support|دعم القرار السريري"
)
REPO_WIDE_EXCLUDE_EXTENSIONS = {
    ".ico", ".svg", ".png", ".jpg", ".jpeg", ".gif", ".lock",
}
REPO_WIDE_EXCLUDE_FILES = {"package-lock.json"}


def _iter_public_shipped_files() -> list[Path]:
    files: list[Path] = []
    for root in PUBLIC_SHIPPED_ROOTS:
        if root.is_file():
            files.append(root)
            continue
        if not root.is_dir():
            continue
        for path in root.rglob("*"):
            if not path.is_file() or path.suffix not in PUBLIC_SHIPPED_EXTENSIONS:
                continue
            if PUBLIC_SHIPPED_EXCLUDE_DIRS & set(path.relative_to(ROOT).parts):
                continue
            files.append(path)
    return files


def _iter_tracked_files() -> list[Path]:
    output = subprocess.run(
        ["git", "ls-files"], cwd=ROOT, capture_output=True, text=True, check=True
    ).stdout
    files = []
    for line in output.splitlines():
        if not line:
            continue
        path = ROOT / line
        if path.suffix in REPO_WIDE_EXCLUDE_EXTENSIONS or path.name in REPO_WIDE_EXCLUDE_FILES:
            continue
        if path.is_file():
            files.append(path)
    return files


def _materialized(path: Path) -> Path:
    """Follow a symlink that a symlink-less filesystem stored as its target text."""
    try:
        text = path.read_text(encoding="utf-8")
    except UnicodeDecodeError:
        return path
    if "\n" not in text.strip() and text.strip().startswith("../") and len(text) < 200:
        return (path.parent / text.strip()).resolve()
    return path


def _load(path: Path) -> dict[str, Any]:
    path = _materialized(path)
    value = yaml.safe_load(path.read_text(encoding="utf-8"))
    if not isinstance(value, dict):
        raise ValueError(f"{path.relative_to(ROOT)} must contain a mapping")
    return value


def _operations(spec: dict[str, Any]) -> list[dict[str, Any]]:
    return [
        operation
        for item in spec.get("paths", {}).values()
        for method, operation in item.items()
        if method in {"get", "post", "put", "patch", "delete"}
        and isinstance(operation, dict)
        and "operationId" in operation
    ]


def _operation_ids(spec: dict[str, Any]) -> set[str]:
    return {str(operation["operationId"]) for operation in _operations(spec)}


def _available_operation_ids(spec: dict[str, Any]) -> set[str]:
    return {
        str(operation["operationId"])
        for operation in _operations(spec)
        if operation.get("x-status", "available") == "available"
    }


def _sha256(path: Path) -> str:
    path = _materialized(path)
    return hashlib.sha256(path.read_bytes()).hexdigest()


# Files whose content defines "what release_version actually means" -- if any of these
# differ from what a version's git tag recorded, that version has already been published
# with different content and must not be reused.
_RELEASE_DEFINING_FILES = (PUBLIC_SPEC, PUBLIC_COMPONENTS, RELEASE_MANIFEST)


def _content_hash(read: Any) -> str:
    """read(path) -> bytes for each release-defining file; combine into one hash."""
    parts = sorted(hashlib.sha256(read(path)).hexdigest() for path in _RELEASE_DEFINING_FILES)
    return hashlib.sha256("".join(parts).encode()).hexdigest()


def _published_content_hash(version: str) -> str | None:
    """Content hash of the release-defining files as recorded by git tag v{version}, or
    None if that version has never been tagged (i.e. never actually published)."""
    tag = f"v{version}"
    check = subprocess.run(
        ["git", "rev-parse", "--verify", "--quiet", f"refs/tags/{tag}"],
        cwd=ROOT, capture_output=True, text=True,
    )
    if check.returncode != 0:
        return None

    def _read_at_tag(path: Path) -> bytes:
        rel = path.relative_to(ROOT).as_posix()
        result = subprocess.run(
            ["git", "show", f"{tag}:{rel}"], cwd=ROOT, capture_output=True,
        )
        if result.returncode != 0:
            return b""
        return result.stdout

    return _content_hash(_read_at_tag)


def _check_closed_schemas(document: dict[str, Any], label: str) -> list[str]:
    """Verify every object schema declares closed additionalProperties without breaking Draft 2020-12 allOf/if."""
    errors: list[str] = []

    def walk_schema(node: Any, location: str, *, in_all_of_branch: bool = False) -> None:
        if isinstance(node, list):
            for idx, item in enumerate(node):
                walk_schema(item, f"{location}[{idx}]", in_all_of_branch=in_all_of_branch)
            return
        if not isinstance(node, dict):
            return
        node_type = node.get("type")
        is_object = (
            node_type == "object"
            or (isinstance(node_type, list) and "object" in node_type)
            or "properties" in node
        )
        if is_object:
            if node.get("additionalProperties") is True:
                errors.append(f"permissive object schema (additionalProperties: true) at {label}:{location}")
            elif "additionalProperties" not in node:
                errors.append(f"open object schema missing additionalProperties: false at {label}:{location}")
            elif in_all_of_branch and node.get("additionalProperties") is False:
                errors.append(
                    f"additionalProperties: false inside allOf branch breaks Draft 2020-12 composition at {label}:{location}"
                )
        for key, value in node.items():
            # Skip JSON Schema conditional subschemas (e.g. EnterpriseSafetyMedicationResult.allOf[0].if).
            if key in {"if", "then", "else"}:
                continue
            if key == "allOf" and isinstance(value, list):
                for idx, branch in enumerate(value):
                    walk_schema(branch, f"{location}.allOf[{idx}]", in_all_of_branch=True)
            elif key == "properties" and isinstance(value, dict):
                for prop_name, prop_schema in value.items():
                    walk_schema(prop_schema, f"{location}.properties.{prop_name}")
            elif key in {"items", "additionalProperties", "oneOf", "anyOf", "not"}:
                walk_schema(value, f"{location}.{key}")

    schemas = document.get("components", {}).get("schemas", {})
    if isinstance(schemas, dict):
        for name, schema in schemas.items():
            walk_schema(schema, f"components.schemas.{name}")

    def walk_openapi_tree(node: Any, location: str) -> None:
        if isinstance(node, dict):
            if "schema" in node and isinstance(node["schema"], dict):
                walk_schema(node["schema"], f"{location}.schema")
            for key, value in node.items():
                if key == "schema":
                    continue
                walk_openapi_tree(value, f"{location}.{key}" if location else key)
        elif isinstance(node, list):
            for idx, item in enumerate(node):
                walk_openapi_tree(item, f"{location}[{idx}]")

    if "paths" in document:
        walk_openapi_tree(document["paths"], "paths")
    return errors


def _check_release_version_is_immutable(release: dict[str, Any]) -> list[str]:
    version = release.get("release_version")
    if not version:
        return ["release manifest is missing release_version"]
    published_hash = _published_content_hash(str(version))
    if published_hash is None:
        return []  # this version has never been tagged/published -- nothing to compare
    current_hash = _content_hash(lambda path: path.read_bytes())
    if published_hash != current_hash:
        return [
            f"release_version {version!r} was already published (git tag v{version} exists) "
            "with different contract content (openapi/enterprise-v1.yaml, "
            "openapi/components.yaml, or release/current.yaml changed since that tag). "
            "Overwriting a published version's content is prohibited -- bump release_version "
            "in release/current.yaml (and the matching CHANGELOG.md entry) before publishing again."
        ]
    return []


def main() -> int:
    errors: list[str] = []
    required = (
        PUBLIC_SPEC, PUBLIC_COMPONENTS, FERN_SPEC, FERN_COMPONENTS,
        RELEASE_MANIFEST,
    )
    for path in required:
        if not path.is_file():
            errors.append(f"required release input is missing: {path.relative_to(ROOT)}")

    if not errors:
        public = _load(PUBLIC_SPEC)
        components = _load(PUBLIC_COMPONENTS)
        fern = _load(FERN_SPEC)
        release = _load(RELEASE_MANIFEST)
        if public.get("openapi") != "3.1.1":
            errors.append("Enterprise public OpenAPI must remain OpenAPI 3.1.1")
        if _operation_ids(public) != EXPECTED_OPERATION_IDS:
            errors.append("Enterprise operation IDs do not match the approved public projection")
        if _available_operation_ids(public) != EXPECTED_AVAILABLE_OPERATION_IDS:
            errors.append(
                "operations marked available in the public OpenAPI do not match the "
                "set with a complete, live-verified success contract"
            )
        for operation in _operations(public):
            operation_id = str(operation.get("operationId"))
            if operation_id in EXPECTED_DEFERRED_OPERATION_IDS:
                success_codes = {code for code in operation.get("responses", {}) if str(code)[0] in "23"}
                if success_codes:
                    errors.append(
                        f"deferred operation {operation_id} must not carry an invented "
                        f"success response: {sorted(success_codes)}"
                    )
        if public.get("servers", [{}])[0].get("url") != "https://saferx.online/api/enterprise/v1":
            errors.append("Enterprise server URL is not the current base URL")
        if components.get("components", {}).get("securitySchemes", {}).get("enterpriseApiKey", {}).get("name") != "X-SafeRx-API-Key":
            errors.append("signed Enterprise API-key header is missing")
        if _sha256(PUBLIC_SPEC) != _sha256(FERN_SPEC):
            errors.append("Fern OpenAPI mirror is not byte-identical")
        if _sha256(PUBLIC_COMPONENTS) != _sha256(FERN_COMPONENTS):
            errors.append("Fern component mirror is not byte-identical")
        if release.get("api_contract", {}).get("operation_count") != len(EXPECTED_AVAILABLE_OPERATION_IDS):
            errors.append("release manifest operation_count does not match the available public operation set")
        op_count = len(EXPECTED_AVAILABLE_OPERATION_IDS)
        mcp_tools = release.get("hosted_mcp", {}).get("tools", [])
        mcp_count = len(mcp_tools)
        readme_text = (ROOT / "README.md").read_text(encoding="utf-8")
        llms_text = (ROOT / "llms.txt").read_text(encoding="utf-8")
        mcp_doc_text = (ROOT / "fern/docs/pages/ai-integration/mcp-server.mdx").read_text(encoding="utf-8")
        if f"`{op_count}` live operations" not in readme_text or f"({op_count} ops)" not in readme_text:
            errors.append(f"README.md operation count is out of sync (expected {op_count})")
        if f"`{mcp_count}` bounded clinical tools" not in readme_text:
            errors.append(f"README.md MCP tool count is out of sync (expected {mcp_count})")
        if f"`{op_count}` live operations" not in llms_text:
            errors.append(f"llms.txt operation count is out of sync (expected {op_count})")
        if f"`{mcp_count}`" not in llms_text and f"{mcp_count} " not in llms_text:
            errors.append(f"llms.txt MCP tool count is out of sync (expected {mcp_count})")
        if mcp_count == 11:
            if "## The eleven tools" not in mcp_doc_text or "eleven Enterprise API operations" not in mcp_doc_text:
                errors.append("mcp-server.mdx tool count wording is out of sync (expected eleven)")
            if "eleven tools listed above" not in "\n".join(str(n) for n in release.get("notes", [])):
                errors.append("release/current.yaml notes tool count wording is out of sync (expected eleven)")
        for tool_name in mcp_tools:
            if f"`{tool_name}`" not in readme_text:
                errors.append(f"README.md is missing hosted MCP tool {tool_name}")
            if f"`{tool_name}`" not in mcp_doc_text:
                errors.append(f"mcp-server.mdx is missing hosted MCP tool {tool_name}")
        if release.get("status") not in {"preview", "available"}:
            errors.append("release manifest must carry a real public availability state (preview or available)")
        if set(release.get("availability", {})) != {"plan", "key_required"}:
            errors.append("release manifest availability block must contain only plan and key_required")
        errors.extend(_check_release_version_is_immutable(release))
        errors.extend(_check_closed_schemas(components, "openapi/components.yaml"))
        errors.extend(_check_closed_schemas(public, "openapi/enterprise-v1.yaml"))

        for path in (PUBLIC_SPEC, PUBLIC_COMPONENTS, FERN_SPEC, FERN_COMPONENTS):
            text = path.read_text(encoding="utf-8")
            if "additionalProperties: true" in text:
                errors.append(f"permissive response schema in {path.relative_to(ROOT)}")
            for pattern in FORBIDDEN_PUBLIC_PATTERNS:
                if re.search(pattern, text):
                    errors.append(f"forbidden public pattern in {path.relative_to(ROOT)}: {pattern}")

        for path in _iter_public_shipped_files():
            text = path.read_text(encoding="utf-8")
            for pattern in FORBIDDEN_SHIPPED_PATTERNS:
                if re.search(pattern, text):
                    errors.append(f"forbidden shipped pattern in {path.relative_to(ROOT)}: {pattern}")
            if LEGACY_VERSION_PATTERN.search(text):
                errors.append(f"pre-2.0 candidate version string in publicly-shipped file {path.relative_to(ROOT)}")

        for path in _iter_tracked_files():
            if path == Path(__file__).resolve():
                continue  # this file's own pattern definitions, not a leak
            try:
                text = path.read_text(encoding="utf-8")
            except (UnicodeDecodeError, OSError):
                continue
            for pattern in REPO_WIDE_FORBIDDEN_PATTERNS:
                if pattern.search(text):
                    errors.append(f"forbidden secret-shaped pattern in {path.relative_to(ROOT)}: {pattern.pattern}")
            if FORBIDDEN_CDSS_PATTERN.search(text):
                errors.append(
                    f"forbidden regulatory terminology in {path.relative_to(ROOT)}: {FORBIDDEN_CDSS_PATTERN.pattern}"
                )

    if errors:
        print("Enterprise public preflight failed:")
        for error in errors:
            print(f"- {error}")
        return 1
    print("Enterprise public preflight passed: public contract, mirrors, and release manifest agree on the available operation set")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
