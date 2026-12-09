# Trace Events Documentation: req_elt.c

This file manages request element (req_elt) structures, which are the transport-level
containers for incoming RPC messages. Each req_elt holds a received buffer, its associated
socket, and metadata.

## Trace Events

### TRN_REQELTFREE
**Format:** `req_elt free req=0x%x`
**Level:** 6

Emitted in `free_req_elt()` when a request element structure is being freed. The associated input buffer is released, and the req_elt is returned to the free pool. This occurs after a request has been fully processed and the transport buffer is no longer needed.

---

### TRN_REQELTNEW
**Format:** `req_elt new req=0x%x sock=0x%x (0x%x) type=0x%x`
**Level:** 6

Emitted in `new_req_elt()` when a new request element is allocated for an incoming message. Logs the req_elt pointer, the socket pointer, the underlying socket file descriptor, and the socket type flags (e.g., MTHR for multi-threaded, shortcut type, etc.).
