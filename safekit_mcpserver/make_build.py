# Copyright 2026 Eviden
"""Build script: clean, build wheels, assemble build/ and create zip."""

import shutil
import subprocess
import sys
from pathlib import Path

import re

ROOT = Path(__file__).resolve().parent
BUILD_DIR = ROOT / "build"
DIST_DIR = ROOT / "dist"


def run(cmd: list[str], cwd: Path = ROOT) -> None:
    print(f">>> {' '.join(cmd)}")
    subprocess.run(cmd, cwd=cwd, check=True)


def get_workspace_members() -> list[str]:
    """Parse workspace members from pyproject.toml."""
    pyproject = ROOT / "pyproject.toml"
    text = pyproject.read_text()
    match = re.search(r'\[tool\.uv\.workspace\]\s*\n\s*members\s*=\s*\[([^\]]*)\]', text)
    if not match:
        return []
    return re.findall(r'"([^"]+)"', match.group(1))


def check_workspace_members(members: list[str]) -> None:
    """Pre-build: verify that all declared workspace members exist on disk."""
    missing = [m for m in members if not (ROOT / m).is_dir()]
    if missing:
        print("ERROR: workspace members missing on disk:", file=sys.stderr)
        for m in missing:
            print(f"  - {m}/", file=sys.stderr)
        sys.exit(1)


def check_built_wheels(members: list[str]) -> None:
    """Post-build: verify that every workspace member produced a wheel."""
    # Also include the root package itself
    pyproject = ROOT / "pyproject.toml"
    text = pyproject.read_text()
    expected = list(members)
    name_match = re.search(r'name\s*=\s*"([^"]+)"', text)
    if name_match:
        expected.append(name_match.group(1).replace("-", "_"))
    # Check each expected package has a corresponding .whl
    built = [whl.name for whl in DIST_DIR.glob("*.whl")]
    missing = []
    for pkg in expected:
        normalized = pkg.replace("-", "_")
        if not any(whl.startswith(normalized + "-") for whl in built):
            missing.append(pkg)
    if missing:
        print("ERROR: expected wheels not generated:", file=sys.stderr)
        for m in missing:
            print(f"  - {m}", file=sys.stderr)
        print(f"Only found: {built}", file=sys.stderr)
        sys.exit(1)


def main() -> None:
    # 0. Pre-flight checks
    members = get_workspace_members()
    check_workspace_members(members)

    # 1. Remove old .whl from build/
    for whl in BUILD_DIR.glob("*.whl"):
        print(f"Removing {whl.name}")
        whl.unlink()

    for whl in DIST_DIR.glob("*.whl"):
        print(f"Removing {whl.name}")
        whl.unlink()


    # 2. Build 
    run(["uv", "build", "--wheel", "--all-packages"], cwd=ROOT)

    # 3. Verify all workspace members produced a wheel
    check_built_wheels(members)

    # 4. Copy .whl files from dist/ to build/
    
    for whl in DIST_DIR.glob("*.whl"):
        dest = BUILD_DIR / whl.name
        print(f"Copying {whl.name} -> build/")
        shutil.copy2(whl, dest)

    # 5. Copy license and attribution files into the distribution
    for name in ("LICENSE", "NOTICE"):
        source = ROOT / name
        dest = BUILD_DIR / name
        print(f"Copying {name} -> build/")
        shutil.copy2(source, dest)

    # 6. Create safekit-mcpserver.zip from build/ contents
    zip_path = ROOT / "safekit-mcpserver"
    shutil.make_archive(str(zip_path), "zip", root_dir=BUILD_DIR)
    print(f"Created {zip_path}.zip")


if __name__ == "__main__":
    main()
