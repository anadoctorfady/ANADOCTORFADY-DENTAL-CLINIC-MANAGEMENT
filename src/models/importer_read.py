"""schema/row reading for SqlcmdReader.
Split from importer_sqlcmd.py for the 200-line rule; the hex-encoding rationale lives there."""
from src.models.importer_sqlcmd import TEMP_DB, _ident

_TEXT_TYPES = {"nvarchar", "nchar", "ntext", "varchar", "char", "text"}
_BLOB_TYPES = {"image", "varbinary", "binary"}


def schema_of(reader):
    if reader._schema is None:
        out = reader._q(
            "SELECT CONVERT(varchar(max), CAST(t.name AS "
            "varbinary(max)), 2), CONVERT(varchar(max), "
            "CAST(c.name AS varbinary(max)), 2), ty.name "
            "FROM sys.tables t JOIN sys.columns c ON "
            "c.object_id = t.object_id JOIN sys.types ty ON "
            "ty.user_type_id = c.user_type_id "
            "ORDER BY t.name, c.column_id", db=TEMP_DB)
        schema = {}
        for line in out.splitlines():
            parts = [p.strip() for p in line.split("|")]
            if len(parts) != 3:
                continue
            table = bytes.fromhex(parts[0]).decode("utf-16-le")
            col = bytes.fromhex(parts[1]).decode("utf-16-le")
            schema.setdefault(table, []).append(
                (col, parts[2].lower()))
        reader._schema = schema
    return reader._schema

def row_counts_of(reader):
    out = reader._q(
        "SELECT CONVERT(varchar(max), CAST(t.name AS "
        "varbinary(max)), 2), SUM(p.rows) FROM sys.tables t "
        "JOIN sys.partitions p ON p.object_id = t.object_id "
        "AND p.index_id IN (0,1) GROUP BY t.name", db=TEMP_DB)
    counts = {}
    for line in out.splitlines():
        parts = [p.strip() for p in line.split("|")]
        if len(parts) == 2:
            name = bytes.fromhex(parts[0]).decode("utf-16-le")
            counts[name] = int(float(parts[1] or 0))
    return counts

def rows_of(reader, table):
    """All rows of one table as dicts (lowercase column keys).
    Text/blob columns arrive hex-encoded; see module docstring.
    """
    cols = None
    for name, spec in schema_of(reader).items():
        if name.lower() == table.lower():
            table, cols = name, spec
            break
    if cols is None:
        return []
    exprs = []
    for col, typ in cols:
        q = _ident(col)
        if typ in _TEXT_TYPES or typ in _BLOB_TYPES:
            exprs.append(
                "CASE WHEN %s IS NULL THEN 'NULL' ELSE "
                "CONVERT(varchar(max), CAST(%s AS "
                "varbinary(max)), 2) END" % (q, q))
        else:
            exprs.append(
                "CASE WHEN %s IS NULL THEN 'NULL' ELSE "
                "CAST(%s AS varchar(100)) END" % (q, q))
    out = reader._q("SELECT " + ", ".join(exprs) + " FROM "
                  + _ident(table), db=TEMP_DB, timeout=600)
    rows = []
    for line in out.splitlines():
        if not line.strip():
            continue
        parts = line.split("|")
        if len(parts) != len(cols):
            continue
        row = {}
        for (col, typ), raw in zip(cols, parts):
            row[col.lower()] = _decode(raw.strip(), typ)
        rows.append(row)
    return rows

def _decode(raw, typ):
    if raw == "NULL":
        return None
    if typ in _BLOB_TYPES:
        return bytes.fromhex(raw) if raw else b""
    if typ in _TEXT_TYPES:
        data = bytes.fromhex(raw) if raw else b""
        if typ.startswith("n"):
            return data.decode("utf-16-le", "replace")
        return data.decode("cp1256", "replace")
    return raw
