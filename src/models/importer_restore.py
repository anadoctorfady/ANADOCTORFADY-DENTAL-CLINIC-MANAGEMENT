"""restore-to-temp for SqlcmdReader, split from
importer_sqlcmd.py for the 200-line rule.

Hardened after the user's first real run failed with the detail
swallowed: FILELISTONLY parsing tolerates SQL 2012 output shapes
(spaces in logical/physical names, extra columns, footers), and
if MOVE into the server data folder fails, restore retries once
with MOVE into the.bak folder -- the target proven on the
user's PC, where InstanceDefaultDataPath returned empty and a
diagnostic script restored successfully beside the.bak."""
import os

from src.models.importer_core import ImporterError


def _literal(text):
    return "N'" + str(text).replace("'", "''") + "'"


def parse_filelist(out):
    """RESTORE FILELISTONLY rows -> [(logical_name, type)].

    SQL 2012 columns: LogicalName|PhysicalName|Type|FileGroupName|
    Size|MaxSize|FileId|... (more in later versions). Names may
    contain spaces; blank lines and row-count footers are
    skipped; type is D/L (F/S tolerated)."""
    files = []
    for line in (out or "").splitlines():
        parts = [p.strip() for p in line.split("|")]
        if len(parts) < 3 or not parts[0]:
            continue
        ftype = parts[2].upper()
        if ftype not in ("D", "L", "F", "S"):
            continue
        files.append((parts[0], ftype))
    return files


def bak_folder(reader):
    return os.path.dirname(os.path.abspath(reader.bak_path)) + "\\"


def data_folder(reader):
    """Server data folder from master_files, else the.bak folder
    (the user's server returned empty for the data-path query)."""
    try:
        out = reader._q(
            "SELECT CONVERT(varchar(max), CAST(physical_name "
            "AS varbinary(max)), 2) FROM sys.master_files "
            "WHERE database_id = 1 AND type = 0", timeout=30)
        lines = [ln.strip() for ln in out.splitlines() if ln.strip()]
        path = bytes.fromhex(lines[0]).decode("utf-16-le").strip()
        # Split on backslash explicitly: the server path is a
        # Windows path even when tests run on Linux.
        folder = path.rsplit("\\", 1)[0] if "\\" in path \
            else os.path.dirname(path)
        if folder:
            return folder + "\\"
    except Exception:
        pass
    return bak_folder(reader)


def restore_temp(reader, temp_db):
    """Restore reader.bak_path as temp_db; ImporterError with the
    full sqlcmd detail (both attempts) when it cannot."""
    out = reader._q("RESTORE FILELISTONLY FROM DISK = "
                    + _literal(reader.bak_path), timeout=120)
    files = parse_filelist(out)
    if not files:
        raise ImporterError(
            "restore_failed",
            "no data files in backup; FILELISTONLY said: "
            + out.strip()[:500], stage="restoring")
    folders = []
    for folder in (data_folder(reader), bak_folder(reader)):
        if folder.lower() not in [f.lower() for f in folders]:
            folders.append(folder)
    errors = []
    for folder in folders:
        moves, seen = [], {}
        for logical, ftype in files:
            ext = {"D": ".mdf", "L": ".ldf"}.get(
                ftype, "_%s.ndf" % ftype.lower())
            seen[ext] = seen.get(ext, 0) + 1
            if seen[ext] > 1:
                ext = "_%d%s" % (seen[ext], ext)
            moves.append((logical, folder + temp_db + ext))
        move_sql = ", ".join(
            "MOVE %s TO %s" % (_literal(a), _literal(b))
            for a, b in moves)
        reader.attempts.append("restore MOVE into %s" % folder)
        reader._drop_temp()
        try:
            reader._q("RESTORE DATABASE [%s] FROM DISK = %s "
                      "WITH %s, REPLACE, RECOVERY"
                      % (temp_db, _literal(reader.bak_path),
                         move_sql), timeout=1800)
            return
        except ImporterError as e:
            errors.append("MOVE into %s failed: %s"
                          % (folder, e.detail))
            reader._drop_temp()
    raise ImporterError("restore_failed", "\n".join(errors),
                        stage="restoring")
