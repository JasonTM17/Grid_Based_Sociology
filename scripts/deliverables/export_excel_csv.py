"""Xuất bản xem CSV cho Excel dùng dấu phẩy thập phân, không sửa dữ liệu nguồn."""

import csv
import io
import re
from pathlib import Path, PurePosixPath

EXCEL_SUFFIX = "_Excel.csv"
EXCEL_DIR = PurePosixPath("data/Excel")
NUMBER = re.compile(r"[+-]?(?:[0-9]+(?:\.[0-9]*)?|\.[0-9]+)(?:[eE][+-]?[0-9]+)?")
TEXT_CODE = re.compile(r"0[0-9]+|[0-9]+/[0-9]+(?:/[0-9]+)?|[0-9]{4}-[0-9]{2}-[0-9]{2}|#VALUE!")


def table_rows(path: str, raw: bytes) -> list[list[str]]:
    """Chuẩn hóa nguồn dạng tab và đưa siêu dữ liệu WDI vào cuối từng dòng."""
    stream = io.StringIO(raw.decode("utf-8-sig"), newline="")
    delimiter = "\t" if "\t" in stream.getvalue().split("\n", 1)[0] else ","
    rows = list(csv.reader(stream, delimiter=delimiter, strict=True))
    if rows and rows[0][:1] == ["Data Source"]:
        source, updated, header, *records = [r for r in rows if r]
        if updated[0] != "Last Updated Date" or header[0] != "Country Name":
            raise ValueError(f"{path}: không nhận diện được tiêu đề World Bank")
        if header[-1] == "" and all(r[-1] == "" for r in records):
            header.pop()
            for row in records:
                row.pop()
        rows = [header + [source[0], updated[0]]]
        rows.extend(row + [source[1], updated[1]] for row in records)
    if not rows or len(rows[0]) < 2 or any(len(r) != len(rows[0]) for r in rows):
        raise ValueError(f"{path}: số cột không nhất quán")
    return rows


def excel_value(value: str) -> str:
    # Ký tự không độ rộng giữ mã 01 và tỷ lệ 3/6 dưới dạng chữ khi mở trực tiếp.
    if TEXT_CODE.fullmatch(value):
        return "\u200b" + value
    if NUMBER.fullmatch(value):
        return value.replace(".", ",")
    if value.lstrip().startswith(("=", "+", "-", "@")):
        return "\u200b" + value
    return value


def excel_csv(path: str, raw: bytes) -> bytes:
    rows = table_rows(path, raw)
    stream = io.StringIO(newline="")
    writer = csv.writer(stream, delimiter=";", lineterminator="\r\n")
    writer.writerow(excel_value(h) if h.lstrip().startswith(("=", "+", "-", "@")) else h for h in rows[0])
    writer.writerows(map(excel_value, row) for row in rows[1:])
    return stream.getvalue().encode("utf-8-sig")


def excel_path(path: str) -> str:
    source = PurePosixPath(path)
    relative = source.relative_to("data") if source.is_relative_to("data") else source
    return (EXCEL_DIR / relative.parent / (source.stem + EXCEL_SUFFIX)).as_posix()


def export_views(root: Path) -> int:
    sources = sorted(
        p for d in ("data", "results") for p in (root / d).rglob("*.csv")
        if not p.is_relative_to(root / EXCEL_DIR) and not p.name.endswith(EXCEL_SUFFIX)
    )
    for source in sources:
        relative = source.relative_to(root).as_posix()
        dest = root / excel_path(relative)
        view = excel_csv(relative, source.read_bytes())
        if not dest.exists() or dest.read_bytes() != view:
            dest.parent.mkdir(parents=True, exist_ok=True)
            dest.write_bytes(view)
    return len(sources)


if __name__ == "__main__":
    print(f"{export_views(Path(__file__).resolve().parents[2])} bản xem *{EXCEL_SUFFIX}")
