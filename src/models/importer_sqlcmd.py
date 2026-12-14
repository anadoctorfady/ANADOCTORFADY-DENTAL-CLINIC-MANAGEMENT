"""/71: read a SQL Server.bak through sqlcmd (stdlib
only; no pyodbc in the EXE). Find sqlcmd, probe instances,
restore to a TEMP database name only, read, drop it after.
Arabic safety: text/blob columns are read HEX-ENCODED from the
server and decoded in importer_read.py -- nothing Arabic crosses
sqlcmd's console codepage. All subprocess calls carry timeouts.
(user's first real run failed, detail swallowed):
argv built in ONE helper (the old -d insertion corrupted -l),
restore retries MOVE into the.bak folder, failures carry their
stage + sqlcmd detail for the diagnostic log."""
import os
import shutil
import subprocess

from src.models.importer_core import ImporterError

TEMP_DB = "ANADOCTORFADY_IMPORT_TMP"
# Known sqlcmd locations relative to the Windows program folders
# (read from the environment -- no hardcoded drive paths, and the
# 32-bit builder still finds the 64-bit SQL Server tools).
_SQLCMD_REL = (
    r"Microsoft SQL Server\Client SDK\ODBC\180\Tools\Binn\sqlcmd.exe",
    r"Microsoft SQL Server\Client SDK\ODBC\170\Tools\Binn\sqlcmd.exe",
    r"Microsoft SQL Server\Client SDK\ODBC\130\Tools\Binn\sqlcmd.exe",
    r"Microsoft SQL Server\110\Tools\Binn\sqlcmd.exe",
    r"Microsoft SQL Server\100\Tools\Binn\sqlcmd.exe",
)

def _known_sqlcmd(env=None):
    env = os.environ if env is None else env
    roots = [env.get("ProgramW6432"), env.get("ProgramFiles"),
             env.get("ProgramFiles(x86)")]
    return [os.path.join(r, rel) for r in roots if r
            for rel in _SQLCMD_REL]

_TEXT_TYPES = {"nvarchar", "nchar", "ntext", "varchar", "char",
               "text"}
_BLOB_TYPES = {"image", "varbinary", "binary"}

def find_sqlcmd(which=shutil.which, exists=os.path.exists,
                env=None):
    """sqlcmd path or None (PATH first, then known install dirs)."""
    found = which("sqlcmd")
    if found:
        return found
    for path in _known_sqlcmd(env):
        if exists(path):
            return path
    return None

def candidate_instances(env=None):
    env = os.environ if env is None else env
    host = (env.get("COMPUTERNAME") or "").strip()
    out = [r".\SQLEXPRESS", r"(localdb)\MSSQLLocalDB", "localhost"]
    return out + ([host + r"\SQLEXPRESS", host] if host else [])


def _run(argv, timeout):
    """Run sqlcmd; return stdout text. ImporterError on failure."""
    try:
        r = subprocess.run(argv, capture_output=True,
                           timeout=timeout)
    except subprocess.TimeoutExpired:
        raise ImporterError("generic", "sqlcmd timed out")
    except OSError as e:
        raise ImporterError("generic", str(e))
    out = (r.stdout or b"").decode("utf-8", "replace")
    err = (r.stderr or b"").decode("utf-8", "replace")
    if r.returncode != 0 or "\nMsg " in "\n" + out + err:
        # Keep BOTH streams (sqlcmd splits errors across them);
        # the diagnostic log needs the full text, not a snippet.
        detail = "\n".join(
            s.strip() for s in (err, out) if s.strip())[:4000]
        raise ImporterError("generic", detail)
    return out


def _argv(sqlcmd, instance, sql, db=None, timeout=120,
          login_timeout=10):
    """The ONE sqlcmd argv shape. -d goes after -E, before -l:
    inserting it inside "-l 10" made -l swallow "-d" (
    bug: every db= query was malformed). List form throughout,
    so spaces/Arabic in paths survive as single arguments."""
    argv = [sqlcmd, "-S", instance, "-E"]
    if db:
        argv += ["-d", db]
    return argv + ["-l", str(login_timeout), "-t", str(timeout),
                   "-h", "-1", "-W", "-s", "|",
                   "-Q", "SET NOCOUNT ON; " + sql]


def _ident(name):
    return "[" + str(name).replace("]", "]]") + "]"


class SqlcmdReader:
    """Reader over a restored temp database. Use as a context
    manager; the temp database is dropped on exit, always."""

    def __init__(self, bak_path, progress=None, sqlcmd=None,
                 runner=None):
        self.bak_path = str(bak_path)
        self.progress = progress or (lambda stage: None)
        self.sqlcmd = sqlcmd
        self._runner = runner or _run
        self.instance = None
        self._schema = None
        self.stage = "finding"
        self.attempts = []  # restore attempts, for the error log

    def _stage(self, stage):
        self.stage = stage
        self.progress(stage)

    # -- plumbing -------------------------------------------------
    def _q(self, sql, db=None, timeout=120):
        argv = _argv(self.sqlcmd, self.instance, sql, db=db,
                     timeout=timeout)
        try:
            return self._runner(argv, timeout + 30)
        except ImporterError as e:
            if not e.stage:
                e.stage = self.stage
            raise

    def _probe(self, instance):
        argv = _argv(self.sqlcmd, instance, "SELECT 1",
                     timeout=10, login_timeout=5)
        try:
            self._runner(argv, 20)
            return True
        except ImporterError:
            return False

    def __enter__(self):
        self._stage("finding")
        self.sqlcmd = self.sqlcmd or find_sqlcmd()
        if not self.sqlcmd:
            raise ImporterError("no_sqlcmd", stage="finding")
        for inst in candidate_instances():
            if self._probe(inst):
                self.instance = inst
                break
        if not self.instance:
            raise ImporterError("no_instance", stage="finding")
        self._stage("restoring")
        try:
            self._restore()
        except ImporterError as e:
            self._drop_temp()
            raise ImporterError("restore_failed", e.detail,
                                stage="restoring")
        self._stage("reading")
        return self

    def __exit__(self, *exc):
        self._drop_temp()
        return False

    def _drop_temp(self):
        if not (self.sqlcmd and self.instance):
            return
        try:
            self._q("IF DB_ID('%s') IS NOT NULL BEGIN "
                    "ALTER DATABASE [%s] SET SINGLE_USER WITH "
                    "ROLLBACK IMMEDIATE; DROP DATABASE [%s]; END"
                    % (TEMP_DB, TEMP_DB, TEMP_DB), timeout=60)
        except ImporterError:
            pass  # best effort; a leftover temp DB harms nothing

    def _restore(self):
        from src.models.importer_restore import restore_temp
        restore_temp(self, TEMP_DB)

    # -- reader interface (importer_read.py) -------------------
    def schema(self):
        from src.models.importer_read import schema_of
        return schema_of(self)

    def row_counts(self):
        from src.models.importer_read import row_counts_of
        return row_counts_of(self)

    def rows(self, table):
        from src.models.importer_read import rows_of
        return rows_of(self, table)
