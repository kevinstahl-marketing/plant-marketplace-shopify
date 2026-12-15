"""Import supplier availability into the private catalog workbook."""

import argparse
import csv
import shutil
import sys

from datetime import datetime
from decimal import Decimal, ROUND_CEILING
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT))

from openpyxl import load_workbook

from scripts.workbook.manager import DEFAULT_WORKBOOK


def suggested_price(cost, margin):
    cost = Decimal(str(cost))
    margin = Decimal(str(margin))

    if not cost.is_finite() or cost <= 0:
        raise ValueError("Cost must be positive")

    if not margin.is_finite() or not 0 < margin < 1:
        raise ValueError("Margin must be between 0 and 1")

    price = cost / (1 - margin)

    # Round upward to a whole-dollar retail price.
    return str(price.quantize(
        Decimal("1"), rounding=ROUND_CEILING
    ))


def normalize(value):
    return " ".join(
        str(value or "").casefold().split()
    )


def worksheet_rows(ws):
    headers = [cell.value for cell in ws[1]]

    return [
        {
            key: str(value if value is not None else "").strip()
            for key, value in zip(headers, row)
        }
        for row in ws.iter_rows(
            min_row=2, values_only=True
        )
        if any(value is not None for value in row)
    ]


def alias_index(rows):
    result = {}
    conflicts = set()

    for row in rows:
        if row.get("review_status") != "approved":
            continue

        key = (
            normalize(row.get("supplier_handle")),
            normalize(row.get("raw_name")),
        )

        identity = (
            row.get("species_handle", ""),
            row.get("cultivar_handle", ""),
        )

        if key in result and result[key] != identity:
            conflicts.add(key)

        result[key] = identity

    for key in conflicts:
        result.pop(key, None)

    return result


def prepare(rows, existing, aliases, margin=None):
    indexed = {
        (
            row.get("supplier_handle"),
            row.get("source_row_id"),
        ): row
        for row in existing
    }

    incoming = set()
    prepared = []
    unchanged = 0

    for source in rows:
        row = dict(source)
        row["availability_status"] = (
            row.get("availability_status") or "unknown"
        )

        for field in [
            "supplier_handle",
            "source_row_id",
            "raw_plant_name",
        ]:
            if not row.get(field):
                raise ValueError(
                    f"Missing supplier field: {field}"
                )

        key = (
            row["supplier_handle"],
            row["source_row_id"],
        )

        if key in incoming:
            raise ValueError(
                f"Duplicate incoming source row: {key}"
            )

        incoming.add(key)

        if key in indexed:
            old = dict(indexed[key])
            old["availability_status"] = (
                old.get("availability_status") or "unknown"
            )

            raw_fields = [
                "raw_plant_name",
                "raw_size",
                "supplier_sku",
                "wholesale_cost",
                "reported_quantity",
                "nursery_location",
                "raw_notes",
                "availability_status",
            ]

            if any(
                row.get(field, "") != old.get(field, "")
                for field in raw_fields
            ):
                raise ValueError(
                    f"Existing supplier row changed: {key}. "
                    "Review as an inventory update."
                )

            unchanged += 1
            continue

        alias_key = (
            normalize(row["supplier_handle"]),
            normalize(row["raw_plant_name"]),
        )

        identity = aliases.get(alias_key)

        if identity:
            row["species_handle"] = (
                row.get("species_handle") or identity[0]
            )
            row["cultivar_handle"] = (
                row.get("cultivar_handle") or identity[1]
            )

        if (
            margin is not None
            and row.get("wholesale_cost")
            and not row.get("retail_price")
        ):
            row["retail_price"] = suggested_price(
                row["wholesale_cost"], margin
            )

        # Every incoming listing requires review.
        row["review_status"] = "pending"
        row["sync_action"] = "skip"

        row["availability_status"] = (
            row.get("availability_status") or "unknown"
        )

        if row["availability_status"] not in (
            "available",
            "unavailable",
            "unknown",
            "not-for-sale",
        ):
            raise ValueError("Invalid availability status")

        prepared.append(row)

    return prepared, unchanged


def save_with_backup(wb, path):
    stamp = datetime.now().strftime(
        "%Y%m%d-%H%M%S-%f"
    )

    backup = path.with_name(
        f"{path.stem}-backup-{stamp}.xlsx"
    )

    shutil.copy2(path, backup)

    temporary = path.with_suffix(".tmp.xlsx")

    wb.save(temporary)
    temporary.replace(path)

    print("Workbook backup:", backup)


def main():
    parser = argparse.ArgumentParser()

    parser.add_argument(
        "--source", type=Path, required=True
    )

    parser.add_argument(
        "--file", type=Path,
        default=DEFAULT_WORKBOOK
    )

    parser.add_argument("--margin")
    parser.add_argument(
        "--apply", action="store_true"
    )

    args = parser.parse_args()

    if args.margin is not None:
        suggested_price("1", args.margin)

    wb = load_workbook(args.file)
    ws = wb["Inventory"]

    headers = [cell.value for cell in ws[1]]

    with args.source.open(
        encoding="utf-8-sig", newline=""
    ) as f:
        reader = csv.DictReader(f)

        unknown = set(reader.fieldnames or []) - set(headers)

        if unknown:
            raise ValueError(
                f"Unknown incoming columns: {sorted(unknown)}"
            )

        rows = list(reader)

    suppliers = {
        row["handle"]
        for row in worksheet_rows(wb["Suppliers"])
    }

    for row in rows:
        if row.get("supplier_handle") not in suppliers:
            raise ValueError(
                "Register the supplier in Suppliers first: "
                + str(row.get("supplier_handle"))
            )

    prepared, unchanged = prepare(
        rows,
        worksheet_rows(ws),
        alias_index(
            worksheet_rows(wb["Aliases"])
        ),
        args.margin,
    )

    resolved = sum(
        bool(row.get("species_handle")
             or row.get("cultivar_handle"))
        for row in prepared
    )

    print("Incoming rows:", len(rows))
    print("New inventory rows:", len(prepared))
    print("Unchanged:", unchanged)
    print("Botanical identity present:", resolved)
    print("Identity review needed:", len(prepared) - resolved)

    if not args.apply:
        print("Dry run. Workbook unchanged.")
        return

    if not prepared:
        print("Nothing to import.")
        return

    for record in prepared:
        ws.append([
            record.get(field, "")
            for field in headers
        ])

        for cell in ws[ws.max_row]:
            if isinstance(cell.value, str):
                cell.data_type = "s"

    save_with_backup(wb, args.file)

    print("Inventory intake complete.")


if __name__ == "__main__":
    main()
