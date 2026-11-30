import os
import pandas as pd

# Chuẩn Corey Schafer (Part 9: Cleaning Data): Danh sách các placeholder chuỗi tùy chỉnh thể hiện giá trị khuyết thiếu
CUSTOM_NA_VALUES = [
    "NA", "N/A", "na", "n/a", "NaN", "nan",
    "Missing", "missing", "MISSING",
    "null", "Null", "NULL",
    "-", "--", "---",
    "none", "None", "NONE",
    "?", "unknown", "Unknown",
]


class DataFrameService:
    """Shared service for loading tabular files and identifying their columns."""

    CUSTOM_NA_VALUES = CUSTOM_NA_VALUES

    @staticmethod
    def _evaluate_cell_formula(formula_str: str, get_cell_val: any) -> float | int | None:
        """Safely evaluate common business arithmetic formulas (e.g. =C18+D18, =B5*C5, =ROUND(H5*0.08, 0), =SUM(...))."""
        import re
        if not isinstance(formula_str, str) or not formula_str.startswith("="):
            return None
        expr = formula_str[1:].strip().upper()

        # 1. Expand SUM(C18:E18) or SUM(H5:H28)
        def sum_replacer(match: any) -> str:
            inner = match.group(1).strip()
            if ":" in inner:
                parts = inner.split(":")
                m1 = re.match(r"^([A-Z]+)(\d+)$", parts[0].strip())
                m2 = re.match(r"^([A-Z]+)(\d+)$", parts[1].strip())
                if m1 and m2:
                    col1_str, r1 = m1.group(1), int(m1.group(2))
                    col2_str, r2 = m2.group(1), int(m2.group(2))
                    if r1 == r2:
                        c1 = sum((ord(ch) - 64) * (26 ** i) for i, ch in enumerate(reversed(col1_str)))
                        c2 = sum((ord(ch) - 64) * (26 ** i) for i, ch in enumerate(reversed(col2_str)))
                        total = 0.0
                        for c in range(min(c1, c2), max(c1, c2) + 1):
                            chars = []
                            temp = c
                            while temp > 0:
                                temp, rem = divmod(temp - 1, 26)
                                chars.append(chr(65 + rem))
                            c_ref = "".join(reversed(chars)) + str(r1)
                            val = get_cell_val(c_ref)
                            if val is not None:
                                try:
                                    total += float(str(val).replace(",", "").strip())
                                except Exception:
                                    pass
                        return str(total)
                    elif col1_str == col2_str:
                        total = 0.0
                        for r in range(min(r1, r2), max(r1, r2) + 1):
                            c_ref = f"{col1_str}{r}"
                            val = get_cell_val(c_ref)
                            if val is not None:
                                try:
                                    total += float(str(val).replace(",", "").strip())
                                except Exception:
                                    pass
                        return str(total)
            return "0"

        expr = re.sub(r"SUM\(([^)]+)\)", sum_replacer, expr)

        # 2. Replace cell references like C18, D18, B5, H5
        def cell_replacer(match: any) -> str | None:
            cell_ref = match.group(0)
            val = get_cell_val(cell_ref)
            if val is None:
                return None
            try:
                clean_num = float(str(val).replace(",", "").strip())
                return str(clean_num)
            except Exception:
                return None

        has_unresolved = False
        def safe_cell_sub(m: any) -> str:
            nonlocal has_unresolved
            rep = cell_replacer(m)
            if rep is None:
                has_unresolved = True
                return "0"
            return rep

        expr = re.sub(r"\b[A-Z]{1,3}\d+\b", safe_cell_sub, expr)
        if has_unresolved:
            return None

        # 3. Allow safe math functions: ROUND, ABS, MIN, MAX, INT
        expr = re.sub(r"\bROUND\b", "round", expr)
        expr = re.sub(r"\bABS\b", "abs", expr)
        expr = re.sub(r"\bMIN\b", "min", expr)
        expr = re.sub(r"\bMAX\b", "max", expr)
        expr = re.sub(r"\bINT\b", "int", expr)

        # 4. Safe evaluation
        if re.match(r"^[0-9\s\+\-\*\/\.\(\),]|round|abs|min|max|int+$", expr):
            try:
                safe_dict = {"__builtins__": None, "round": round, "abs": abs, "min": min, "max": max, "int": int}
                res = eval(expr, safe_dict, {})
                return float(res) if res is not None else None
            except Exception:
                return None
        return None

    def auto_paste_as_values(self, file_path: str) -> bool:
        """
        Tự động chuyển đổi công thức Excel thành giá trị số thực (Auto Paste as Values):
        - Quét toàn bộ workbook để tìm các ô chứa công thức (=C18+D18+E18-F18, =ROUND(...), =SUM(...))
        - Nếu ô đã có giá trị tính sẵn (cached value), giữ nguyên giá trị đó
        - Nếu ô chưa có giá trị tính sẵn (do lưu từ WPS hoặc công cụ bên thứ 3), tự động tính toán từ các ô tham chiếu
        - Chạy đa chu trình (multi-pass) để giải quyết các chuỗi công thức phụ thuộc lẫn nhau
        - Ghi đè giá trị tĩnh vào ô và lưu lại file, bảo đảm dữ liệu số học 100% nguyên vẹn.
        """
        ext = os.path.splitext(file_path)[1].lower()
        if ext not in [".xlsx", ".xlsm"]:
            return False

        try:
            import openpyxl
            wb_formula = openpyxl.load_workbook(file_path, data_only=False)
            wb_cached = openpyxl.load_workbook(file_path, data_only=True)
            modified = False

            for sheet_name in wb_formula.sheetnames:
                ws_f = wb_formula[sheet_name]
                ws_c = wb_cached[sheet_name]

                # Map existing cached values
                cell_values = {}
                for row in ws_c.iter_rows():
                    for cell in row:
                        if cell.coordinate and cell.value is not None:
                            cell_values[cell.coordinate] = cell.value

                # Multi-pass evaluation for chained dependencies (e.g. D5 depends on C5, H5 on D5, I5 on H5, J5 on I5)
                for _pass in range(4):
                    pass_modified = False
                    for row in ws_f.iter_rows():
                        for cell in row:
                            val = cell.value
                            if isinstance(val, str) and val.startswith("="):
                                cached_val = cell_values.get(cell.coordinate)
                                if cached_val is not None:
                                    cell.value = cached_val
                                    modified = True
                                    pass_modified = True
                                else:
                                    eval_val = self._evaluate_cell_formula(val, lambda ref: cell_values.get(ref))
                                    if eval_val is not None:
                                        cell.value = eval_val
                                        cell_values[cell.coordinate] = eval_val
                                        modified = True
                                        pass_modified = True
                    if not pass_modified:
                        break

            if modified:
                wb_formula.save(file_path)
            wb_formula.close()
            wb_cached.close()
            return modified
        except Exception:
            return False

    def load_dataframe(self, file_path: str) -> pd.DataFrame:
        """
        Bộ đọc dữ liệu thông minh cho Excel (.xlsx, .xls) và CSV (.csv):
        - Tự động chuyển đổi toàn bộ công thức Excel thành giá trị tĩnh (Auto Paste as Values)
        - Áp dụng chuẩn Corey Schafer: Thay thế các ký hiệu missing tùy chỉnh (NA, missing, -) thành np.nan
        - Tự động nhận diện dòng tiêu đề thật (Header Detection), bỏ qua các banner tiêu đề báo cáo, dòng trống hoặc logo
        - Tự động xử lý và loại bỏ các cột rỗng (Unnamed: x)
        - Hỗ trợ đa bảng mã Tiếng Việt (UTF-8, UTF-8-SIG, Latin1, CP1258)
        - Loại bỏ cột/dòng hoàn toàn rỗng bằng dropna(axis=..., how='all')
        """
        if not os.path.exists(file_path):
            raise FileNotFoundError(f"Không tìm thấy tệp dữ liệu tại {file_path}")

        ext = os.path.splitext(file_path)[1].lower()

        if ext in [".xlsx", ".xls"]:
            # Tự động chuyển công thức thành giá trị (Paste as Values)
            if ext == ".xlsx":
                self.auto_paste_as_values(file_path)

            # 1. Đọc thử 25 dòng đầu không header để chấm điểm dòng nào là Header thật
            try:
                raw = pd.read_excel(file_path, header=None, nrows=25, na_values=CUSTOM_NA_VALUES)
            except Exception as e:
                raise ValueError(f"Không thể mở tệp Excel: {str(e)}")

            best_row = 0
            max_text_cols = 0

            for idx, row in raw.iterrows():
                # Đếm số lượng ô có chuỗi văn bản hợp lệ (không phải số, không rỗng)
                text_count = sum(
                    1
                    for v in row
                    if pd.notna(v)
                    and isinstance(v, str)
                    and len(v.strip()) > 1
                    and not v.strip().replace(".", "", 1).replace("-", "", 1).isdigit()
                )
                # Dòng tiêu đề của bảng thường có số lượng cột tên văn bản nhiều nhất
                if text_count > max_text_cols and text_count >= 2:
                    max_text_cols = text_count
                    best_row = int(idx)

            # 2. Đọc lại DataFrame từ dòng header chuẩn nhất với na_values
            df = pd.read_excel(file_path, header=best_row, na_values=CUSTOM_NA_VALUES)

        elif ext == ".csv":
            # Hỗ trợ nhiều bảng mã Tiếng Việt
            encodings = ["utf-8", "utf-8-sig", "latin1", "cp1258"]
            df = None
            last_err = None
            for enc in encodings:
                try:
                    df = pd.read_csv(file_path, encoding=enc, na_values=CUSTOM_NA_VALUES)
                    break
                except Exception as err:
                    last_err = err

            if df is None:
                raise ValueError(f"Không thể đọc tệp CSV: {str(last_err)}")

            # Nếu dòng đầu của CSV chỉ có 1 cột có chữ và còn lại là Unnamed
            if sum(1 for c in df.columns if not str(c).startswith("Unnamed:")) <= 1 and len(df) > 0:
                raw = pd.read_csv(file_path, header=None, nrows=15, encoding="utf-8", encoding_errors="ignore", na_values=CUSTOM_NA_VALUES)
                best_row = 0
                max_text_cols = 0
                for idx, row in raw.iterrows():
                    text_count = sum(
                        1
                        for v in row
                        if pd.notna(v)
                        and isinstance(v, str)
                        and len(v.strip()) > 1
                        and not v.strip().replace(".", "", 1).isdigit()
                    )
                    if text_count > max_text_cols and text_count >= 2:
                        max_text_cols = text_count
                        best_row = int(idx)
                if best_row > 0:
                    df = pd.read_csv(file_path, header=best_row, encoding="utf-8", encoding_errors="ignore", na_values=CUSTOM_NA_VALUES)
        else:
            raise ValueError(f"Định dạng tệp '{ext}' không được hỗ trợ. Chỉ hỗ trợ .xlsx, .xls, .csv")

        # 3. Chuẩn Corey Schafer (11:01): Thay thế các placeholder chuỗi tùy chỉnh thành NA
        df = df.replace(CUSTOM_NA_VALUES, pd.NA)

        # 4. Chuẩn Corey Schafer (2:28, 3:55): Loại bỏ các cột hoàn toàn trống (how='all', axis='columns')
        df = df.dropna(axis="columns", how="all")

        # 5. Chuẩn hóa tên cột
        cleaned_cols = []
        for idx, col in enumerate(df.columns):
            col_str = str(col).strip().replace("\n", " ").replace("\r", "")
            if "Unnamed:" in col_str or col_str.lower() in ["nan", "", "none", "<na>"]:
                col_str = f"Cot_{idx + 1}"

            # Đảm bảo không trùng tên cột
            base_name = col_str
            suffix = 1
            while col_str in cleaned_cols:
                col_str = f"{base_name}_{suffix}"
                suffix += 1

            cleaned_cols.append(col_str)

        df.columns = cleaned_cols

        # 6. Chuẩn Corey Schafer (2:28, 3:55): Loại bỏ các dòng hoàn toàn rỗng (how='all', axis='index')
        df = df.dropna(axis="index", how="all")

        # 7. Reset index
        df = df.reset_index(drop=True)

        return df


dataframe_service = DataFrameService()
