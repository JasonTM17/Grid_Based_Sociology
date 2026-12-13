"""Kiểm tra tham chiếu `path:line` khi có bộ Q&A riêng trên máy.

Hai kiểu tham chiếu được hiểu:
- khối ``(nguồn: path:line; path:line)`` — qa_final.md, qa_midterm.md;
- dòng ``- **Repo:** `path:line`; `path:line` `` — qa_course_concepts.md.

Chạy từ thư mục gốc repo: python scripts/deliverables/check_qa_sources.py
"""
from __future__ import annotations

import re
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
QA_FILES = [
    ROOT / "reports" / "on-tap" / "qa_final.md",
    ROOT / "reports" / "on-tap" / "qa_midterm.md",
    ROOT / "reports" / "on-tap" / "qa_course_concepts.md",
]

REF_RE = re.compile(r"\(nguồn:\s*([^)]+)\)", re.IGNORECASE)
REPO_LINE_RE = re.compile(r"\*\*Repo:\*\*\s*(.+)")
BACKTICK_RE = re.compile(r"`([^`]+)`")
SPLIT_RE = re.compile(r"\s*;\s*")
IDENT_RE = re.compile(r"[A-Za-z_][A-Za-z0-9_]+")

# File bắt buộc kiểm cả nội dung; các file khác chỉ cảnh báo khi FAIL phần nội dung.
HARD_CONTENT_FILES = {"qa_final.md"}


def quoted_identifiers(context: str) -> list[str]:
    """Định danh Python-style được trích trong `backtick` của cùng dòng."""
    idents = set()
    for token in BACKTICK_RE.findall(context):
        if "/" in token:
            continue
        for name in IDENT_RE.findall(token):
            if len(name) >= 4 and ("_" in name or name[0].isupper()):
                idents.add(name)
    return sorted(idents)


def block_identified(block: str, idents: list[str]) -> str | None:
    for name in idents:
        if name in block:
            return name
    return None


def line_count(path: Path) -> int:
    with path.open(encoding="utf-8", errors="replace") as f:
        return sum(1 for _ in f)


def resolve_glob(pattern: str) -> list[Path]:
    if "*" not in pattern:
        return [ROOT / pattern.replace("\\", "/")]
    return sorted(ROOT.glob(pattern.replace("\\", "/")))


def _check_file_line(path_part: str, loc: str, idents: list[str] | None = None) -> tuple[bool, str]:
    path_part = path_part.replace("\\", "/")
    path = ROOT / path_part
    if not path.is_file():
        return False, f"không tồn tại: {path_part}"
    n = line_count(path)
    loc = loc.strip()
    if "-" in loc:
        parts = loc.split("-", 1)
        if len(parts) == 2 and parts[0].isdigit() and parts[1].isdigit():
            start, end = int(parts[0]), int(parts[1])
            if start < 1:
                return False, f"dòng bắt đầu {start} < 1"
            if start > end:
                return False, f"dòng bắt đầu {start} > kết thúc {end}"
            if end > n:
                return False, f"{path_part} chỉ có {n} dòng, cần tới {end}"
            msg = f"OK dòng {start}-{end} / {n}"
            return _check_content(path, path_part, start, end, idents, msg)
    if loc.isdigit():
        line_no = int(loc)
        if line_no < 1:
            return False, f"dòng {line_no} < 1"
        if line_no > n:
            return False, f"{path_part} chỉ có {n} dòng, cần {line_no}"
        msg = f"OK dòng {line_no} / {n}"
        return _check_content(path, path_part, line_no, line_no, idents, msg)
    return False, f"dòng không hợp lệ: {loc}"


def _check_content(
    path: Path, path_part: str, start: int, end: int, idents: list[str] | None, msg: str
) -> tuple[bool, str]:
    """Với file .py, khối dòng được trích phải chứa ít nhất một định danh được trích dẫn."""
    if path.suffix != ".py" or not idents:
        return True, msg
    with path.open(encoding="utf-8", errors="replace") as f:
        lines = f.readlines()
    block = "".join(lines[start - 1 : end])
    found = block_identified(block, idents)
    if found is None:
        return False, (
            f"khối {path_part}:{start}-{end} không chứa định danh nào được trích dẫn "
            f"({', '.join(idents)})"
        )
    return True, f"{msg}; thấy `{found}`"


