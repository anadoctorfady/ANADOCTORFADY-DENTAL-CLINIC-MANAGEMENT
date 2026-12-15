"""compact helpers: schema reference discovery,
image-path + sync-row remapping, staged folder renames.
Split from compact_numbers for the 200-line rule."""
import json
import re


def _tables(conn):
    return [r[0] for r in conn.execute(
        "SELECT name FROM sqlite_master WHERE type='table'")]


def ref_columns(conn):
    """[(table, column)] referencing patients, from the schema."""
    out = []
    for table in _tables(conn):
        if table in ("patients", "import_ledger", "sync_queue",
                     "sqlite_sequence"):
            continue
        for col in conn.execute(
                "PRAGMA table_info(%s)" % table):
            if col[1] in ("patient_file", "patient_id"):
                out.append((table, col[1]))
    return out


def remap_path(path, mapping):
    """Swap the /<old>/ folder segment of an image path."""
    if not path:
        return path
    parts = re.split(r"([/\\])", str(path))
    for i, part in enumerate(parts):
        if part.isdigit() and int(part) in mapping and i > 0:
            parts[i] = str(mapping[int(part)])
            return "".join(parts)
    return path


def stage_folders(roots, mapping):
    """Rename <root>/<old> to a temp name; returns staged list
    [(temp, final)] or raises after rolling back."""
    staged = []
    try:
        for root in roots:
            if not root.is_dir():
                continue
            for old, new in mapping.items():
                src = root / str(old)
                if old == new or not src.is_dir():
                    continue
                tmp = root / (".compact_tmp_%d" % old)
                if tmp.exists():
                    raise RuntimeError("stale temp folder: %s" % tmp)
                src.rename(tmp)
                staged.append((tmp, root / str(new), src))
    except Exception:
        for tmp, _fin, src in reversed(staged):
            try:
                tmp.rename(src)
            except OSError:
                pass
        raise
    return staged


def remap_sync(conn, mapping):
    """All queue rows, synced and pending: keep their record_id /
    payload patient references truthful. Compact still refuses
    while pending exist (it renumbers live patients the server
    keys by number); file-number reuse archives one deleted
    holder and remaps his pending rows with him (round 87)."""
    for rid, table, rec, payload in conn.execute(
            "SELECT id, table_name, record_id, payload_json "
            "FROM sync_queue"):
        new_rec, changed = rec, False
        if table == "patients" and str(rec).isdigit() \
                and int(rec) in mapping:
            new_rec = str(mapping[int(rec)])
            changed = True
        try:
            data = json.loads(payload or "{}")
        except Exception:
            data = None
        if isinstance(data, dict):
            for key in ("patient_file", "file_number", "patient_id"):
                v = data.get(key)
                if str(v).isdigit() and int(v) in mapping:
                    data[key] = type(v)(mapping[int(v)]) \
                        if isinstance(v, int) else \
                        str(mapping[int(v)])
                    changed = True
        if changed:
            conn.execute(
                "UPDATE sync_queue SET record_id=?, "
                "payload_json=? WHERE id=?",
                (new_rec, json.dumps(data, ensure_ascii=False)
                 if isinstance(data, dict) else payload, rid))


