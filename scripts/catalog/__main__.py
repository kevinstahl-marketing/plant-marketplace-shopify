"""Rare and Rooted catalog administration CLI."""

import argparse
import subprocess
import sys
from pathlib import Path

from scripts.shared.console import Console

ROOT = Path(__file__).resolve().parents[2]

COMMANDS = {
    "navigation": (
        "module:scripts.catalog.navigation",
        "Manage native catalog navigation",
    ),
    "collection_images": (
        "module:scripts.catalog.collection_images",
        "Assign approved collection imagery",
    ),
    "recommendations": (
        "module:scripts.catalog.recommendations",
        "Manage botanical product recommendations",
    ),
    "publish_inventory": (
        "module:scripts.catalog.publish_inventory",
        "Publish verified supplier inventory",
    ),
    "classify_merchandise": (
        "module:scripts.catalog.classify_merchandise",
        "Repair storefront classifications",
    ),
    "acceptance": (
        "scripts/catalog/acceptance.py",
        "Run catalog infrastructure acceptance checks",
    ),
    "refresh": (
        "scripts/workbook/refresh.py",
        "Refresh live Shopify records without overwriting local edits",
    ),
    "media": (
        "scripts/media/manage.py",
        "Upload and assign approved catalog images",
    ),
    "maintain": (
        "scripts/inventory/maintain.py",
        "Maintain approved supplier prices and stock",
    ),
    "intake": (
        "scripts/inventory/intake.py",
        "Import supplier availability into the workbook",
    ),
    "reconcile": (
        "scripts/inventory/reconcile.py",
        "Reconcile Shopify creation receipts",
    ),
    "inventory": (
        "scripts/inventory/create_products.py",
        "Validate and create approved supplier inventory",
    ),
    "sync": (
        "scripts/workbook/sync.py",
        "Synchronize selected workbook records",
    ),
    "workbook": (
        "scripts/workbook/manager.py",
        "Build, validate and stage the master Excel workbook",
    ),
    "relate": (
        "scripts/catalog/relate_collections.py",
        "Synchronize related collection references",
    ),
    "export": (
        "scripts/catalog/export_products.py",
        "Export the current Shopify product catalog",
    ),
    "enrich": (
        "scripts/catalog/enrich_products.py",
        "Enrich products with approved relationships",
    ),
    "collections": (
        "scripts/catalog/create_collections.py",
        "Provision managed collection configurations",
    ),
    "schema": (
        "scripts/content/provision_definitions.py",
        "Inspect or provision content definitions",
    ),
    "import-records": (
        "scripts/content/import_records.py",
        "Import approved content records",
    ),
    "activate": (
        "scripts/content/activate_records.py",
        "Activate approved content records",
    ),
}


def main():
    parser = argparse.ArgumentParser(
        prog="python3 -m scripts.catalog",
        description="Rare and Rooted catalog administration",
    )

    subparsers = parser.add_subparsers(
        dest="command",
        required=True,
    )

    for name, (_, description) in COMMANDS.items():
        subparsers.add_parser(
            name,
            help=description,
            add_help=False,
        )

    args, remaining = parser.parse_known_args()

    script, _ = COMMANDS[args.command]

    verbose = "--verbose" in remaining
    remaining = [
        arg for arg in remaining
        if arg != "--verbose"
    ]

    console = Console(verbose=verbose)

    with subprocess.Popen(
        [
            sys.executable,
            "-u",
            *(
                ["-m", script.removeprefix("module:")]
                if script.startswith("module:")
                else [str(ROOT / script)]
            ),
            *remaining,
        ],
        cwd=ROOT,
        stdout=subprocess.PIPE,
        stderr=subprocess.STDOUT,
        text=True,
        bufsize=1,
    ) as process:
        for line in process.stdout:
            console.write(line)

        result = process.wait()

    console.summary()

    return result


if __name__ == "__main__":
    raise SystemExit(main())
