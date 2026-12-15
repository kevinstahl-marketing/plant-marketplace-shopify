"""Rare and Rooted master catalog workbook management."""

import argparse
import csv
import json
import sys
from pathlib import Path

from openpyxl import Workbook, load_workbook
from openpyxl.styles import Font, PatternFill, Alignment
from openpyxl.utils import get_column_letter
from openpyxl.worksheet.datavalidation import DataValidation
from openpyxl.worksheet.table import Table, TableStyleInfo

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT))

DATA = ROOT / "data"
PILOT = DATA / "staging/pilot"
TEMPLATES = DATA / "templates"

DEFAULT_WORKBOOK = DATA / "private/rare-and-rooted-catalog.xlsx"

FOREST = "285943"
CANOPY = "1C2921"
FERN = "B8D69A"
IVORY = "FAFAF6"

VOCABULARY = json.loads(
    (ROOT / "scripts/catalog/vocabulary.json").read_text()
)

SHEETS = {
    "Products": "product-enrichment",
    "Species": "species",
    "Cultivars": "cultivars",
    "Suppliers": "growers",
    "Inventory": "supplier-inventory",
    "Media": "media",
    "Aliases": "identity-aliases",
    "Provenance": "provenance",
}

REVIEW_STATES = ["pending", "approved", "rejected"]


def read_csv(path):
    if not path.exists():
        return [], []

    with path.open(
        encoding="utf-8-sig", newline=""
    ) as f:
        reader = csv.DictReader(f)
        return list(reader.fieldnames or []), list(reader)


def unique_fields(*groups):
    return list(dict.fromkeys(
        field for group in groups for field in group
    ))


def merge_records(candidate, approved, updates=None):
    fields = []
    records = {}

    for path in [candidate, approved, updates]:
        if path is None:
            continue

        headers, rows = read_csv(path)
        fields = unique_fields(fields, headers)

        for row in rows:
            handle = row["handle"]

            if handle not in records:
                records[handle] = {}

            records[handle].update({
                key: value
                for key, value in row.items()
                if value not in (None, "")
            })

    return fields, list(records.values())


def source_data():
    result = {}

    for sheet, template in SHEETS.items():
        fields, _ = read_csv(
            TEMPLATES / f"{template}.csv"
        )

        source_fields, rows = read_csv(
            PILOT / f"{template}.csv"
        )

        result[sheet] = (
            unique_fields(fields, source_fields),
            rows,
        )

    # Merge approved identities over candidate data.
    for sheet, name in [
        ("Species", "species"),
        ("Cultivars", "cultivars"),
        ("Suppliers", "growers"),
    ]:
        extra = (
            PILOT / "species-update-test.csv"
            if sheet == "Species"
            else None
        )

        fields, rows = merge_records(
            PILOT / f"{name}.csv",
            PILOT / f"{name}-approved.csv",
            extra,
        )

        result[sheet] = (
            unique_fields(
                result[sheet][0],
                fields,
                ["review_status"],
            ),
            rows,
        )

    # Include live commercial identifiers for reference.
    fields, live = read_csv(
        DATA / "staging/catalog-current.csv"
    )

    enrichment_fields, enrichment = result["Products"]

    approved = {
        row["product_id"]: row for row in enrichment
    }

    products = []

    for product in live:
        merged = dict(product)
        merged.update(approved.get(product["product_id"], {}))
        products.append(merged)

    result["Products"] = (
        unique_fields(fields, enrichment_fields),
        products,
    )

    relationships = json.loads(
        (ROOT / "scripts/catalog/relationships.json").read_text()
    )

    result["Collections"] = (
        ["collection_handle", "related_handles"],
        [
            {
                "collection_handle": handle,
                "related_handles": " | ".join(targets),
            }
            for handle, targets in relationships.items()
        ],
    )

    for name in ["Products", "Species", "Cultivars", "Suppliers"]:
        fields, rows = result[name]

        if "sync_action" not in fields:
            fields.append("sync_action")

        for row in rows:
            row["sync_action"] = "skip"

    return result


def dropdown(ws, field, values):
    headers = [
        cell.value for cell in ws[1]
    ]

    if field not in headers:
        return

    column = get_column_letter(headers.index(field) + 1)

    validation = DataValidation(
        type="list",
        formula1='"' + ",".join(values) + '"',
        allow_blank=True,
    )

    validation.showErrorMessage = True
    validation.errorTitle = "Invalid value"
    validation.error = "Select an approved value."
    validation.errorStyle = "stop"

    ws.add_data_validation(validation)
    validation.add(f"{column}2:{column}10000")


