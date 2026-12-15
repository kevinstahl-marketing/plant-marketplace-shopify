"""Refresh live catalog data without destroying local workbook edits."""

import argparse
import csv
import json
import subprocess
import sys

from datetime import datetime
from pathlib import Path
from tempfile import TemporaryDirectory

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT))

from openpyxl import load_workbook
from openpyxl.utils import get_column_letter
from openpyxl.worksheet.table import TableColumn

from scripts.shared.shopify_admin import ShopifyAdmin
from scripts.inventory.intake import save_with_backup
from scripts.workbook.manager import (
    DEFAULT_WORKBOOK,
    workbook_data,
    validate,
)

KINDS = {
    "Species": "plant_species",
    "Cultivars": "plant_cultivar",
    "Suppliers": "grower",
}

QUERY = """
query Records($type: String!, $after: String) {
  metaobjects(type: $type, first: 100, after: $after) {
    nodes {
      id
      handle
      fields {
        key
        value
        type
      }
      capabilities {
        publishable {
          status
        }
      }
    }
    pageInfo {
      hasNextPage
      endCursor
    }
  }
}
"""


def text(value):
    return "" if value is None else str(value)


def fetch_records(admin, kind):
    cursor = None
    records = []

    while True:
        page = admin.graphql(
            QUERY,
            {"type": kind, "after": cursor},
        )["metaobjects"]

        records.extend(page["nodes"])

        if not page["pageInfo"]["hasNextPage"]:
            return records

        cursor = page["pageInfo"]["endCursor"]


def plain_rich_text(value):
    """Convert only simple text paragraphs without losing formatting."""

    root = json.loads(value)

    if root.get("type") != "root":
        return None

    paragraphs = []

    for paragraph in root.get("children", []):
        if paragraph.get("type") != "paragraph":
            return None

        children = paragraph.get("children", [])

        for child in children:
            if (
                child.get("type") != "text"
                or set(child) - {"type", "value"}
            ):
                return None

        paragraphs.append("".join(
            child.get("value", "")
            for child in children
        ))

    return "\n\n".join(paragraphs)


def live_record(record, handles):
    result = {
        "handle": record["handle"],
        "shopify_metaobject_id": record["id"],
        "shopify_status": (
            record["capabilities"]["publishable"]["status"]
        ),
    }

    for field in record["fields"]:
        value = field["value"]

        if value is None:
            continue

        key = field["key"]
        kind = field["type"]

        if kind == "metaobject_reference":
            if value in handles:
                result[f"{key}_handle"] = handles[value]

        elif kind == "rich_text_field":
            converted = plain_rich_text(value)

            if converted is not None:
                result[key] = converted

        elif kind in (
            "single_line_text_field",
            "multi_line_text_field",
            "list.single_line_text_field",
            "url",
        ):
            result[key] = value

    return result


def merge_value(local, live, selected=False):
    if not live or local == live:
        return local, False

    if not local and not selected:
        return live, False

    return local, True


def add_header(ws, name):
    headers = [cell.value for cell in ws[1]]

    if name in headers:
        return headers.index(name) + 1

    column = ws.max_column + 1

    cell = ws.cell(1, column, name)
    cell._style = ws.cell(1, 1)._style

    ws.column_dimensions[
        get_column_letter(column)
    ].width = 26

    return column


def write_text(ws, row, column, value):
    cell = ws.cell(row, column, text(value))
    cell.data_type = "s"


