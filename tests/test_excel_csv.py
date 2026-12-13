import codecs
import csv
import io

import pytest

from scripts.deliverables.export_excel_csv import excel_csv, export_views


def test_refresh_keeps_views_separate_from_inputs(tmp_path):
    table = tmp_path / "data/processed/điểm.csv"
    table.parent.mkdir(parents=True)
    view = tmp_path / "data/Excel/processed/điểm_Excel.csv"
    for value in ("1.2", "3.4"):
        source = f"tỉnh,điểm\nHà Nội,{value}\n".encode()
        table.write_bytes(source)
        assert export_views(tmp_path) == 1
        assert view.read_bytes() == excel_csv(table.name, source)
        assert table.read_bytes() == source
        assert set(tmp_path.rglob("*.csv")) == {table, view}


def read_view(raw: bytes):
    assert raw.startswith(codecs.BOM_UTF8)
    assert raw.endswith(b"\r\n")
    return list(csv.reader(io.StringIO(raw.decode("utf-8-sig")), delimiter=";", strict=True))


def test_excel_vn_keeps_unicode_decimal_codes_and_quoted_fields():
    data = 'code,tỉnh,điểm,ghi_chú,tỷ_lệ,trống\n01,Hà Nội,5.76248,"mốc 4.2; mốc 6.1",3/6,\n'
    assert read_view(excel_csv("papi.csv", data.encode())) == [
        ["code", "tỉnh", "điểm", "ghi_chú", "tỷ_lệ", "trống"],
        ["\u200b01", "Hà Nội", "5,76248", "mốc 4.2; mốc 6.1", "\u200b3/6", ""],
    ]


def test_tab_source_and_text_that_excel_might_evaluate():
    raw = "tỉnh\tđiểm\tnhãn\tngày\tnguồn\nĐắk Lắk\t-1.23e-5\t=1+1\t12/1/2019\t#VALUE!\n"
    rows = read_view(excel_csv("tab.csv", raw.encode("utf-8-sig")))
    assert rows[1] == ["Đắk Lắk", "-1,23e-5", "\u200b=1+1", "\u200b12/1/2019", "\u200b#VALUE!"]


def test_world_bank_metadata_moves_to_columns_without_losing_missing_years():
    data = b'Data Source,WDI,\n\nLast Updated Date,2026-10-08,\n\nCountry Name,2023,2024,\nViet Nam,1.2,,\n'
    assert read_view(excel_csv("wdi.csv", data)) == [
        ["Country Name", "2023", "2024", "Data Source", "Last Updated Date"],
        ["Viet Nam", "1,2", "", "WDI", "\u200b2026-10-08"],
    ]


def test_malformed_source_not_silently_padded():
    with pytest.raises(ValueError, match="bad.csv"):
        excel_csv("bad.csv", b"x,y\n1\n")
