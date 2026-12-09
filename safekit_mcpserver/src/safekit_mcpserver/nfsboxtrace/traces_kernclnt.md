# Trace Events Documentation: kernclnt.c

This file implements the kernel client interface on Windows. It processes requests from
the kernel minifilter driver (file creates, writes, renames, etc.) and sends completions
back via a trampoline buffer mechanism. It is the bridge between the Windows file system
filter and the NFS replication middleware.

## Trace Events

### TRC_SETZERO
**Format:** `Set Zero Data: xid=0x%x start=(0x%x,0x%x) end=(0x%x,0x%x)`
**Level:** 6

Emitted in `setwattr_clnt()` when a WriteZero (FSCTL_SET_ZERO_DATA equivalent) RPC is being prepared. Logs the kernel request ID and the start/end range of the zero-fill operation. This is used for sparse file support during replication.

---

### TRC_SETVALID
**Format:** `Setwattr Set VDL : xid=0x%x value=(0x%x,0x%x)`
**Level:** 6

Emitted in `setwattr_clnt()` when a SetFileValidData (Valid Data Length) attribute is being replicated. Logs the kernel request ID and the 64-bit VDL value. VDL is a Windows-specific optimization that avoids zero-filling newly allocated disk space.

---

### TRC_SETSPARSE
**Format:** `Setwattr Set Sparse : xid=0x%x`
**Level:** 6

Emitted in `setwattr_clnt()` when the sparse attribute is being set on a file for replication. Logs only the kernel request ID.

---

### TRC_SETCOMPRESS
**Format:** `Setwattr Set Compression : xid=0x%x`
**Level:** 6

Emitted in `setwattr_clnt()` when the compression attribute is being set on a file for replication. Logs the kernel request ID.

---

### TRC_SET_ALLOCSIZE
**Format:** `Setwattrex Set allocation size : xid=0x%x value=(0x%x,0x%x)`
**Level:** 6

Emitted in `setwattrex_clnt()` when an AllocationSize attribute change is being replicated. Logs the kernel request ID and the 64-bit allocation size. This extended setattr operation resizes the allocation without changing the file's logical size.

---

### TRC_PUTREQ
**Format:** `(kclt) completion kreqbuf=0x%x idx=0x%x kernelReq=0x%x`
**Level:** 6

Emitted in `putKernelReq()` when a kernel request is being completed by writing the result back to the trampoline buffer shared with the minifilter driver. Logs the trampoline buffer reference, the index within the buffer, and the kernel request ID.

---

### TRC_IOSINK
**Format:** `XXX KERNEL IO TRANSPORT DISCONNECTED [reason=0x%x]`
**Level:** 0

Emitted in `getKernelReq()` when the kernel I/O pump receives no data or encounters an error while nfsbox is not in degraded state. This indicates the communication channel with the kernel filter driver has broken. Logs the received data length (or error code). Triggers a "degraded" failure mode.

---

### TRC_ALLOC
**Format:** `(krnl)K-> nbreq=%d kernelReq [0x%x ->0x%x]`
**Level:** 6

Emitted in `getKernelReq()` after successfully reading a batch of kernel requests from the trampoline buffer. Logs the number of requests in the batch and the range of kernel request IDs (first to last).

---

### TRC_WATCHDOG
**Format:** `XXX KERNEL WATCHDOG (%d req pending)`
**Level:** 1

Emitted in `getKernelReq()` when the kernel filter reports a watchdog event — I/O requests have been pending too long without completion. Logs the number of timed-out requests. Depending on the nfsbox state, this triggers either "alone" (if in replication) or "stopstart" failure handling.

---

### TRC_SHARING
**Format:** `Conflicting Create from pid=%d`
**Level:** 1

Emitted in `getKernelReq()` when the kernel filter reports that a process is accessing replicated files with conflicting sharing modes (e.g., opening a file in a way that blocks replication). Logs the process count. If `CONF_FLAG_STOPIFSHARING` is configured, this triggers a stop.

---

### TRC_TRANSACTION
**Format:** `Transactional Create from pid=%d`
**Level:** 1

Emitted in `getKernelReq()` when a process opens a file using transactional NTFS (TxF). Transactional file access undermines replication consistency guarantees. Logs the process count.

---

### TRC_CREATE
**Format:** `(kclt) Create kernelReq=0x%x sessionId=0x%x`
**Level:** 6

Emitted in `getKernelReq()` when a CREATE request is received from the kernel filter. The minifilter detected a file create/open operation on a replicated path. Logs kernel request ID and session ID.

---

### TRC_LOOKUP
**Format:** `(kclt) Lookup kernelReq=0x%x sessionId=0x%x`
**Level:** (short trace)

Emitted in `getKernelReq()` when an unexpected LOOKUP request is received from the kernel filter. This should not normally happen and may indicate a version mismatch between nfsbox and the rfsfilter driver.

---

### TRC_WRITE
**Format:** `(kclt) Write kernelReq=0x%x sessionId=0x%x offset=0x%08x:%08x len=0x%x`
**Level:** 6

Emitted in `getKernelReq()` when a WRITE request is received from the kernel filter. Logs the kernel request ID, session ID, 64-bit file offset, and write length. This is on the hot path for all replicated writes.

---

### TRC_SETATTR
**Format:** `(kclt) Setattr kernelReq=0x%x sessionId=0x%x mask=%x`
**Level:** 6

Emitted in `getKernelReq()` when a SETATTR (SetFileInformation) request is received from the kernel filter. Logs the kernel request ID, session, and the attribute mask indicating which attributes are being changed (time, size, etc.).

---

### TRC_SETSEC
**Format:** `(kclt) Setsec kernelReq=0x%x sessionId=0x%x`
**Level:** 6

Emitted in `getKernelReq()` when a set-security-descriptor request is received from the kernel filter. NTFS ACLs and security descriptors are replicated through this path.

---

### TRC_DELETE
**Format:** `(kclt) Delete kernelReq=0x%x sessionId=0x%x`
**Level:** 6

Emitted in `getKernelReq()` when a DELETE (file remove) request is received from the kernel filter.

---

### TRC_MKDIR
**Format:** `(kclt) Mkdir kernelReq=0x%x sessionId=0x%x`
**Level:** 6

Emitted in `getKernelReq()` when a MKDIR (directory create) request is received from the kernel filter.

---

### TRC_RMDIR
**Format:** `(kclt) Rmdir kernelReq=0x%x sessionId=0x%x`
**Level:** 6

Emitted in `getKernelReq()` when a RMDIR (directory remove) request is received from the kernel filter.

---

### TRC_RENAME
**Format:** `(kclt) Rename kernelReq=0x%x sessionId=0x%x`
**Level:** 6

Emitted in `getKernelReq()` when a RENAME request is received from the kernel filter.

---

### TRC_SYMLINK
**Format:** `(kclt) Symlink kernelReq=0x%x sessionId=0x%x`
**Level:** 6

Emitted in `getKernelReq()` when a SYMLINK (symbolic link creation) request is received from the kernel filter.

---

### TRC_HARDLINK
**Format:** `(kclt) Link kernelReq=0x%x sessionId=0x%x`
**Level:** 6

Emitted in `getKernelReq()` when a hard LINK request is received from the kernel filter.
