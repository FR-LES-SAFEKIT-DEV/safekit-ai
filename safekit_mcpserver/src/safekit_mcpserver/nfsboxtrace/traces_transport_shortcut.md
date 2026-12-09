# Trace Events Documentation: transport_shortcut.c

This file implements the Windows kernel shortcut transport layer. Instead of going
through full TCP/RPC, kernel requests are forwarded directly between the minifilter
driver and the nfsbox user-mode process via shared memory.

## Trace Events

### TRS_SHCTDLOCK
**Format:** `(shct) Early shortcut reply req=0x%x req->kreqbuf=0x%x req->data=0x%x`
**Level:** 6

Emitted in `shctReintegreDeadlockSolver()` when entering the deadlock resolution path. When a kernel shortcut request conflicts with a reintegration lock (detected as a potential deadlock in `lock_fh()`), the shortcut request is completed early with a "success" reply to break the deadlock cycle. Logs the request pointer, kernel request buffer, and data buffer.

---

### TRT_SHCTSNDCLNT
**Format:** `(shct) complete req=0x%x xid=0x%x (kreqbuf=0x%x idx=0x%x) stat=0x%x`
**Level:** 6

Emitted in `shctsend_clnt()` when sending a completion reply back to the kernel minifilter driver via the shortcut (shared memory) path. Logs the request pointer, XID, kernel trampoline buffer reference, index within the buffer, and the NFS status code extracted from the reply. This calls `putKernelReq()` to write the result into the trampoline buffer that the filter driver reads.
