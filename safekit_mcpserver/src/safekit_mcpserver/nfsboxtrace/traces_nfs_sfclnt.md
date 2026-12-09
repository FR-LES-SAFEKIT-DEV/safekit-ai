# Trace Events Documentation: nfs_sfclnt.c

This file implements the NFS client-side call processing: incoming NFS and NFSACL RPC
call dispatching, request-level filtering (read-only checks), replication configuration
exchange, and per-procedure handling (rename, rmdir, setattr, reintegration zone updates).

## Trace Events

### TRN_CALLINPUT
**Format:** `(cinp) Call req=0x%x proc=%d`
**Level:** (short trace)

Emitted at the entry of both the NFS and NFSACL call input dispatchers when an incoming RPC call has been decoded and is about to be processed. Logs the request pointer and the NFS procedure number. This is the main entry point trace for every call arriving from an NFS client or the kernel filter.

| Location | Context |
|---|---|
| NFS call dispatcher | Every NFS3 call (read, write, create, remove, rename, etc.). |
| NFSACL call dispatcher | Every NFSACL call (getacl, setacl). |

---

### TRC_READONLY
**Format:** `reject request when read-only: proc=%d mode=%d req=0x%x xid=0x%x fhnode=0x%x origin=%d`
**Level:** 1

Emitted in the read-only test function when a write request is rejected because the filesystem is currently read-only. This happens when:
- The nfsbox state does not allow writes (e.g., RFS_SECOND, RFS_WAIT).
- The file node is in reintegration state but not yet reintegrated.
- The namespace is valid but the state is RFS_WAIT.

The request is replied with NFS3ERR_ROFS.

---

### TRN_SYNCTPROBE1
**Format:** `req=0x%x is a probe from internal client,setting DUP`
**Level:** 2

Emitted in the NFSPROC3_NULL handler when a NULL RPC from reintegre (`ORIGIN_CLIENT_R`) is identified as a synchronization timestamp probe (idle replication heartbeat). The request is marked as a duplicate (`setdup`) so it is forwarded to the remote side, keeping the replication link alive.

---

### TRC_CONFIGCTL
**Format:** `(ruzone) configctl reipacketsize=%u/%u ruzone_blocksize=%u/%u smartreintegration=%u/%u`
**Level:** 0

Emitted in the `REIPROC_CONFIGCTL_2` handler when a reintegration configuration control message is received from the peer. Logs the local and peer values of three parameters: `reipacketsize` (reintegration packet size), `ruzone_blocksize` (zone size for smart reintegration), and `smartreintegration` (enable/disable flag). These values are negotiated at the start of each reintegration session.

---

### TRC_RUZONE_BOUNDARY_BOF
**Format:** `(ruzone) ruzone_boundary=BOF`
**Level:** 1

Emitted in various setattr/setwattr handlers when a file modification forces the ruzone boundary to be reset to beginning-of-file, meaning the entire file must be reintegrated on the next failover.

| Location | Context |
|---|---|
| NFSPROC3_SETWATTREX handler | AllocationSize set on a file. |
| NFSPROC3_SETWATTR handler | ValidDataLength set on a file. |
| SETWATTR from reintegre | Reintegre issuing a set_validdata. |

---

### TRC_REIZONE_BOUNDARY_BOF
**Format:** `(ruzone) reizone_boundary=BOF`
**Level:** 1

Companion to TRC_RUZONE_BOUNDARY_BOF — the reintegration zone boundary is also reset to beginning-of-file. Both boundaries must be reset together to ensure a consistent full reintegration.

---

### TRC_RUZONE_BOUNDARY
**Format:** `(ruzone) ruzone_boundary=0x%x%08x`
**Level:** 1

Emitted in the setattr/setwattr handler when a file size change causes the ruzone boundary to be updated to a new value (the new smaller file size). Only the modified part of the file needs reintegration. Logged as two 32-bit halves of the 64-bit offset.

---

### TRC_RUZONE_STATE_NOTVALID
**Format:** `(ruzone) ruzone_valid=2 (INVALID)`
**Level:** 1

Emitted in the RENAME handler when a rename operation invalidates the ruzone state for the source file node. Since the file could have been modified under a different name, the zone tracking is no longer reliable, and a full reintegration is required.

---

### TRN_RENAME
**Format:** `(clnt) Rename with null fhnode src=0x%x dst=0x%x`
**Level:** (short trace)

Emitted in the NFSPROC3_RENAME handler to log the source and destination fhcache pointers. Tracks which namespace entries are involved in the rename operation.

---

### TRN_REIRMDIR
**Format:** `(clnt) Catched rmdir req=0x%x during reintegration fhnode=0x%x`
**Level:** (short trace)

Emitted when a RMDIR from the primary (`ORIGIN_NFSBOX`) is intercepted during the reintegration phase (`RFS_REI`). The rmdir is converted to a rename to prevent data loss — the directory being removed might still be needed by the ongoing reintegration process.

---

### TRN_REIRMDIRREN
**Format:** `(clnt) req=0x%x rmdir -> rename target=nfsbox0x%x`
**Level:** (short trace)

Emitted when the rmdir-to-rename conversion is executed. The directory is renamed to a temporary name (prefixed with "nfsbox") instead of being removed. Logs the request and the generated rename stamp.
