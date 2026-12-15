"""generic SQL Server import -- pure helpers.

The mechanism (restore a.bak to a temp database, read its tables)
is generic for any dental program backed by Microsoft SQL Server;
the FIELD MAPPING is per program. النواجذ (Al-Nawajidh) is the
first mapping. An unknown schema is never guessed: the caller
offers a schema export (tables/columns/row counts only, no
patient data) so its mapping can be added later.

This module is pure (no DB, no subprocess): date parsing, tooth
validation, schema fingerprinting, schema-export and report text.
"""
from src.models.importer_parse import (  # noqa: F401
    FDI, parse_date, parse_datetime, parse_teeth, valid_tooth)

# النواجذ fingerprint: core tables + the columns the mapping reads.
# Optional tables (price lists, expenses, images) may be absent in
# another clinic's copy -- they are skipped, not a mismatch.
NAWAJIDH_CORE = {
    "info": {"id", "fname", "midname", "lastname", "age", "mobile",
             "linephone", "address", "health_st", "visit_date"},
    "current_treat": {"id", "pid", "treat_date", "tooth_number",
                      "current_treat", "paid_amount"},
    "treatment": {"id", "pid", "tooth", "price", "treatment"},
}
NAWAJIDH_OPTIONAL = ("list1", "list2", "list3", "list4", "list5",
                     "n_masrof_mat", "n_masrofat_makh",
                     "personal_images", "xrayimage")


class ImporterError(Exception):
    """Import failure with a stable code for bilingual UI text."""

    def __init__(self, code, detail="", stage=""):
        super().__init__(code + (": " + detail if detail else ""))
        self.code = code
        self.detail = detail
        self.stage = stage  # finding/restoring/reading/importing
        self.log_path = ""  # filled when a diagnostic log is saved


def _norm_schema(schema):
    """{table_lower: {col_lower: type}} from reader schema."""
    out = {}
    for table, cols in (schema or {}).items():
        out[str(table).strip().lower()] = {
            str(c).strip().lower(): str(t).strip().lower()
            for c, t in cols}
    return out


def detect_program(schema):
    """'nawajidh' when the fingerprint matches, else None.

    Table/column names compare case-insensitively (SQL Server's
    default collation is case-insensitive; the verified dump mixes
    Treatment/ID with lowercase names). Extra tables/columns are
    fine; a missing core table or column is a mismatch.
    """
    norm = _norm_schema(schema)
    for table, cols in NAWAJIDH_CORE.items():
        have = norm.get(table)
        if have is None or not cols <= set(have):
            return None
    return "nawajidh"


def schema_export_text(schema, counts):
    """Structure-only export for an unknown program: table names,
    columns with types, row counts. NO patient data, ever."""
    lines = ["ANADOCTORFADY schema export (structure only, "
             "no patient data)", ""]
    norm = {}
    for table, cols in (schema or {}).items():
        norm[str(table)] = list(cols)
    for table in sorted(norm, key=str.lower):
        lines.append(f"TABLE {table}  rows={counts.get(table, '?')}")
        for col, typ in norm[table]:
            lines.append(f"  {col}  {typ}")
    return "\n".join(lines) + "\n"



def image_ext(data):
    """Extension from magic bytes; '.bin' when unknown (the blob is
    still saved as-is and counted, never a crash)."""
    if not data:
        return ".bin"
    head = bytes(data[:12])
    if head.startswith(b"\xff\xd8\xff"):
        return ".jpg"
    if head.startswith(b"\x89PNG\r\n\x1a\n"):
        return ".png"
    if head.startswith((b"GIF87a", b"GIF89a")):
        return ".gif"
    if head.startswith(b"BM"):
        return ".bmp"
    if head[:4] == b"RIFF" and head[8:12] == b"WEBP":
        return ".webp"
    if head.startswith((b"II*\x00", b"MM\x00*")):
        return ".tif"
    if len(data) > 132 and data[128:132] == b"DICM":
        return ".dcm"
    return ".bin"


def money(value):
    """Source money (int columns, may be None/text) -> float."""
    if value is None:
        return 0.0
    try:
        return float(str(value).strip().replace(",", "") or 0)
    except (TypeError, ValueError):
        return 0.0