def format_sheet(ws):
    ws.freeze_panes = "A2"
    ws.sheet_view.showGridLines = False
    ws.sheet_properties.tabColor = FOREST

    for cell in ws[1]:
        cell.fill = PatternFill("solid", fgColor=FOREST)
        cell.font = Font(
            color="FFFFFF", bold=True, size=11
        )
        cell.alignment = Alignment(vertical="center")

    ws.row_dimensions[1].height = 30

    for column in ws.columns:
        values = [
            len(str(cell.value or ""))
            for cell in column[:100]
        ]

        width = min(55, max(16, max(values) + 2))

        ws.column_dimensions[
            column[0].column_letter
        ].width = width

    for row in ws.iter_rows(min_row=2):
        for cell in row:
            cell.alignment = Alignment(vertical="top")

    if ws.max_row > 1:
        table = Table(
            displayName=f"Catalog{ws.title}",
            ref=ws.dimensions,
        )

        table.tableStyleInfo = TableStyleInfo(
            name="TableStyleMedium4",
            showFirstColumn=False,
            showLastColumn=False,
            showRowStripes=True,
            showColumnStripes=False,
        )

        ws.add_table(table)

    if ws.title == "Inventory":
        dropdown(ws, "sync_action", [
            "skip", "create",
            "update-price", "update-stock",
        ])
        dropdown(ws, "availability_status", [
            "available", "unavailable",
            "unknown", "not-for-sale",
        ])
        dropdown(ws, "weight_unit", [
            "lb", "oz", "kg", "g",
        ])
    elif ws.title == "Media":
        dropdown(ws, "sync_action", [
            "skip", "upload", "assign",
        ])
        dropdown(ws, "target_field", [
            "image", "logo",
        ])
        dropdown(ws, "license", [
            "owned", "supplier-permission",
            "cc0", "public-domain",
            "cc-by", "cc-by-sa",
        ])
    else:
        dropdown(ws, "sync_action", ["skip", "update"])
    dropdown(ws, "review_status", REVIEW_STATES)
    dropdown(ws, "product_form", VOCABULARY["product_forms"])
    dropdown(ws, "partner_type", VOCABULARY["partner_types"])


def build_workbook(path, overwrite=False):
    if path.exists() and not overwrite:
        raise SystemExit(
            "Workbook exists. Use --overwrite explicitly."
        )

    if path.exists() and overwrite:
        import shutil
        from datetime import datetime

        stamp = datetime.now().strftime(
            "%Y%m%d-%H%M%S-%f"
        )

        backup = path.with_name(
            f"{path.stem}-before-rebuild-{stamp}.xlsx"
        )

        shutil.copy2(path, backup)
        print("Previous workbook backed up:", backup)

    data = source_data()
    wb = Workbook()

    overview = wb.active
    overview.title = "Overview"
    overview.sheet_view.showGridLines = False
    overview.sheet_properties.tabColor = CANOPY

    overview.merge_cells("A1:D2")
    overview["A1"] = "RARE AND ROOTED"
    overview["A1"].font = Font(
        size=24, bold=True, color="FFFFFF"
    )
    overview["A1"].fill = PatternFill(
        "solid", fgColor=FOREST
    )
    overview["A1"].alignment = Alignment(
        vertical="center"
    )

    overview["A4"] = "Catalog management workbook"
    overview["A4"].font = Font(size=16, bold=True)

    overview.append([])
    overview.append(["Worksheet", "Records", "Purpose"])

    descriptions = {
        "Products": "Commercial listings and botanical relationships",
        "Species": "Shared botanical information and plant care",
        "Cultivars": "Cultivar identity and inherited characteristics",
        "Suppliers": "Partner identity and public-facing profiles",
        "Inventory": "Incoming supplier availability and costs",
        "Collections": "Related collection discovery",
        "Media": "Image sources and attribution",
        "Aliases": "Supplier names and canonical botanical identities",
        "Provenance": "Content sources and verification",
    }

    for name, (fields, rows) in data.items():
        overview.append([
            name, len(rows), descriptions[name]
        ])

        ws = wb.create_sheet(name)
        ws.append(fields)

        for record in rows:
            ws.append([
                record.get(field, "") for field in fields
            ])

            # Treat supplier-provided text as literal text,
            # never executable spreadsheet formulas.
            for cell in ws[ws.max_row]:
                if isinstance(cell.value, str):
                    cell.data_type = "s"

        format_sheet(ws)

        print(f"{name}: {len(rows)} records")

    overview.append([])
    overview.append(["OPERATING RULES"])
    overview.append(["1. Preserve existing IDs and handles."])
    overview.append(["2. Review records before approving."])
    overview.append(["3. Blank cells do not clear Shopify data."])
    overview.append(["4. Validate before synchronizing."])
    overview.append(["5. Keep this workbook private."])
    overview.append(["6. Inventory and media require separate processing."])

    overview.column_dimensions["A"].width = 46
    overview.column_dimensions["B"].width = 14
    overview.column_dimensions["C"].width = 68
    overview.column_dimensions["D"].width = 14

    path.parent.mkdir(parents=True, exist_ok=True)
    wb.save(path)

    print("\nWorkbook created:", path)