def check_ref(ref: str, idents: list[str] | None = None) -> tuple[bool, str]:
    ref = ref.strip().strip("`")
    if not ref:
        return False, "tham chiếu rỗng"

    if "*" in ref and ":" not in ref.split("/")[-1]:
        paths = resolve_glob(ref)
        if not paths:
            return False, f"glob không khớp: {ref}"
        return True, f"OK ({len(paths)} file)"

    if ":" in ref:
        path_part, loc = ref.rsplit(":", 1)

        if "," in loc:
            bits = [b.strip() for b in loc.split(",")]
            msgs = []
            for bit in bits:
                ok, msg = _check_file_line(path_part, bit, idents)
                if not ok:
                    return False, msg
                msgs.append(bit)
            return True, f"OK {path_part}: " + ", ".join(msgs)
        return _check_file_line(path_part, loc, idents)

    path_part = ref.replace("\\", "/")
    path = ROOT / path_part
    if path.is_file():
        return True, f"OK file ({line_count(path)} dòng)"
    return False, f"không tồn tại: {path_part}"


def source_refs(text: str) -> tuple[list[tuple[str, str]], list[str]]:
    """Tham chiếu nguồn trong một file Q&A, theo cả hai kiểu ghi.

    Trả về ``[(ref, ngữ_cảnh_dòng), ...], dòng_hỏng``: dòng "Repo" không có
    tham chiếu trong dấu backtick bị coi là hỏng thay vì bị bỏ qua im lặng.
    Ngữ cảnh là phần cùng dòng trước tham chiếu, dùng để trích định danh
    được trích dẫn trong backtick phục vụ kiểm tra nội dung khối .py.
    """
    pairs = []
    broken = []
    for m in REF_RE.finditer(text):
        line_start = text.rfind("\n", 0, m.start()) + 1
        context = text[line_start : m.start()]
        for ref in SPLIT_RE.split(m.group(1)):
            if ref.strip():
                pairs.append((ref.strip(), context))
    for m in REPO_LINE_RE.finditer(text):
        line = m.group(1)
        found = BACKTICK_RE.findall(line)
        if not found:
            broken.append(line.strip())
        for ref in found:
            pairs.append((ref.strip(), line))
    return pairs, broken


def main() -> int:
    for stream in (sys.stdout, sys.stderr):
        if stream is not None and hasattr(stream, "reconfigure"):
            try:
                stream.reconfigure(encoding="utf-8", errors="replace")
            except Exception:
                pass
    errors: list[str] = []
    warnings: list[str] = []
    checked = 0
    for qa in QA_FILES:
        if not qa.is_file():
            errors.append(f"{qa.name}: thiếu tài liệu Q&A cục bộ (không kèm theo bản GitHub)")
            continue
        text = qa.read_text(encoding="utf-8")
        hard = qa.name in HARD_CONTENT_FILES
        refs, broken_lines = source_refs(text)
        for line in broken_lines:
            errors.append(f"{qa.name}: dòng Repo thiếu `path:line` — {line}")
        n_file = 0
        for ref, context in refs:
            checked += 1
            n_file += 1
            ok, msg = check_ref(ref, quoted_identifiers(context))
            status = "PASS" if ok else "FAIL"
            print(f"[{status}] {qa.name} :: {ref} -> {msg}")
            if not ok:
                if not hard and msg.startswith("khối"):
                    warnings.append(f"{qa.name}: {ref} — {msg}")
                else:
                    errors.append(f"{qa.name}: {ref} — {msg}")
        print(f"[file] {qa.name}: {n_file} tham chiếu")
        if n_file == 0:
            errors.append(f"{qa.name}: không tìm thấy tham chiếu nguồn nào")

    if warnings:
        print(f"\nCảnh báo nội dung (không chặn): {len(warnings)}")
        for w in warnings:
            print("  ~", w)
    print(f"\nTổng tham chiếu: {checked}, lỗi: {len(errors)}")
    if errors:
        for e in errors:
            print("  !", e)
        return 1
    print("ALL OK")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
