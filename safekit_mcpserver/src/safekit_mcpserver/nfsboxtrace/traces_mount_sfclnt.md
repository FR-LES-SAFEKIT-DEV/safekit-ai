# Trace Events Documentation: mount_sfclnt.c

This file handles incoming MOUNT protocol RPC calls, which are used by NFS clients
to mount the replicated filesystem.

## Trace Events

### TCALL_MOUNT_PROC
**Format:** `call req=0x%x mount proc=%d from %d`
**Level:** 2

Emitted at the entry of the mount call input handler when a MOUNT protocol RPC is received. Logs the request pointer, the mount procedure number (e.g., MNT, UMNT, EXPORT), and the origin of the request.

---

### TRACE_INET4_ADDR
**Format:** `in4_addr=0x%x port=%d`
**Level:** 2

Emitted immediately after TCALL_MOUNT_PROC for IPv4 clients. Logs the source IPv4 address and port of the mount request. Helps identify which NFS client is mounting the filesystem.

---

### TRACE_INET6_ADDR
**Format:** `in6_addr=0x%x%x%x%x scope_id=%d port=%d`
**Level:** 2

Emitted for IPv6 clients instead of TRACE_INET4_ADDR. Logs the full 128-bit IPv6 address as four 32-bit words, the scope ID, and the port number.