def workbook_data(path):
    wb = load_workbook(path, data_only=False)

    result = {}

    for name in [*SHEETS, "Collections"]:
        if name not in wb.sheetnames:
            raise ValueError(f"Missing worksheet: {name}")

        ws = wb[name]
        fields = [cell.value for cell in ws[1]]

        if not all(isinstance(x, str) and x for x in fields):
            raise ValueError(f"Invalid headers: {name}")

        if len(fields) != len(set(fields)):
            raise ValueError(f"Duplicate headers: {name}")

        records = []

        for row in ws.iter_rows(min_row=2):
            if all(cell.value is None for cell in row):
                continue

            if any(cell.data_type == "f" for cell in row):
                raise ValueError(
                    f"Formula not permitted: {name} row {row[0].row}"
                )

            records.append({
                field: (
                    str(cell.value).strip()
                    if cell.value is not None
                    else ""
                )
                for field, cell in zip(fields, row)
            })

        result[name] = (fields, records)

    return result


def validate(data):
    errors = []

    # Require canonical template columns.
    for name, template in SHEETS.items():
        required, _ = read_csv(
            TEMPLATES / f"{template}.csv"
        )

        fields, rows = data[name]

        missing = set(required) - set(fields)

        if missing:
            errors.append(
                f"{name}: missing columns {sorted(missing)}"
            )

    # Prevent duplicate supplier source identities.
    inventory_keys = set()

    for row in data["Inventory"][1]:
        key = (
            row.get("supplier_handle", ""),
            row.get("source_row_id", ""),
        )

        if not all(key):
            errors.append("Inventory: missing source identity")
            continue

        if key in inventory_keys:
            errors.append(
                f"Inventory: duplicate source identity {key}"
            )

        inventory_keys.add(key)

    # Detect duplicate mapped Shopify variants.
    mapped_variants = set()

    for row in data["Inventory"][1]:
        identifier = row.get("shopify_variant_id", "")

        if not identifier:
            continue

        if identifier in mapped_variants:
            errors.append(
                "Inventory: duplicate Shopify variant mapping"
            )

        mapped_variants.add(identifier)


    identities = {}

    for name in ["Species", "Cultivars", "Suppliers"]:
        records = data[name][1]
        handles = [r.get("handle", "") for r in records]

        if "" in handles:
            errors.append(f"{name}: missing handle")

        if len(handles) != len(set(handles)):
            errors.append(f"{name}: duplicate handles")

        identities[name] = set(handles)

    for name, (_, rows) in data.items():
        for index, row in enumerate(rows, start=2):
            prefix = f"{name} row {index}"

            state = row.get("review_status", "")

            if state and state not in REVIEW_STATES:
                errors.append(f"{prefix}: invalid review status")

            form = row.get("product_form", "")

            if form and form not in VOCABULARY["product_forms"]:
                errors.append(f"{prefix}: invalid product form")

            role = row.get("partner_type", "")

            if role and role not in VOCABULARY["partner_types"]:
                errors.append(f"{prefix}: invalid partner type")

            # Pending records may intentionally remain unresolved.
            if state != "approved":
                continue

            for field, target in [
                ("species_handle", "Species"),
                ("cultivar_handle", "Cultivars"),
                ("grower_handle", "Suppliers"),
                ("supplier_handle", "Suppliers"),
            ]:
                handle = row.get(field, "")

                if handle and handle not in identities[target]:
                    errors.append(
                        f"{prefix}: unresolved {field}: {handle}"
                    )

    products = data["Products"][1]
    ids = [r.get("product_id", "") for r in products]

    if "" in ids:
        errors.append("Products: missing Shopify product ID")

    if len(ids) != len(set(ids)):
        errors.append("Products: duplicate Shopify product IDs")

    for name, (_, rows) in data.items():
        print(f"{name}: {len(rows)} records")

    print("Validation errors:", len(errors))

    for error in errors[:20]:
        print("ERROR", error)

    if len(errors) > 20:
        print("Additional errors:", len(errors) - 20)

    if errors:
        raise SystemExit("Workbook validation failed.")


def stage(data, directory):
    directory.mkdir(parents=True, exist_ok=True)

    for name, filename in SHEETS.items():
        fields, rows = data[name]

        path = directory / f"{filename}.csv"

        with path.open(
            "w", encoding="utf-8-sig", newline=""
        ) as f:
            writer = csv.DictWriter(f, fieldnames=fields)
            writer.writeheader()
            writer.writerows(rows)

    print("Validated CSV files generated:", len(SHEETS))
    print("Output:", directory)


def main():
    parser = argparse.ArgumentParser()

    parser.add_argument(
        "operation",
        choices=["build", "validate", "stage"],
    )

    parser.add_argument(
        "--file",
        type=Path,
        default=DEFAULT_WORKBOOK,
    )

    parser.add_argument(
        "--output",
        type=Path,
        default=DATA / "staging/workbook",
    )

    parser.add_argument(
        "--overwrite",
        action="store_true",
    )

    args = parser.parse_args()

    if args.operation == "build":
        build_workbook(args.file, args.overwrite)
        return

    data = workbook_data(args.file)
    validate(data)

    if args.operation == "stage":
        stage(data, args.output)

    print("Operation complete. No Shopify changes made.")


if __name__ == "__main__":
    main()
