# DTWAIN vendor files — PLACE THE DLL HERE (not vendored yet)

## What goes here

- `DTWAIN32U.DLL` — the 32-bit Unicode DTWAIN library (the file the
  clinic app loads on Windows). 64-bit builds would use
  `DTWAIN64U.DLL`, but this app ships 32-bit, so only the 32-bit
  DLL is needed.

## Facts (verified 2026-12-07)

- Library: DTWAIN (Dynarithmic TWAIN Library), latest release
  **5.10.1** (the brief's 5.8.0 is outdated).
- Source: https://github.com/dynarithmic/twain_library/releases
  (repo `dynarithmic/twain_library`, Apache 2.0 — see `LICENSE` in
  that repo; the licence file is NOT copied here yet).
- Licence: **Apache License 2.0** — licence-clean for this app
  (attribution only). This is why DTWAIN was chosen over pytwain,
  which is GPLv2 and conflicts with the clinic app's
  ANADOCTORFADY Free Use License. Do NOT bundle pytwain.
- Redistributable: DTWAIN's own redistributable-files page lists
  `DTWAIN32U.DLL` as redistributable with an application.
- Windows: the README in that repo states support for
  Windows 7 / 8.x / 10, 32- and 64-bit. The current online help
  (v5.10) lists Windows 10/11; Windows 7 behaviour of the 5.10.1
  DLL is unproven — test on the owner's Windows 7 PC first.
- The app loads the DLL with `ctypes.WinDLL` (StdCall) from
  `src/models/twain_capture.py`; no `dtwainapi.py` binding file is
  vendored — the module carries its own minimal ctypes binding
  against the documented DTWAIN C API (functions and constants
  verified from the official online help + `dtwain.h` via the
  GitHub connector).

## BLOCKER — why the DLL is not here yet

The DTWAIN package obtained in this Linux VM failed an
execution-risk check and must not be copied into the repository
from there. So the DLL still has to be placed here by hand:

1. On a Windows PC, open the releases page above and download
   the 5.10.1 release.
2. Copy `DTWAIN32U.DLL` (32-bit Unicode) into this folder.
3. Copy the repo's `LICENSE` file into this folder next to it.
4. Record the file's SHA-256 here and in the Round 66 report.

Until then, `twain_capture.py` returns a structured
`dll_missing` error on Windows, and capture falls back to the
folder-watch route (Ai-Dental Export to a watched folder).
Real-hardware verification (H1 sensor present as a TWAIN source,
one live acquire) is still open and unproven.
