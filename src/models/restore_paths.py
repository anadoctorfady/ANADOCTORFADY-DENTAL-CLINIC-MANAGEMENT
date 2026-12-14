"""Stored scan/xray path rewriting after restore/move (split
from full_restore.py, 200-line rule)."""
import sqlite3
from pathlib import Path


def rewrite_db_paths(db_path, manifest, targets):
    """Point stored scan/xray paths at the restored locations."""
    pairs = []
    src_roots = manifest.get("source_roots") or {}
    for kind, target in targets.items():
        if src_roots.get(kind):
            pairs.append((src_roots[kind], str(target)))
    if manifest.get("source_data_dir"):
        pairs.append((manifest["source_data_dir"],
                      str(Path(db_path).parent)))
    pairs.sort(key=lambda kv: -len(kv[0]))

    def remap(value):
        if not value:
            return value
        norm = str(value).replace("\\", "/")
        for old, new in pairs:
            o = old.replace("\\", "/").rstrip("/")
            if norm == o or norm.startswith(o + "/"):
                return str(Path(new) / norm[len(o):].lstrip("/"))
        for kind in ("scans", "xrays"):
            marker = "/" + kind + "/"
            if marker in norm and kind in targets:
                return str(Path(targets[kind]) /
                           norm.split(marker, 1)[1])
        return value

    conn = sqlite3.connect(str(db_path))
    try:
        for table in ("patient_scans", "xrays"):
            if not conn.execute(
                    "SELECT 1 FROM sqlite_master WHERE type='table' "
                    "AND name=?", (table,)).fetchone():
                continue
            for rid, fp in conn.execute(
                    f"SELECT id, file_path FROM {table}").fetchall():
                new = remap(fp)
                if new != fp:
                    conn.execute(
                        f"UPDATE {table} SET file_path=? WHERE id=?",
                        (new, rid))
        conn.commit()
    finally:
        conn.close()


