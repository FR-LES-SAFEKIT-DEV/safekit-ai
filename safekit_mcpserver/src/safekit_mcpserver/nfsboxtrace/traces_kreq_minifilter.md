# Trace Events Documentation: kreq_minifilter.c

This file handles communication with the Windows kernel minifilter driver (rfsfilter).
It manages driver registration, role setting, kernel I/O completion, mount point
configuration, and timestamp queries.

## Trace Events

### TDEVICEIOCONTROL
**Format:** `rfsioctl(0x%x) -> 0x%x`
**Level:** 6

Emitted after each `DeviceIoControl` call to the minifilter driver. Logs the IOCTL code and the result code.

| Location | Context |
|---|---|
| `registerClnt()` | Result of `IOCTL_RFSFILTER_IOREG` — registering the nfsbox process with the kernel filter. |
| `kernSetExternalSecondary()` | Result of `IOCTL_RFSFILTER_SETEXTSEC` — setting the external secondary writer PID. |
| `setKRole()` | Result of `IOCTL_RFSFILTER_SETROLE` — informing the filter of the current replication role. |
| `kernelAddMountPoint()` | Results of adding implicit not-replicated paths (`System Volume Information`, `RECYCLER`, `$RECYCLE.BIN`) after a mount point is configured. |

---

### TEVENTSYSDEV
**Format:** `event=0x%x sysdev=0x%x`
**Level:** 6

Emitted in `registerClnt()` after driver registration succeeds. Logs the event handle and system device handle returned by the filter driver. These handles are used for subsequent I/O operations with the filter.

A second variant logs `regevent` and `reghandle` for non-sysdev registration path.

---

### TRC_SETKROLE
**Format:** `(kclt) setKRole %d`
**Level:** 6

Emitted in `setKRole()` before sending the role change to the kernel filter. Logs the role value being set (e.g., PRIMARY, SECONDARY, ALONE). This controls whether the filter intercepts and forwards I/O operations.

---

### TRC_COMPLETE
**Format:** `(krnl)K<- kernelReq=0x%x sessionId=0x%x`
**Level:** 6

Emitted in `sendKernel()` when a kernel I/O request is being completed by sending the result back to the minifilter driver. Logs the kernel request ID and session ID. This is the final step of servicing a kernel-intercepted file operation.

---

### TKERNGETTIMESTAMP
**Format:** `kernGetTimestampFromHandle(0x%x) : modTime = 0x%x/0x%x res=%d`
**Level:** 1

Emitted in `kernGetTimestampFromHandle()` when querying the kernel filter for the last modification time of a file handle. Logs the file handle, the 64-bit timestamp (high/low parts), and the result code. Used for reintegration timestamp synchronization.

---

### TRN_GETMISSED
**Format:** `kernGetMissedReqs : value=(0x%x,0x%x) res=%d`
**Level:** 1

Emitted in `kernGetMissedReqs()` when querying the kernel filter for the count of uncompleted requests during the filter instance lifetime. Logs the 64-bit missed count and result. A nonzero count may indicate that some I/O operations were lost or not properly replicated.
