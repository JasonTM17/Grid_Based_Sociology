"""Export source tables for offline inspection. Run from the full repository with -m."""
from hashlib import sha256
from html import unescape
from math import isfinite
from pathlib import Path

import openpyxl
import pandas as pd
from openpyxl.styles import Alignment, Font, PatternFill
from openpyxl.utils import get_column_letter

from scripts.data import build_poverty_gap as gap
from scripts.data.build_gso_grdp_pop import html_tables, num
from scripts.data.build_pci_full import parse_ranking_html

RAW = Path(__file__).resolve().parents[2] / "data/raw"
PX = (
    ("GRDP", "V03.12_grdp_pc", "GRDP bình quân đầu người (triệu đồng)"),
    ("Dân số 2011–2020", "V02.01_pop", "Diện tích, dân số và mật độ dân số"),
    ("Dân số 2021–2023", "V02.01_pop_2021_2025", "Diện tích, dân số và mật độ dân số"),
    ("Dân số 2024–2025", "V02.01_pop_2024_2025", "Diện tích, dân số và mật độ dân số"),
    ("Hộ nghèo", "V14.47_poverty", "Tỷ lệ hộ nghèo theo địa phương (%)"),
)


def checked(directory, name):
    path = RAW / directory / name
    log = (path.parent / "PROVENANCE.md").read_text(encoding="utf-8")
    digest = sha256(path.read_bytes()).hexdigest()
    if not any(name in line and digest in line for line in log.splitlines()):
        raise ValueError(f"Không khớp SHA-256 của {name}")
    return path


def table(book, title, description, source, header, rows):
    sheet = book.create_sheet(title)
    sheet.freeze_panes = "B4"
    sheet.sheet_view.showGridLines = False
    sheet.column_dimensions["A"].width = 42
    for i in range(2, len(header) + 1):
        sheet.column_dimensions[get_column_letter(i)].width = 23
    for i, text in enumerate((description, source), 1):
        sheet.merge_cells(start_row=i, end_row=i, start_column=1, end_column=min(len(header), 5))
        cell = sheet.cell(i, 1, text)
        cell.font = Font(name="Calibri", size=13 if i == 1 else 10, bold=i == 1, color="10334A")
        cell.alignment = Alignment(wrap_text=True, vertical="center")
        sheet.row_dimensions[i].height = 30
    sheet.append(header)
    sheet.row_dimensions[3].height = 58
    centered = Alignment(horizontal="center", vertical="center", wrap_text=True)
    left = Alignment(horizontal="left", vertical="center", wrap_text=True)
    for cell in sheet[3]:
        cell.fill = PatternFill("solid", fgColor="10686F")
        cell.font = Font(name="Calibri", bold=True, color="FFFFFF")
        cell.alignment = left if cell.column == 1 else centered
    for i, row in enumerate(rows, 4):
        if len(row) != len(header):
            raise ValueError(f"Sai số cột trong {title}")
        sheet.append(row)
        sheet.row_dimensions[i].height = 32 if len(row[0]) > 32 else 20
        for cell in sheet[i]:
            if cell.row % 2 == 0:
                cell.fill = PatternFill("solid", fgColor="EAF3F7")
            cell.alignment = left if cell.column == 1 else centered
            if isinstance(cell.value, float):
                cell.number_format = "#,##0.00"
    sheet.auto_filter.ref = f"A3:{get_column_letter(len(header))}{sheet.max_row}"


def px_value(text):
    value = num(text)
    return value if isfinite(value) else unescape(text).strip()


def gso_book():
    book = openpyxl.Workbook()
    book.remove(book.active)
    for title, code, description in PX:
        source = checked("gso", f"pxweb_{code}_step2.html")
        _, years, *rows = max(html_tables(source), key=len)
        headers = years[1:]
        if code.startswith("V02.01"):
            labels = rows.pop(0)
            headers = [f"{headers[i // 3]} • {label}" for i, label in enumerate(labels)]
        values = [[unescape(r[0]).replace("Ð", "Đ"), *map(px_value, r[1:])] for r in rows]
        table(book, title, description, f"GSO • PX-Web • {source.name}",
              ["Địa phương", *headers], values)

    # The 2017–2019 gap is filled from the same two yearbooks as the panel.
    crosswalk = pd.read_csv(gap.PKG / "province_crosswalk_63.csv", encoding="utf-8-sig")
    provinces = {gap.norm_ascii(name): name for name in crosswalk.province_vi}
    for index in sorted({i for i, _ in gap.PRIMARY.values()}):
        filename, pages, ncols, positions, label = gap.YEARBOOKS[index]
        checked("gso", filename)
        years = [year for year, (i, _) in gap.PRIMARY.items() if index == i]
        gap.POSITIONS[filename] = positions
        values, _, seen = gap.parse_yearbook(filename, pages, ncols, provinces.keys())
        if len(seen) != 63:
            raise ValueError(f"Thiếu địa phương trong {filename}")
        rows = [[name, *(values[key, year] for year in years)] for key, name in provinces.items()]
        table(book, f"Niên giám {Path(filename).stem[-4:]}", "Tỷ lệ hộ nghèo đa chiều (%)",
              f"{label} • {filename}", ["Tỉnh, thành phố", *map(str, years)], rows)
    return book


def pci_book():
    book = openpyxl.Workbook()
    book.remove(book.active)
    for year in ("2011", "2023", "2024"):
        source = checked("pci", f"pci_ranking_page_{year}.html")
        rows = parse_ranking_html(source, year)
        table(book, f"PCI {year}", f"Xếp hạng PCI {year} • VCCI và USAID",
              f"{source.name} • Điểm trống là điểm không công bố.",
              ["Địa phương theo nguồn", "Điểm PCI", "Thứ hạng"], rows)
    return book


if __name__ == "__main__":
    gso_book().save(RAW / "gso/BangNguon_GSO.xlsx")
    pci_book().save(RAW / "pci/XepHang_PCI.xlsx")
