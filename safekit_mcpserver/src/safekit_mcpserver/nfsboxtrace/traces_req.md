# Trace Events Documentation: req.c

This file manages NFS request structures: allocation, lookup by XID, hash table management,
request cleanup, and the internal retransmission mechanism used during failover transitions.

## Trace Events

### TRN_FINDREQX
**Format:** `(req) find_reqx: Associated req=0x%x for xid=0x%x`
**Level:** 6

Emitted in `find_reqx()` when a request matching a given XID is found in the hash table. Used during reply processing to locate the original request structure for an incoming server reply.

---

### TRN_ALLOCREQH
**Format:** `(req) Alloc_reqx: Hash xid=0x%x => hxkey=0x%x`
**Level:** 6

Emitted at the beginning of `alloc_reqx()` when a new request allocation is attempted. Logs the XID, its computed hash bucket, and the origin of the request. This is the entry point of request allocation.

---

### TRN_ALLOCREQR
**Format:** `(req) Alloc_reqx: found req=0x%x for xid=0x%x`
**Level:** 6

Emitted in `alloc_reqx()` when the XID already exists in the hash table, meaning this is a retransmission. The existing request structure is returned. No new allocation occurs.

---

### TRN_ALLOCREQN
**Format:** `(req) New req=0x%x xid=0x%x kernelReq=0x%x data=0x%x datalen=0x%x`
**Level:** 6

Emitted in `alloc_reqx()` when a genuinely new request is allocated and inserted into the hash table. On Windows, logs the kernel request pointer, data buffer, and data length. On Unix, logs the origin and zero placeholders.

---

### TRN_FREEREQ
**Format:** `(req) cleaned req=0x%x xid=0x%x callBuff=0x%x kreqbuf=0x%x data=0x%x`
**Level:** 6

Emitted in `free_req()` when a request structure is cleaned up and removed from the hash table. Logs the request pointer, XID, and platform-specific data (Windows: kreqbuf and data pointers; Unix: zeroes). The request slot is returned to the free pool.

---

### TRN_FREEREP
**Format:** `(debug) Free req->rep req=0x%x xid=0x%x req->rep=0x%x`
**Level:** 6

Emitted in `free_req()` when the stored reply buffer associated with a request is freed during request cleanup. This happens for non-idempotent requests whose reply was cached for retransmission handling.

---

### TRR_INTRETRANS
**Format:** `OnAlone retrans start`
**Level:** 4

Emitted in `onAlone()` at the beginning of the internal retransmission sweep. When nfsbox transitions to ALONE state (the remote server is lost), all pending requests that were waiting for a remote reply are swept and re-queued for local-only completion.

---

### TRR_INTRETRANSEND
**Format:** `OnAlone retrans end`
**Level:** 4

Emitted in `onAlone()` at the end of the internal retransmission sweep. All pending duplicate requests have been re-queued.

---

### TRN_INTRETR
**Format:** `(req) internal retrans xid=0x%x req=0x%x`
**Level:** 6

Emitted in the retransmit thread when processing an entry from the retransmit queue. Logs the XID and the found request pointer (NULL if the request expired or was already completed by the time the retransmit thread processes it).

---

### TRN_INTREM
**Format:** `(req) async remove xid=0x%x req=0x%x`
**Level:** 6

Emitted in `remove_req()` when a stale or obsolete request is being internally removed from the hash table. This is used for cleanup of requests from previous replication generations or timed-out entries.