def refresh_sheet(ws, incoming, identity, conflicts):
    headers = {
        cell.value: cell.column
        for cell in ws[1]
    }

    for field in [
        "shopify_metaobject_id",
        "shopify_status",
    ]:
        if ws.title in KINDS:
            headers[field] = add_header(ws, field)

    existing = {}

    for row in range(2, ws.max_row + 1):
        key = text(
            ws.cell(row, headers[identity]).value
        )

        if key:
            if key in existing:
                raise ValueError(
                    f"{ws.title}: duplicate identity {key}"
                )

            existing[key] = row

    added = 0
    filled = 0

    incoming_keys = set()

    for record in incoming:
        key = record[identity]

        if key in incoming_keys:
            raise ValueError("Duplicate live identity")

        incoming_keys.add(key)

        if key not in existing:
            row = ws.max_row + 1

            for field, value in record.items():
                if field in headers:
                    write_text(
                        ws, row, headers[field], value
                    )

            if "review_status" in headers:
                write_text(
                    ws, row, headers["review_status"],
                    "pending"
                )

            if "sync_action" in headers:
                write_text(
                    ws, row, headers["sync_action"], "skip"
                )

            added += 1
            continue

        row = existing[key]

        selected = (
            "sync_action" in headers
            and text(ws.cell(
                row, headers["sync_action"]
            ).value) not in ("", "skip")
        )

        for field, live in record.items():
            if field not in headers:
                continue

            if field in ("review_status", "sync_action"):
                continue

            column = headers[field]
            local = text(ws.cell(row, column).value)
            live = text(live)

            if field == "shopify_status":
                if local != live:
                    write_text(ws, row, column, live)
                    filled += 1

                continue

            value, conflict = merge_value(
                local, live, selected
            )

            if conflict:
                conflicts.append({
                    "worksheet": ws.title,
                    "identity": key,
                    "field": field,
                    "workbook_value": local,
                    "shopify_value": live,
                })

            elif value != local:
                write_text(ws, row, column, value)
                filled += 1

    print(
        f"{ws.title}: added={added}, "
        f"filled={filled}, live={len(incoming)}"
    )

    return added + filled


def extend_tables(wb):
    """Include newly added records and columns in Excel tables."""

    for ws in wb.worksheets:
        for table in ws.tables.values():
            headers = [cell.value for cell in ws[1]]

            if not table.tableColumns:
                continue

            for index in range(
                len(table.tableColumns), len(headers)
            ):
                table.tableColumns.append(
                    TableColumn(
                        id=index + 1,
                        name=headers[index],
                    )
                )

            table.ref = (
                f"A1:{get_column_letter(ws.max_column)}"
                f"{ws.max_row}"
            )

            if table.autoFilter:
                table.autoFilter.ref = table.ref


def refresh(path, apply=False):
    validate(workbook_data(path))

    admin = ShopifyAdmin()

    fetched = {
        name: fetch_records(admin, kind)
        for name, kind in KINDS.items()
    }

    handles = {
        record["id"]: record["handle"]
        for records in fetched.values()
        for record in records
    }

    wb = load_workbook(path)
    conflicts = []
    changes = 0

    for name, records in fetched.items():
        incoming = [
            live_record(record, handles)
            for record in records
        ]

        changes += refresh_sheet(
            wb[name], incoming, "handle", conflicts
        )

    with TemporaryDirectory() as directory:
        output = Path(directory) / "products.csv"

        subprocess.run([
            sys.executable,
            "-m", "scripts.catalog",
            "export",
            "--output", str(output),
        ], cwd=ROOT, check=True)

        with output.open(
            encoding="utf-8-sig", newline=""
        ) as f:
            products = list(csv.DictReader(f))

        changes += refresh_sheet(
            wb["Products"], products,
            "product_id", conflicts
        )

    print("Refresh changes:", changes)
    print("Conflicts preserved:", len(conflicts))

    stamp = datetime.now().strftime(
        "%Y%m%d-%H%M%S-%f"
    )

    if conflicts:
        report = ROOT / "data/private" / (
            f"refresh-conflicts-{stamp}.csv"
        )

        with report.open(
            "x", encoding="utf-8-sig", newline=""
        ) as f:
            writer = csv.DictWriter(
                f,
                fieldnames=list(conflicts[0]),
            )
            writer.writeheader()
            writer.writerows(conflicts)

        print("Conflict report:", report)

    if not apply:
        print("Dry run. Workbook unchanged.")
        return

    extend_tables(wb)

    # Validate the prospective workbook before replacing it.
    with TemporaryDirectory() as directory:
        candidate = Path(directory) / "candidate.xlsx"
        wb.save(candidate)
        validate(workbook_data(candidate))

    save_with_backup(wb, path)

    print("Live refresh complete.")


def main():
    parser = argparse.ArgumentParser()

    parser.add_argument(
        "--file", type=Path,
        default=DEFAULT_WORKBOOK,
    )

    parser.add_argument(
        "--apply", action="store_true"
    )

    args = parser.parse_args()

    refresh(args.file, args.apply)


if __name__ == "__main__":
    main()
