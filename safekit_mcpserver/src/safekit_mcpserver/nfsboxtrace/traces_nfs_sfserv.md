# Trace Events Documentation: nfs_sfserv.c

This file implements the NFS server-side reply processing: dissecting replies from both
the local and remote NFS servers, managing replication synchronization, handling zone
boundary updates, and namespace post-processing after create/rename/lookup operations.

## Trace Events

### TRN_FREEREP
**Format:** `(debug) Free req->rep req=0x%x req->rep=0x%x`
**Level:** 6

Emitted when an existing reply buffer is freed before being replaced with a new one.

| Location | Context |
|---|---|
| `copy_rep()` | When copying a server reply, the old reply buffer is freed before the new copy is stored. |
| `reirmdir_rep()` | When dissecting a RENAME reply that was generated from a rmdir-to-rename conversion, the old reply is freed before parsing. |

---

### TRN_ALLOCREP
**Format:** `(debug) Alloc req->rep req=0x%x req->rep=0x%x`
**Level:** 6

Emitted when a new reply buffer is allocated for a request.

| Location | Context |
|---|---|
| `copy_rep()` | After copying the server reply body into a new buffer. |
| `reirmdir_rep()` | After dissecting the RENAME reply and constructing a synthetic RMDIR reply. |

---

### TRN_REIRMDIRCPL
**Format:** `(clnt) req=0x%x rmdir/rename completed status=%d`
**Level:** 6

Emitted in `reirmdir_rep()` after dissecting the RENAME reply to extract the RMDIR result status. This completes the rmdir-to-rename hack used during reintegration — the RENAME reply is converted back to look like a RMDIR reply to the caller.

---

### TRC_RUZONE_BOUNDARY_EOF
**Format:** `(ruzone) ruzone_boundary=EOF`
**Level:** 1

Emitted when a zone boundary is set to end-of-file, indicating that zone-level reintegration is sufficient (no full-file reintegration needed).

| Location | Context |
|---|---|
| Create post-processing (svn==0, ORIGIN_NFSBOX) | After a replicated create from the primary, the file exists on both servers. Zone boundary set to EOF. |
| Create post-processing (svn==1) | After the secondary replies to a 2-phase create. Both servers have the file. Boundaries set to EOF. |
| Setattr reply (ORIGIN_NFSBOX success) | Setattr succeeded on the secondary. File attributes in sync. |
| Setattr reply (both OK) | Setattr succeeded on both servers. |
| Reicopy (ORIGIN_NFSBOX readdir) | During readdirplus zone-on processing. |

---

### TRC_REIZONE_BOUNDARY_EOF
**Format:** `(ruzone) reizone_boundary=EOF`
**Level:** 1

Companion to TRC_RUZONE_BOUNDARY_EOF — the reintegration zone boundary is also set to end-of-file. Emitted alongside ruzone_boundary_EOF in create and copy post-processing.

---

### TRC_RUZONE_BOUNDARY_BOF
**Format:** `(ruzone) ruzone_boundary=BOF`
**Level:** 1

Emitted when zone boundaries are reset to beginning-of-file, forcing full reintegration.

| Location | Context |
|---|---|
| Create post-processing (svn==0, ORIGIN_CLIENT) | After a local client create, the file was NOT yet created on the remote server. Full reintegration required. |

---

### TRC_REIZONE_BOUNDARY_BOF
**Format:** `(ruzone) reizone_boundary=BOF`
**Level:** 1

Companion to TRC_RUZONE_BOUNDARY_BOF — reintegration zone boundary also reset to BOF.

---

### TRC_RUZONE_STATE_VALID
**Format:** `(ruzone) ruzone_valid=1 (VALID)`
**Level:** 1

Emitted when the ruzone state for a file node is set to VALID after a successful replicated rename or a complete zone synchronization. The zone map can be used for smart reintegration.

| Location | Context |
|---|---|
| Rename reply (ORIGIN_NFSBOX success) | Rename succeeded on the secondary. The destination file's zone state is now valid. |
| Rename reply (both OK) | Rename succeeded on both servers. |

---

### TRC_RUZONE_STATE_UNKNOWN
**Format:** `(ruzone) ruzone_valid=0 (UNKNOWN)`
**Level:** 1

Emitted during create/lookup/readdir post-processing in partial namespace mode. A newly inserted fhcache entry from a readdir or lookup response is marked with UNKNOWN zone state because its synchronization status between the two servers is not yet known.

---

### TRS_CREATE_RACE
**Format:** `Race detected between proc=%d and another namespace update (fhcache=%x)`
**Level:** (short trace)

Emitted when a race condition between a CREATE and another concurrent namespace update is detected in the shortcut reply path. The file entry already exists in the namespace when the create reply arrives. Logs the NFS procedure and the fhcache pointer.

---

### TR_NFSSERVIN
**Format:** `reply req=0x%x proc=%d stat=%d`
**Level:** 3

Emitted in the main NFS server reply processing function when the server reply has been received and decoded. Logs the request pointer, NFS procedure number, and the NFS status code from the reply. This is the primary "server reply in" tracepoint for all NFS operations.
