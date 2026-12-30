#!/usr/bin/env python3
"""Write the values of branding/brand.json into the source tree.

    python branding/apply_brand.py            apply brand.json
    python branding/apply_brand.py --check    fail if the tree does not match it
    python branding/apply_brand.py --github-env FILE
                                              also export BRAND_* for the workflow
"""

import argparse
import base64
import binascii
import json
import os
import re
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
BRAND_FILE = ROOT / "branding" / "brand.json"
UPSTREAM_COPYRIGHT = "Purslane Tech Pte. Ltd."
COPYRIGHT_YEAR = "2026"

STRING_KEYS = {
    "app_name",
    "company",
    "website_url",
    "privacy_url",
    "source_url",
    "server",
    "server_public_key",
}
BOOL_KEYS = {"hide_account"}


class BrandError(Exception):
    pass


def load_brand(path=BRAND_FILE):
    try:
        brand = json.loads(Path(path).read_text(encoding="utf-8-sig"))
    except json.JSONDecodeError as e:
        raise BrandError(f"{path} is not valid JSON: {e}") from e
    if not isinstance(brand, dict):
        raise BrandError(f"{path} must contain a JSON object")
    validate(brand)
    return brand


def validate(brand):
    known = STRING_KEYS | BOOL_KEYS
    missing, unknown = known - brand.keys(), brand.keys() - known
    if missing or unknown:
        raise BrandError(
            f"missing keys: {sorted(missing)}, unknown keys: {sorted(unknown)}"
        )
    for key in STRING_KEYS:
        if not isinstance(brand[key], str):
            raise BrandError(f"{key} must be a string")
    for key in BOOL_KEYS:
        if not isinstance(brand[key], bool):
            raise BrandError(f"{key} must be true or false")

    # The name becomes a file, service and registry name; the client refuses to
    # install under anything else (validate_install_app_name in src/platform/mod.rs).
    name = brand["app_name"]
    if not re.fullmatch(r"[A-Za-z0-9][A-Za-z0-9_-]{1,30}", name):
        raise BrandError(
            "app_name: 2 to 31 English letters, digits, '-' or '_', starting with a letter or digit"
        )
    if "rustdesk" in name.lower():
        raise BrandError("app_name must not contain RustDesk")

    # Goes into C resource, TOML, XML and Dart literals. The MSI code page is 1252.
    if not re.fullmatch(r"[A-Za-z0-9 .,()_-]{1,64}", brand["company"]):
        raise BrandError("company: English letters, digits, spaces and .,()_- only")

    for key in ("website_url", "privacy_url", "source_url"):
        if brand[key] and not re.fullmatch(
            r"https?://[A-Za-z0-9._~:/?#@!()*+,;=%-]+", brand[key]
        ):
            raise BrandError(f"{key} must be empty or an http(s) URL")

    server, key = brand["server"], brand["server_public_key"]
    if bool(server) != bool(key):
        raise BrandError("server and server_public_key must be set together")
    if server:
        if not re.fullmatch(r"[A-Za-z0-9]([A-Za-z0-9.-]*[A-Za-z0-9])?(:\d{1,5})?", server):
            raise BrandError("server must be a host name or IPv4 address, without http://")
        try:
            decoded = base64.b64decode(key, validate=True)
        except binascii.Error as e:
            raise BrandError(f"server_public_key is not base64: {e}") from e
        if len(decoded) != 32:
            raise BrandError(
                f"server_public_key must be 32 bytes (id_ed25519.pub), got {len(decoded)}"
            )


def warnings(brand):
    if not brand["server"]:
        yield "server is empty: this build uses the public RustDesk servers, for testing only"
    if not brand["source_url"]:
        yield "source_url is empty: AGPL-3.0 requires offering the source to everyone who gets the app"


