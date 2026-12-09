# Trace Events Documentation: toolkit.c

This file implements core request/reply processing logic for the nfsbox middleware:
reply construction, synchronous request completion checking, RPC call/reply dispatching,
and request replication (broadcast) to a remote server.

## Trace Events

### TRN_FREEREP
**Format:** `(debug) Free req->rep req=0x%x xid=0x%x req->rep=0x%x`
**Level:** 6

Emitted when a previously allocated RPC reply buffer is freed before being replaced.

| Location | Context |
|---|---|
| `alloc_reply_header()` | An existing reply buffer is freed before allocating a new one for the same request. This happens when a reply is rebuilt (e.g., after a retransmission or state change). |
| `send_asyncreply()` | The temporary async reply buffer (NFS3ERR_ASYNC) is freed immediately after being sent to the client, since it is not needed for further processing. |

---

### TRN_ALLOCREP
**Format:** `(debug) Alloc req->rep req=0x%x xid=0x%x req->rep=0x%x`
**Level:** 6

Emitted when a new RPC reply buffer is allocated for a request.

| Location | Context |
|---|---|
| `alloc_reply_header()` | A new reply buffer of size `AREPLYHEAD + len` is allocated. The RPC reply header fields (xid, mtype, stat, verf, accept_stat, result) are populated. This is the standard reply construction path used by most reply functions. |

---

### TASWRITESTALE
**Format:** `Async req=0x%x proc=%d on deleted file when=0x%x`
**Level:** 0

Emitted when an asynchronous replicated request receives an NFS3ERR_STALE error, indicating the target file was deleted while the async request was in flight.

| Location | Context |
|---|---|
| `snd_areply()` (async path, result==NFS3ERR_STALE) | The request was an async WRITE and the file was removed between the time the async reply was sent to the client and the actual server completion. The STALE error is absorbed (not treated as fatal) because the file deletion is a legitimate race. Third argument `0` distinguishes this from the `sync_req` path. |
| `sync_req()` (async stale on secondary) | Same scenario but detected during synchronization checking. The local server returned NFS3ERR_STALE for an async request. Third argument `1` distinguishes this path. The error is absorbed if there was a concurrent delete. |

---

### TRN_STALL
**Format:** `(tool) req=0x%x [stat_tp=0x%x] stalled by srv=%d`
**Level:** 6 (local) / 3 (remote)

Emitted when `sync_req()` determines that the request cannot be completed yet because a server hasn't replied.

| Location | Context |
|---|---|
| `sync_req()` (local server check) | The local server (srv=0 implied by 2-arg form) has not replied yet (`stat_tp[0]` is `INI_STAT` or `SEND_STAT`). The request must wait. Returns 0 to caller. |
| `sync_req()` (remote server check) | The remote nfsbox (srv=1) has been sent the request (`SEND_STAT`) but hasn't replied. Both local and remote replies are needed before the client can be answered. Returns 0. |

---

### TRS_RETRY
**Format:** `Locally retrying req=%x`
**Level:** 1

Emitted in `rpc_reply_input()` when the server reply processing returns -1, indicating that the request should be retried locally. The request state is reset to `INI_STAT`/`RRELOCK` and re-queued via `addtoretransqueue()`. This happens for operations that fail transiently and can be retried (e.g., lock contention resolved, race condition).

---

### TRT_INVALIDREMOTEFH
**Format:** `XXX Internal error: invalid remote fh (req=0x%x fhcache[%d]=0x%x)`
**Level:** 0

Emitted in `build_vbuf()` when constructing the I/O vector for a replicated request to the remote server, but the remote file handle for one of the referenced file nodes is invalid (not yet known or lost). This means the namespace doesn't have a valid mapping from the local file handle to the remote one.

This is a serious error in `RFS_PRIM` or `RFS_SECOND` states. It triggers a `dump_fhnode_t()` for diagnostics and causes `build_vbuf()` to return -1, which leads to either a "degraded" or "stopstart" failure depending on the current state.
