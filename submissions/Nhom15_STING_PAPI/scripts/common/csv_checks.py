"""Kiểm tra định dạng các CSV nhiều cột do dự án tạo."""

import csv
import io


def validate_csv(path: str, data: bytes) -> None:
    """Đọc CSV UTF-8 phân cách bằng dấu phẩy và kiểm tra số cột từng bản ghi."""
    try:
        contents = data.decode("utf-8-sig")
        if "\0" in contents:
            raise ValueError(f"{path}: CSV có ký tự NUL")
        with io.StringIO(contents, newline="") as stream:
            reader = csv.reader(stream, strict=True)
            headers = [header.strip() for header in next(reader, [])]
            if len(headers) < 2:
                raise ValueError(f"{path}: CSV cần ít nhất hai cột phân cách bằng dấu phẩy")
            if "" in headers or len(set(headers)) != len(headers):
                raise ValueError(f"{path}: CSV có tên cột rỗng hoặc trùng")
            for row in reader:
                if len(row) != len(headers):
                    # reader.line_num = dòng vật lý cuối của bản ghi (đúng cả khi
                    # bản ghi chứa newline trong ngoặc kép), thay vì đếm số bản ghi.
                    raise ValueError(
                        f"{path}: bản ghi {reader.line_num} có {len(row)} ô, cần {len(headers)}"
                    )
    except (UnicodeError, csv.Error) as error:
        raise ValueError(f"{path}: CSV sai định dạng hoặc mã hóa UTF-8 ({error})") from error