def replacements(brand):
    """{file: [(pattern with one group around the value, new value)]}"""
    name, company = brand["app_name"], brand["company"]
    exe = exe_name(brand)
    description = f"{name} Remote Desktop"
    copyright_line = (
        f"Copyright © {COPYRIGHT_YEAR} {company}. "
        f"Based on RustDesk, Copyright © {COPYRIGHT_YEAR} {UPSTREAM_COPYRIGHT}"
    )

    def rc(field):
        return rf'VALUE "{field}", "([^"]*)"'

    def rust(const):
        return rf'const {const}: &str = "([^"]*)";'

    def dart(const):
        return rf"const {const} = '([^']*)';"

    def toml(key):
        return rf'(?m)^{key} = "([^"\r\n]*)"'

    winres = [
        (toml("LegalCopyright"), copyright_line),
        (toml("ProductName"), name),
        (toml("FileDescription"), description),
        (toml("OriginalFilename"), exe),
    ]
    return {
        "src/brand.rs": [
            (rust("APP_NAME"), name),
            (rust("SERVER"), brand["server"]),
            (rust("SERVER_PUBLIC_KEY"), brand["server_public_key"]),
            (
                r"const HIDE_ACCOUNT: bool = (true|false);",
                "true" if brand["hide_account"] else "false",
            ),
        ],
        "flutter/lib/brand.dart": [
            (dart("kBrandCompany"), company),
            (dart("kBrandWebsiteUrl"), brand["website_url"]),
            (dart("kBrandPrivacyUrl"), brand["privacy_url"]),
            (dart("kBrandSourceUrl"), brand["source_url"]),
        ],
        "flutter/windows/runner/Runner.rc": [
            (rc("CompanyName"), company),
            (rc("FileDescription"), description),
            (rc("InternalName"), name.lower()),
            (rc("LegalCopyright"), copyright_line),
            (rc("OriginalFilename"), exe),
            (rc("ProductName"), name),
        ],
        "Cargo.toml": winres,
        "libs/portable/Cargo.toml": winres,
    }


def exe_name(brand):
    return brand["app_name"].lower() + ".exe"


def substitute(text, pattern, value, where):
    matches = list(re.finditer(pattern, text))
    if len(matches) != 1:
        raise BrandError(f"{where}: expected one match for {pattern!r}, found {len(matches)}")
    start, end = matches[0].span(1)
    return text[:start] + value + text[end:]


def apply(brand, root=ROOT, write=True):
    """Return the files that differ from the brand, updating them if write is set."""
    changed = []
    for relative, rules in replacements(brand).items():
        path = Path(root) / relative
        # newline="" keeps the line endings of the checkout.
        with open(path, encoding="utf-8", newline="") as f:
            old = f.read()
        new = old
        for pattern, value in rules:
            new = substitute(new, pattern, value, relative)
        if new != old:
            changed.append(relative)
            if write:
                with open(path, "w", encoding="utf-8", newline="") as f:
                    f.write(new)
    return changed


def msi_links(brand):
    """Value for --custom-arp of res/msi/preprocess.py: links shown in Installed apps."""
    url = brand["website_url"] or brand["source_url"]
    entries = {"Contact": {"msi": "ARPCONTACT", "v": url or brand["company"]}}
    # An empty property value is invalid in WiX, so without a URL the upstream links stay.
    if url:
        entries["HelpLink"] = {"msi": "ARPHELPLINK", "v": url}
        entries["ReadMe"] = {"msi": "ARPREADME", "v": url}
    return json.dumps(entries, separators=(",", ":"))


def github_env(brand):
    return {
        "BRAND_APP_NAME": brand["app_name"],
        "BRAND_EXE": exe_name(brand),
        "BRAND_COMPANY": brand["company"],
        "BRAND_MSI_LINKS": msi_links(brand),
    }


def main():
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    parser.add_argument("--check", action="store_true")
    parser.add_argument("--github-env", metavar="FILE")
    args = parser.parse_args()

    try:
        brand = load_brand()
        changed = apply(brand, write=not args.check)
    except (BrandError, OSError) as e:
        print(f"error: {e}", file=sys.stderr)
        return 1

    prefix = "::warning::" if os.environ.get("GITHUB_ACTIONS") else "warning: "
    for message in warnings(brand):
        print(prefix + message)
    if args.check and changed:
        print("error: run branding/apply_brand.py, out of date: " + ", ".join(changed))
        return 1
    if args.github_env:
        with open(args.github_env, "a", encoding="utf-8") as f:
            for key, value in github_env(brand).items():
                f.write(f"{key}={value}\n")
    print(f"{brand['app_name']}: " + (", ".join(changed) if changed else "nothing to change"))
    return 0


if __name__ == "__main__":
    sys.exit(main())
