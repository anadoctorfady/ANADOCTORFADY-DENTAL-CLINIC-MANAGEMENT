"""(B): live X-ray sensor capture - folder watcher.

No Tkinter here: plain polling (1 s) over the sensor folder
(recursively -- the sensor app writes ``<folder>\\<session>\\*.iosb``),
testable against a temp folder with no sensor and no display.
``watchdog`` is deliberately NOT a dependency; polling is the
mechanism, as specified.

Flow (tooth is picked first, then capture starts):
- 'iosb' / 'image' / 'dicom': a matching file is taken immediately;
  any other type only produces a warning event (never a capture).
- 'auto' (default):.iosb and.dcm are taken immediately; a regular
  image is HELD for up to ``auto_wait`` seconds (default 6.0) because
  the sensor app also writes a JPG/PNG thumbnail -- if an.iosb
  arrives in that window it wins and the held image is dropped.
- DICOM files are stored as-is (bytes pass through; another layer
  owns DICOM rendering).

HARDWARE NOTE: the user's sensor is a Woodpecker / DTE i-Sensor
H1 driven by Ai-Dental (TWAIN driver). Verified from Ai-Dental's
manual: after an exposure the image stays in Ai-Dental's own
database -- NO loose file appears; a file appears only on manual
Export (folder + PNG/JPG/JPEG/BMP/DCM). So this watcher is the
FALLBACK route, fed by Ai-Dental Export (or any sensor software
that does write files); the PRIMARY route is TWAIN-direct capture
(see twain_capture.py). It stays GENERIC: it accepts.iosb, regular
images and DICOM, with folder + format configurable per machine,
and LOGS EVERY new file (name, extension, size, time). Unknown
types are reported + skipped with a logged reason, never silently
dropped, never a crash..iosb-from-Ai-Dental is UNVERIFIED: the
.iosb layout is the only.iosb fact we have.

The sensor app may move/delete a file within seconds, so every new
file's bytes are snapshotted into memory the moment it is seen, and
an.iosb is only accepted once zstd decompression of the snapshot
has succeeded. Each step is logged via sensor_capture.log_sensor.

Events are plain dicts: ``{"action": "accepted"|"pending"|"rejected",
"kind": "iosb"|"image"|"dicom"|"other", "path":..., "data": bytes,
"image": PIL image or None, "info": iosb result or None,...}``.
``on_file(event)`` is called for accepted captures,
``on_warning(event)`` for rejected files. ``time_fn`` (default
``time.monotonic``) and ``auto_wait`` are injectable so tests can
drive the 6 s auto rule without sleeping 6 seconds.
"""
import time
from datetime import datetime
from pathlib import Path

from src.models.iosb import decompress_iosb
from src.models.sensor_capture import (AUTO_WAIT, FORMATS, classify_file,
                                       log_sensor)


class SensorWatcher:
    """Poll a sensor folder and emit capture events (dicts)."""

    def __init__(self, folder, fmt="auto", on_file=None, on_warning=None,
                 poll_interval=1.0, auto_wait=AUTO_WAIT, time_fn=None,
                 log_path=None):
        if fmt not in FORMATS:
            raise ValueError(f"capture format must be one of {FORMATS}")
        self.folder = Path(folder)
        self.fmt = fmt
        self.on_file = on_file
        self.on_warning = on_warning
        self.poll_interval = poll_interval
        self.auto_wait = auto_wait
        self.time_fn = time_fn or time.monotonic
        self.log_path = log_path
        self.seen = {}
        self.pending = {}

    def _log(self, message):
        log_sensor(message, self.log_path)

    def _emit(self, event):
        if event["action"] == "accepted" and self.on_file:
            self.on_file(event)
        elif event["action"] in ("rejected", "warning") and self.on_warning:
            self.on_warning(event)
        return event

    def _snapshot(self, path):
        try:
            with open(path, "rb") as handle:
                return handle.read()
        except OSError:
            self._log(f"gone before snapshot: {path}")
            return None

    def _accept(self, path, kind, data, extra=None):
        event = {"action": "accepted", "kind": kind, "path": str(path),
                 "data": data, "image": None, "info": None}
        if extra:
            event.update(extra)
        self._log(f"accepted {kind}: {path}")
        return self._emit(event)

    def _reject(self, path, kind, reason):
        event = {"action": "rejected", "kind": kind, "path": str(path),
                 "data": None, "reason": reason}
        self._log(f"rejected {kind} ({reason}): {path}")
        return self._emit(event)

    def _process_new(self, path, now):
        kind = classify_file(path)
        if kind == "other":
            return self._reject(path, kind, "unsupported file type")
        data = self._snapshot(path)
        if data is None:
            return None
        if kind == "iosb":
            if self.fmt not in ("auto", "iosb"):
                return self._reject(path, kind,
                                    f"capture format is '{self.fmt}'")
            result = decompress_iosb(data)
            if not result.get("ok"):
                return self._reject(
                    path, kind, f"bad .iosb: {result.get('error')}")
            dropped = sorted(self.pending)
            self.pending.clear()
            return self._accept(path, kind, data, {
                "image": result["image"], "info": result,
                "dropped_pending": dropped})
        if self.fmt == "auto" and kind == "image":
            self.pending[str(path)] = (now, data)
            self._log(f"held image, waiting up to {self.auto_wait}s "
                      f"for .iosb: {path}")
            return {"action": "pending", "kind": kind,
                    "path": str(path), "data": data}
        if self.fmt == "auto" or self.fmt == kind:
            return self._accept(path, kind, data)
        return self._reject(path, kind,
                            f"capture format is '{self.fmt}'")

    def check_pending(self, now=None):
        """Accept held images whose auto-wait has expired."""
        now = self.time_fn() if now is None else now
        events = []
        for path in sorted(self.pending):
            first_seen, data = self.pending[path]
            if now - first_seen >= self.auto_wait:
                del self.pending[path]
                events.append(self._accept(Path(path), "image", data))
        return events

    def scan_once(self, now=None):
        """One poll pass. Returns the events produced (may be empty)."""
        now = self.time_fn() if now is None else now
        events = []
        if not self.folder.is_dir():
            self._log(f"sensor folder missing: {self.folder}")
            return events
        try:
            files = sorted(p for p in self.folder.rglob("*")
                           if p.is_file())
        except OSError:
            return events
        for path in files:
            key = str(path)
            try:
                stat = path.stat()
            except OSError:
                continue
            sig = (stat.st_size, stat.st_mtime_ns)
            if self.seen.get(key) == sig:
                continue
            self.seen[key] = sig
            # Log EVERY new file (name, extension, size, time), known
            # or unknown: until the user reports what Ai-Dental
            # actually writes, this log is how we learn the real
            # folder/extension. Unknown types are still rejected
            # below, with their reason logged -- never silently lost.
            stamp = datetime.fromtimestamp(
                stat.st_mtime).isoformat(timespec="seconds")
            self._log(f"seen: {path.name} ext={path.suffix.lower() or '-'} "
                      f"size={stat.st_size} mtime={stamp}")
            event = self._process_new(path, now)
            if event is not None:
                events.append(event)
        events.extend(self.check_pending(now))
        return events

    def poll(self, stop_after=None, on_tick=None):
        """Poll forever (or ``stop_after`` seconds). For the UI layer."""
        start = self.time_fn()
        while True:
            self.scan_once()
            if on_tick:
                on_tick()
            if stop_after is not None and \
                    self.time_fn() - start >= stop_after:
                return
            time.sleep(self.poll_interval)
