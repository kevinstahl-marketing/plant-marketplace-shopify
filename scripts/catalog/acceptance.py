"""Read-only release acceptance for catalog infrastructure."""

import argparse
import subprocess
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT))

from scripts.workbook.manager import DEFAULT_WORKBOOK


def run(label, arguments):
    print(f"\n=== {label} ===", flush=True)

    subprocess.run(
        arguments,
        cwd=ROOT,
        check=True,
    )


def catalog(label, *arguments):
    run(label, [
        sys.executable,
        "-m",
        "scripts.catalog",
        *arguments,
    ])


def main():
    parser = argparse.ArgumentParser()

    parser.add_argument(
        "--live", action="store_true"
    )

    args = parser.parse_args()

    run("Python syntax", [
        sys.executable,
        "-m", "compileall", "-q", "scripts",
    ])

    run("Regression tests", [
        sys.executable,
        "-m", "unittest",
        "discover", "-s", "tests",
    ])

    run("Git whitespace", [
        "git", "diff", "--check",
    ])

    run("Theme validation", [
        "shopify", "theme", "check",
    ])

    run("Private data protection", [
        "git", "check-ignore",
        "data/private/acceptance.xlsx",
        "data/staging/acceptance.csv",
        ".env",
    ])

    tracked = subprocess.check_output([
        "git", "ls-files", "-z",
    ], cwd=ROOT).decode().split("\0")

    forbidden = [
        path for path in tracked
        if path.startswith((
            "data/private/",
            "data/staging/",
        ))
        or path == ".env"
        or (
            Path(path).name.startswith(".env.")
            and not path.endswith(".example")
        )
    ]

    if forbidden:
        raise RuntimeError(
            f"Private files tracked: {forbidden}"
        )

    print("Private tracked files: 0")

    if DEFAULT_WORKBOOK.exists():
        catalog(
            "Workbook validation",
            "workbook", "validate",
        )
    else:
        print(
            "Private workbook absent; "
            "workbook acceptance skipped."
        )

        if args.live:
            raise RuntimeError(
                "Live acceptance requires workbook"
            )

    if args.live:
        catalog("Live schema", "schema")
        catalog("Collection configuration", "collections")
        catalog("Related collections", "relate")

        catalog(
            "Non-destructive live refresh",
            "refresh",
        )

        catalog(
            "Selected content updates",
            "sync",
        )

        catalog(
            "Draft inventory planning",
            "inventory",
        )

        catalog(
            "Commercial maintenance planning",
            "maintain",
        )

        catalog(
            "Media planning",
            "media",
        )

    print("\n=== ACCEPTANCE COMPLETE ===")
    print("Infrastructure checks passed.")
    print("No Shopify mutations performed.")
    print("Live mutation and browser acceptance remain separate.")


if __name__ == "__main__":
    main()
