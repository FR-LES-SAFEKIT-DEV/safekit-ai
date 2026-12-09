# Trace Events Documentation: namespace.c

This file manages the in-memory namespace — the tree of file handle nodes (fhnodes)
that maps NFS file handles to names and tracks file state for replication. It handles
insertion, removal, renaming, cleanup, and USN journal-based namespace validation.

## Trace Events

### TRC_RUZONE_BOUNDARY_BOF / TRC_REIZONE_BOUNDARY_BOF / TRC_RUZONE_STATE_VALID
**Level:** 1

Emitted in several namespace operations when zone information for a file node is reset:

| Location | Context |
|---|---|
| `NamespaceClean()` | When cleaning zone info for a file node during removal. Both boundaries reset to BOF (full reintegration required if the file reappears), state set to VALID. |
| `NamespaceAlloc()` | When allocating a new namespace fhnode. Default reintegration policy: boundaries at BOF, state VALID. A new file is assumed to need full reintegration. |
| `NamespaceUpdateName()` | When a node transitions from replicated to non-replicated mode during a rename. Zone info is cleaned by resetting boundaries to BOF. |

---

### TRNS_INSERT
**Format:** `(ns) NamespaceInsert(0x%x) return=%d`
**Level:** 1

Emitted in `NamespaceInsert()` to log the result of inserting a node into the namespace.

| Return value | Meaning |
|---|---|
| `NAMESPACE_OK` | Node successfully inserted into the hash table and linked to its parent. |
| `NAMESPACE_DUP` | A node with the same name already exists in the parent directory. Insertion rejected. |
| `NAMESPACE_INVAL` | Invalid parameters (e.g., null parent or name). Insertion rejected. |

---

### TRNS_REMOVEBYNAME
**Format:** `(ns) NamespaceRemoveByName : fhnode=0x%x return=%d`
**Level:** 1

Emitted in `NamespaceRemoveByName()` to log removal results.

| Variant | Context |
|---|---|
| fhnode=0, return=NAMESPACE_NOTFOUND | The name was not found in the parent directory. |
| fhnode=ptr, return=NAMESPACE_OK | Successfully removed the named node from its parent and the hash table. |

---

### TRNS_FREE
**Format:** `(ns) NamespaceFree(0x%x)`
**Level:** 1

Emitted in `NamespaceFree()` when a namespace fhnode is being freed. The node's memory and associated resources (name strings, zone lists) are released. This is the final step of a namespace entry lifecycle.

---

### TR_USNCHECK_UKNOWN
**Format:** `(usn) Unknown fhnode in parent=0x%x by USN=0x%x%08x`
**Level:** 1

Emitted in `CheckNamespaceWithUsnRecord()` when the USN journal contains a reference to a parent directory that is not in the current namespace. The loaded namespace may be incomplete or invalid. Followed by `TR_USN_RECORD_PART1` and `TR_USN_RECORD_PART2` with the file reference numbers.

---

### TR_USNCHECK_IGNORE
**Format:** `(usn) Ignore fhnode in parent=0x%x by USN=0x%x%08x`
**Level:** 1

Emitted in `CheckNamespaceWithUsnRecord()` when a USN journal entry is being intentionally ignored. This happens in partial namespace mode when the fhcache entry has already been removed or is not tracked. Followed by file reference number traces.

---

### TR_USNCHECK_FAIL
**Format:** `(usn) Discard fhnode=0x%x by USN=0x%x%08x`
**Level:** 1

Emitted in `CheckNamespaceWithUsnRecord()` when the USN journal check detects a mismatch between the namespace and the disk state. The fhcache entry is discarded because the file was modified or moved since the namespace was last synchronized. This invalidates zone-based reintegration for this file.

Emitted at multiple points:
- When detected parents differ between namespace and journal record.
- When structural errors are found at the end of validation.

---

### TR_USN_RECORD_PART1
**Format:** `(usn) reason=0x%x FileReferenceNumber=%.8lx%.8lx'%.8lx%.8lx`
**Level:** 1

Emitted as a companion trace to USN check results. Logs the USN change reason flags and the 128-bit file reference number from the journal record.

---

### TR_USN_RECORD_PART2
**Format:** `(usn) ParentFileReferenceNumber=%.8lx%.8lx'%.8lx%.8lx`
**Level:** 1

Companion to TR_USN_RECORD_PART1. Logs the parent file reference number from the USN journal record.

---

### TRC_RUZONESAVE_SKIPFH
**Format:** `(ruzone) skip save of fhnode=0x%x`
**Level:** 1

Emitted during namespace save (persistence) when a node with ruzone state UNKNOWN is skipped. Since the file's synchronization state between servers is unknown, there is no point in persisting its zone information.
