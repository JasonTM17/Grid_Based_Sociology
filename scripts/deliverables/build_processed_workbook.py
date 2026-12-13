"""Create a filterable Excel view of the processed CSV inputs for the STING submission."""
from __future__ import annotations

import csv
import re
from pathlib import Path

from openpyxl import Workbook
from openpyxl.styles import Alignment, Font, PatternFill
from openpyxl.utils import get_column_letter
from openpyxl.worksheet.hyperlink import Hyperlink

DATA = Path(__file__).resolve().parents[2] / "data" / "processed"
BOOK = "DuLieu_STING_PAPI.xlsx"
TABLES = (
    ("PAPI", "papi_panel_63_2011_2024", "Điểm PAPI theo tỉnh và năm"),
    ("Độ phủ", "papi_sting_coverage", "Số tỉnh đủ cặp điểm 4.2 và 6.1"),
    ("Thang đo", "papi_panel_scale_metadata", "Thang điểm và năm thu thập"),
    ("PAPI gốc khóa", "papi_panel_v1_LOCKED", "Bản chuẩn để đối chiếu với bảng PAPI"),
    ("Đối chiếu", "external_master_63_2011_2024", "PAPI ghép với các chỉ tiêu ngoài"),
    ("GRDP", "external_gso_grdp_63", "GRDP bình quân đầu người · triệu đồng"),
    ("Dân số", "external_gso_population_63_full", "Dân số · nghìn người và tỷ lệ đô thị (%)"),
    ("Rác thải", "external_gso_waste_63", "Rác thải · kg/người/ngày"),
    ("PCI", "external_pci_63_full", "Chỉ số năng lực cạnh tranh cấp tỉnh"),
    ("Y tế", "external_odm_health_63", "Số bệnh viện theo OD Mekong"),
    ("Nghèo", "external_poverty_63", "Tỷ lệ nghèo (%) theo nguồn từng năm"),
    ("World Bank", "external_worldbank_vnm", "Chỉ tiêu cấp quốc gia theo năm"),
)
NAVY = "12364E"
TEAL = "096760"


def parse_value(value):
    if value == "":
        return None
    if value in ("True", "False"):
        return value == "True"
    if re.fullmatch(r"-?(?:0|[1-9]\d*)", value):
        return int(value)
    if re.fullmatch(r"-?\d+(?:\.\d+)?(?:[eE][-+]?\d+)?", value):
        return float(value)
    return value


def style_row(ws, row, color, size=11):
    ws.row_dimensions[row].height = 32
    for cell in ws[row]:
        cell.fill = PatternFill("solid", fgColor=color)
        cell.font = Font(name="Calibri", size=size, bold=True, color="FFFFFF")
        cell.alignment = Alignment(vertical="center", indent=1, wrap_text=True)


def link(cell, name):
    cell.hyperlink = Hyperlink(ref=cell.coordinate, location=f"'{name}'!A1", display=cell.value)
    cell.font = Font(name="Calibri", size=11, bold=True, underline="single", color=TEAL)


def build(folder=DATA):
    wb = Workbook()
    index = wb.active
    index.title = "Mục lục"
    index.sheet_view.showGridLines = False
    index.sheet_properties.pageSetUpPr.fitToPage = True
    index.page_setup.orientation = "landscape"
    index.page_setup.fitToWidth = 1
    index.freeze_panes = "A5"
    for letter, width in zip("ABC", (23, 48, 51), strict=True):
        index.column_dimensions[letter].width = width
    index.merge_cells("A1:C1")
    index["A1"] = "NHÓM 15    /    STING × PAPI     •     Dữ liệu đã xử lý"
    style_row(index, 1, NAVY, 16)
    for row, note in (
        (2, "Chọn tên bảng để mở. Bấm « Mục lục trên mỗi trang để quay lại. Dùng bộ lọc ở hàng tiêu đề để chọn tỉnh hoặc năm."),
        (3, "Ô trống là dữ liệu thiếu. Giữ nguyên đơn vị của CSV. Các số hiển thị được làm tròn, xem giá trị trong thanh công thức."),
        (18, "Nguồn  •  data/raw/ và data/processed/external_provenance.md. Mỗi trang tương ứng một CSV cùng thư mục với tệp Excel."),
        (19, "STING  •  Hai cột được tô xanh là sd_4_2 (kiểm soát tham nhũng trong dịch vụ công) và sd_6_1 (y tế công lập)."),
    ):
        index.merge_cells(start_row=row, start_column=1, end_row=row, end_column=3)
        c = index.cell(row, 1, note)
        c.font = Font(name="Calibri", size=11, color=NAVY)
        c.alignment = Alignment(vertical="center", wrap_text=True, indent=1)
        index.row_dimensions[row].height = 33
    for col, text in enumerate(("Mở bảng", "Nội dung", "Tệp nguồn"), 1):
        index.cell(4, col, text)
    style_row(index, 4, TEAL)
    stripe = PatternFill("solid", fgColor="EEF5F8")
    pair = PatternFill("solid", fgColor="D9F1EB")
    for no, (name, stem, description) in enumerate(TABLES, 5):
        ws = wb.create_sheet(name)
        ws.sheet_view.showGridLines = False
        ws.sheet_properties.tabColor = TEAL if no <= 8 else "35749A"
        index.row_dimensions[no].height = 27
        for j, text in enumerate((name, description, stem + ".csv"), 1):
            c = index.cell(no, j, text)
            c.alignment = Alignment(vertical="center", indent=1, wrap_text=True)
            if no % 2:
                c.fill = stripe
        link(index.cell(no, 1), name)
        with (folder / (stem + ".csv")).open(encoding="utf-8-sig", newline="") as f:
            header, *rows = csv.reader(f, strict=True)
        if not rows or any(len(row) != len(header) for row in rows):
            raise ValueError(f"Sai số cột trong {stem}")
        ws["A1"] = "« Mục lục"
        link(ws["A1"], index.title)
        ws.merge_cells(start_row=1, start_column=2, end_row=1, end_column=min(len(header), 6))
        ws["B1"] = description
        ws["B1"].font = Font(name="Calibri", bold=True, size=13, color=NAVY)
        ws.row_dimensions[1].height = 26
        ws.append(header)
        style_row(ws, 2, NAVY)
        ws.row_dimensions[2].height = 39
        ws.freeze_panes = "E3" if "province_vi" in header and len(header) > 10 else "B3"
        for j, (key, values) in enumerate(zip(header, zip(*rows, strict=True), strict=True), 1):
            longest = max(len(v) for v in values)
            width = max(16, len(key) + 7, min(54, longest + 5))
            ws.column_dimensions[get_column_letter(j)].width = width
            focus = key in ("sd_4_2", "sd_6_1")
            if focus:
                ws.cell(2, j).fill = PatternFill("solid", fgColor=TEAL)
            for i, raw in enumerate(values, 3):
                value = parse_value(raw)
                c = ws.cell(i, j, value)
                if isinstance(value, str):
                    c.data_type = "s"
                    if len(value) > width - 3:
                        c.alignment = Alignment(wrap_text=True, vertical="center")
                        ws.row_dimensions[i].height = max(ws.row_dimensions[i].height or 0, 18 * (2 + len(value) // (width - 4)))
                elif isinstance(value, float):
                    c.number_format = "#,##0.0000"
                if focus:
                    c.fill = pair
                elif i % 2 == 0:
                    c.fill = stripe
        ws.auto_filter.ref = f"A2:{get_column_letter(len(header))}{len(rows) + 2}"
        ws.print_title_rows = "1:2"
    wb.save(folder / BOOK)


if __name__ == "__main__":
    build()
