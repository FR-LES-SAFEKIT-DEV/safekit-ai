# Trace Events Documentation: fhmap.c

This file implements the file handle bitmap (fhmap) mechanism for smart reintegration.
Each fhmap tracks which zones of a file have been modified, enabling zone-level
reintegration instead of full-file reintegration after a failover.

## Trace Events

### TRC_FHMAPINIT
**Format:** `(fhmap) -> init_fhmap: (fhnode=0x%x)`
**Level:** 1

Emitted at the entry of `init_fhmap()` when an fhmap is about to be initialized for a given file node. This is the beginning of the smart reintegration tracking setup for a file.

---

### TRC_FHMAPINITERROR
**Format:** `(fhmap) <- init_fhmap: warning existing fhmap 0x%x (fhnode=0x%x)`
**Level:** 0

Emitted in `init_fhmap()` when an fhmap already exists for the given fhnode. This is an unexpected condition — the previous fhmap was not cleaned before a new initialization was requested. The existing fhmap is reused/reinitialized. Level 0 indicates this warrants attention.

---

### TRC_FHMAPINITNEW
**Format:** `(fhmap) <- init_fhmap: new fhmap 0x%x (fhnode=0x%x)`
**Level:** 1

Emitted in `init_fhmap()` when a brand-new fhmap structure has been allocated and associated with the file node. This is the normal path when no previous fhmap existed.

---

### TRC_FHMAPINITREUSE
**Format:** `(fhmap) <- init_fhmap: reuse fhmap 0x%x (fhnode=0x%x)`
**Level:** 1

Emitted in `init_fhmap()` when an existing unused fhmap slot (one not currently associated with any fhnode) is reused for the new file node. This avoids a fresh allocation.

---

### TRC_FHMAPCLEAN
**Format:** `(fhmap) -> clean_fhmap: (fhnode=0x%x)`
**Level:** 1

Emitted at the entry of `clean_fhmap()` when an fhmap is about to be disassociated from its file node. The bitmap memory is retained for later reuse, but the mapping to the fhnode is removed.

---

### TRC_FHMAPCLEANEND
**Format:** `(fhmap) <- clean_fhmap: clean fhmap 0x%x (fhnode=0x%x bitmap=0x%x nbbit=%d nbbit_set=%d nbbit_test=%d)`
**Level:** 0 or 1

Emitted at the end of `clean_fhmap()` after cleanup completes. Logs the fhmap pointer, fhnode, bitmap pointer, total bits, bits set (zones modified), and bits tested (zones checked during reintegration). Level 0 is used if bits were set or tested (indicating the fhmap was actively used), level 1 otherwise.

---

### TRC_FHMAPTERMINATE
**Format:** `(fhmap) -> terminate_fhmap_management: block_nb=%u block_size=%u`
**Level:** 1

Emitted at the entry of `terminate_fhmap_management()` during nfsbox shutdown. Logs the total number of fhmap blocks that were saved and the block size used.

---

### TRC_FHMAPTERMINATEFREE
**Format:** `(fhmap) <- terminate_fhmap_management: free fhmap 0x%x (fhnode=0x%x bitmap=0x%x nbbit=%d nbbit_set=%d nbbit_test=%d)`
**Level:** 1

Emitted for each fhmap entry being freed during shutdown. Provides a final snapshot of each fhmap's statistics. Useful for post-mortem analysis of reintegration effectiveness.

---

### TRC_FHMAPTERMINATEEND
**Format:** `(fhmap) <- terminate_fhmap_management`
**Level:** 1

Emitted at the completion of fhmap termination. All fhmap structures have been freed.
