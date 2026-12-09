# Trace Events Documentation: main.c

This file contains the nfsbox main loop, initialization/shutdown, state management,
failure handling, context dumping, and monitoring logic.

## Trace Events

### TRC_SET_NAMESPACEVALID
**Format:** `Set namespaceValid=%d`
**Level:** 4

Emitted in `set_namespace()` when the namespace validity flag changes. Value 1 means the namespace is activated (the in-memory file handle cache can be used for zone reintegration). Value 0 means the namespace is deactivated. This controls whether smart (zone-based) reintegration is possible.

---

### TRC_SET_NAMESPACECONTENT
**Format:** `Set namespaceContent=%d`
**Level:** 0

Emitted in `set_namespace()` when the namespace content type changes. The value indicates the level of namespace knowledge (e.g., NAMESPACECONTENT_UNKNOWN, NAMESPACECONTENT_PARTIAL, NAMESPACECONTENT_FULL). This affects reintegration strategy.

---

### TRC_DEBUGLN
**Format:** `(debug) %d %d line=%d`
**Level:** 6

Debug breadcrumb traces emitted at key decision points throughout `handle_failure()` and `dump_and_notify()`. The first argument is a tag (505 = failure handler), the second a sequence number (1 = handle_failure path, 2 = dump_and_notify path), and the third is the source line number. These traces reconstruct the exact code path taken during complex failure handling sequences.

| Location | Context |
|---|---|
| `handle_failure()` (multiple sites) | Tracks entry, serialization wait, conflict resolution, and exit paths through the failure handler. |
| `dump_and_notify()` (multiple sites) | Tracks execution through the notification logic that calls `nfsadmin` with "allowalone", "degraded", "stopstart", etc. |

---

### TRN_DUMPING
**Format:** `(dump) Dumping context`
**Level:** 3

Emitted in `dump_and_notify()` when a full context dump is initiated. This writes diagnostic state (request tables, lock state, statistics, trace buffer) to a file for post-mortem analysis. Triggered by explicit signal or by failure handling.

---

### TRN_SYNCTIMESTAMPDIR
**Format:** `(debug) SYNCTIMESTAMPDIR writer event=%d timestamp=%d`
**Level:** 6

Emitted when writing the synchronization timestamp to a directory-based marker file. The first argument indicates the phase (0 = before write, 1 = after write). The timestamp value records when the last replicated operation was acknowledged.

| Location | Context |
|---|---|
| `rfssync_rpc()` | Writing sync timestamp during RPC state exchange. |
| Main monitoring loop | Periodic sync timestamp updates to persist replication synchronization state. |
| Main loop (reintegration) | Updating sync timestamp during active reintegration. |
| Main loop (idle reset) | Resetting timestamp with special marker `0xaaaaaaaa` during idle periods. |

---

### TRC_SETSTATE
**Format:** `(debug) Set new_state=%d last_state=%d`
**Level:** 1

Emitted in `setstate_rpc()` when the nfsbox internal state is changing. This is the master state transition trace. Logs the new state number and the previous state. States include RFS_WAIT, RFS_ALONE, RFS_PRIM, RFS_SECOND, RFS_PREI, RFS_REI, RFS_DEGRADED, etc. State transitions drive replication behavior changes.

---

### TRN_SYNCTPROBE
**Format:** `Replication idle, sending NULL probe`
**Level:** 6

Emitted in the main monitoring loop when replication has been idle (no replicated operations for a threshold period). A NULL NFS RPC probe is sent to the remote nfsbox to keep the replication link alive and update synchronization timestamps.

---

### TRN_EXCEPTION
**Format:** `(dump) INTERNAL ERROR Exception: Code=0x%x Flags=0x%x Address=0x%x`
**Level:** 0

Emitted in `NfsboxExceptionFilter()` (the Win32 structured exception handler) when a crash or unhandled exception occurs. Logs the exception code (e.g., ACCESS_VIOLATION), exception flags, and the faulting instruction address. This is immediately followed by a context dump.
