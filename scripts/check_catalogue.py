#!/usr/bin/env python3
"""Checks that .bee-catalogue/catalogue.yaml pins each task agent at the version
and checksum of its folder, as the server checks on every sync.

A pack change that does not update its catalogue entry is refused by every
server reading this repository ("checksum mismatch", "version X in the catalogue
and Y in its manifest"), so the task agent can no longer be installed or updated.

The checksum is the one runbook-server's `beelint` prints (pack.Bee.Checksum):
sha256 over one line per file of the folder, in path order,
"<sha256 of the file>  <path relative to the folder>\\n".

Usage: python3 scripts/check_catalogue.py [--fix]
  --fix rewrites each entry's version and checksum in place."""

import hashlib
import os
import re
import sys

import yaml

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
CATALOGUE = os.path.join(ROOT, ".bee-catalogue", "catalogue.yaml")


def folder_checksum(folder):
    lines = []
    for dirpath, _, names in os.walk(folder):
        for name in names:
            path = os.path.join(dirpath, name)
            rel = os.path.relpath(path, folder).replace(os.sep, "/")
            with open(path, "rb") as f:
                lines.append((rel, hashlib.sha256(f.read()).hexdigest()))
    h = hashlib.sha256()
    for rel, digest in sorted(lines):
        h.update(f"{digest}  {rel}\n".encode())
    return h.hexdigest()


def manifest_version(folder):
    with open(os.path.join(folder, ".bee", "bee.yaml")) as f:
        return str((yaml.safe_load(f) or {}).get("version", ""))


def check(root=ROOT):
    """Problems, one sentence each, and the (name, version, checksum) each entry should pin."""
    with open(os.path.join(root, ".bee-catalogue", "catalogue.yaml")) as f:
        catalogue = yaml.safe_load(f) or {}
    errs, want = [], []
    for entry in catalogue.get("bees") or []:
        name, source = entry.get("name"), entry.get("source", "")
        folder = os.path.normpath(os.path.join(root, source))
        if not os.path.isdir(folder):
            errs.append(f"{name}: source {source} is not a folder")
            continue
        version, checksum = manifest_version(folder), folder_checksum(folder)
        want.append((name, version, checksum))
        if str(entry.get("version")) != version:
            errs.append(f"{name}: catalogue pins version {entry.get('version')}, its manifest is {version}")
        if entry.get("checksum") != checksum:
            errs.append(f"{name}: catalogue checksum {entry.get('checksum')} does not match the folder ({checksum})")
    return errs, want


def fix(want, path=CATALOGUE):
    """Rewrites each entry's version and checksum lines, keeping the rest of the file as written."""
    with open(path) as f:
        text = f.read()
    for name, version, checksum in want:
        block = re.compile(
            r"(- name: " + re.escape(name) + r"\n(?:[ \t]+\S.*\n)*?[ \t]+version: )\S+(\n(?:[ \t]+\S.*\n)*?[ \t]+checksum: )\S+"
        )
        text, n = block.subn(lambda m: m.group(1) + version + m.group(2) + checksum, text, count=1)
        if n != 1:
            raise SystemExit(f"{name}: could not find its version and checksum lines to fix")
    with open(path, "w") as f:
        f.write(text)


def main():
    errs, want = check()
    if "--fix" in sys.argv[1:]:
        fix(want)
        errs, _ = check()
    for e in errs:
        print(f"ERROR .bee-catalogue/catalogue.yaml: {e}")
    if errs:
        print("Update each entry's version and checksum: python3 scripts/check_catalogue.py --fix")
        sys.exit(1)
    print(f"catalogue OK ({len(want)} task agents pinned)")


if __name__ == "__main__":
    main()
