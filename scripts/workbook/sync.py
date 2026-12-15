"""Synchronize explicitly selected workbook records."""

import argparse
import csv
import shutil
import subprocess
import sys
from datetime import datetime
from pathlib import Path
from tempfile import TemporaryDirectory

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT))

from openpyxl import load_workbook
from openpyxl.styles import Font, PatternFill
from openpyxl.utils import get_column_letter
from openpyxl.worksheet.datavalidation import DataValidation

from scripts.workbook.manager import (
    DEFAULT_WORKBOOK,
    workbook_data,
    validate,
)

TARGETS = {
    "Species": "plant_species",
    "Cultivars": "plant_cultivar",
    "Suppliers": "grower",
    "Products": None,
}


def upgrade(path):
    wb = load_workbook(path)

    changed = False

    for name in TARGETS:
        ws = wb[name]
        headers = [cell.value for cell in ws[1]]

        if "sync_action" in headers:
            continue

        column = ws.max_column + 1
        letter = get_column_letter(column)

        cell = ws.cell(1, column, "sync_action")
        cell.font = Font(color="FFFFFF", bold=True)
        cell.fill = PatternFill("solid", fgColor="285943")

        ws.column_dimensions[letter].width = 20

        dv = DataValidation(
            type="list",
            formula1='"skip,update"',
            allow_blank=True,
        )

        dv.showErrorMessage = True
        dv.errorStyle = "stop"

        ws.add_data_validation(dv)
        dv.add(f"{letter}2:{letter}10000")

        for row in range(2, ws.max_row + 1):
            ws.cell(row, column, "skip")

        # Remove and recreate table metadata on next
        # workbook build; keep current table unchanged.
        changed = True

    if not changed:
        print("Workbook already upgraded.")
        return

    stamp = datetime.now().strftime("%Y%m%d-%H%M%S")

    backup = path.with_name(
        f"{path.stem}-backup-{stamp}.xlsx"
    )

    shutil.copy2(path, backup)

    temporary = path.with_suffix(".tmp.xlsx")
    wb.save(temporary)
    temporary.replace(path)

    print("Workbook synchronization controls added.")
    print("Backup:", backup)


def selected_records(data):
    result = {}

    for name in TARGETS:
        fields, rows = data[name]

        if "sync_action" not in fields:
            raise ValueError(
                f"{name}: workbook upgrade required"
            )

        selected = []

        for row in rows:
            action = row.get("sync_action", "")

            if action not in ("", "skip", "update"):
                raise ValueError(
                    f"{name}: invalid sync action"
                )

            if action != "update":
                continue

            if row.get("review_status") != "approved":
                raise ValueError(
                    f"{name}: selected record is not approved"
                )

            selected.append(row)

        result[name] = (fields, selected)

    return result


def run_command(arguments):
    subprocess.run(
        [
            sys.executable,
            "-m",
            "scripts.catalog",
            *arguments,
        ],
        cwd=ROOT,
        check=True,
    )


def sync(path, apply=False, overwrite=False):
    data = workbook_data(path)
    validate(data)

    selection = selected_records(data)

    print("\n=== SYNCHRONIZATION SELECTION ===")

    for name, (_, rows) in selection.items():
        print(f"{name}: {len(rows)} selected")

    if not any(rows for _, rows in selection.values()):
        print("Nothing selected. No Shopify changes made.")
        return

    with TemporaryDirectory(
        prefix="catalog-sync-"
    ) as directory:

        commands = []

        for name, kind in TARGETS.items():
            fields, rows = selection[name]

            if not rows:
                continue

            csv_path = Path(directory) / f"{name}.csv"

            with csv_path.open(
                "w", encoding="utf-8-sig", newline=""
            ) as f:
                writer = csv.DictWriter(
                    f, fieldnames=fields
                )
                writer.writeheader()
                writer.writerows(rows)

            if kind:
                arguments = [
                    "import-records",
                    "--type", kind,
                    "--file", str(csv_path),
                    "--update",
                ]

                if overwrite:
                    arguments.append("--overwrite")

            else:
                arguments = [
                    "enrich",
                    "--file", str(csv_path),
                ]

            commands.append((name, arguments))

        # Preflight every selected worksheet before writing.
        print("\n=== PREFLIGHT ===")

        for name, arguments in commands:
            print(f"\n--- {name} ---", flush=True)
            run_command(arguments)

        if not apply:
            print("\nDry run complete. No changes made.")
            return

        print("\n=== APPLY ===")

        for name, arguments in commands:
            print(f"\n--- {name} ---", flush=True)
            run_command([*arguments, "--apply"])

        print("\n=== VERIFY ===")

        for name, arguments in commands:
            print(f"\n--- {name} ---", flush=True)
            run_command(arguments)

        print("\nSynchronization complete.")


def main():
    parser = argparse.ArgumentParser()

    parser.add_argument(
        "--file", type=Path,
        default=DEFAULT_WORKBOOK,
    )

    parser.add_argument(
        "--upgrade", action="store_true"
    )

    parser.add_argument(
        "--apply", action="store_true"
    )

    parser.add_argument(
        "--overwrite-content", action="store_true"
    )

    args = parser.parse_args()

    if args.upgrade:
        if args.apply:
            parser.error("--upgrade cannot use --apply")

        upgrade(args.file)
        return

    sync(
        args.file,
        args.apply,
        args.overwrite_content,
    )


if __name__ == "__main__":
    main()
