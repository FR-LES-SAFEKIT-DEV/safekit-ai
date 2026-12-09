# Trace Events Documentation: fhv.c

This file provides utility functions for NFS file handle tracing and manipulation.

## Trace Events

### TR_FH_LEN12
**Format:** `fh={len=%x data=%x%08x%08x}`
**Level:** 1

Emitted in `trace_fh()` when tracing a file handle with 12-byte data (typical of Windows 64-bit file index handles). Logs the data length and three 32-bit words that constitute the file handle content in network byte order.

---

### TR_FH_LEN20
**Format:** `fh={len=%x data=%x%08x%08x%08x%08x}`
**Level:** 1

Emitted in `trace_fh()` when tracing a file handle with 20 or more bytes of data (typical of Unix or Windows 128-bit file index handles). Logs the data length and five 32-bit words of the file handle. Handles smaller than 20 bytes but larger than 12 are also traced using this format.
