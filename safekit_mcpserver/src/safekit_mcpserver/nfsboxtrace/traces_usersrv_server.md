# Trace Events Documentation: usersrv_server.c

This file implements the NFS server-side RPC handlers. It processes server requests for
operations like getattr, setattr, read, write, create, remove, and security descriptor access.

## Trace Events

### TRC_GETSD
**Format:** `(sec) Calling VnodeGetSD stage=%d rc=0x%x`
**Level:** 1

Emitted in the GetSD RPC handler, which retrieves the NTFS security descriptor for a file.

| Stage | Meaning |
|---|---|
| 0 | Before calling `VnodeGetSD()`. The NFS GETSD procedure has been dispatched. |
| 1 | After `VnodeGetSD()` returns. Logs the result code. An error here means the security descriptor could not be retrieved (e.g., file not found, access denied). |
