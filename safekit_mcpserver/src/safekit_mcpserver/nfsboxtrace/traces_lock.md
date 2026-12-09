# Trace Events Documentation: lock.c

This file implements file handle locking for the nfsbox middleware. Locks ensure that
concurrent NFS requests targeting the same file are serialized, preventing data corruption
during replication. It also handles deadlock detection between kernel shortcut requests
and reintegration locks.

## Trace Events

### TRN_ULOCK
**Format:** `(lock) req=0x%x unlock fhcache=0x%x id=0x%x`
**Level:** 6

Emitted at the entry of `unlock_fh_internal()` when a file handle lock is about to be released. Logs the request that held the lock, the fhcache node being unlocked, and the lock identifier.

---

### TRN_FREELOCK
**Format:** `(lock) free fhlock=0x%x id=0x%x req=0x%x`
**Level:** 6

Emitted in `unlock_fh_internal()` when the lock structure is actually found and freed. Logs the fhlock structure pointer, its ID, and the owning request. After this, the lock slot is returned to the free list and any waiting requests are woken up.

---

### TRN_LOCK
**Format:** `(lock) req=0x%x lock fhcache=0x%x id=0x%x`
**Level:** 6

Emitted at the entry of `lock_fh()` when a request attempts to acquire a lock on a file handle. Logs the requesting req, the target fhcache, and the lock ID. If no conflict exists, the lock is granted immediately; otherwise the request enters a wait state.

---

### TLOCKEXIST
**Format:** `existing fhlock`
**Level:** 6

Emitted in `lock_fh()` when a retransmission of a request finds that a lock with the same ID already exists. This is normal for retransmitted requests — the existing lock state is re-evaluated instead of creating a new one.

---

### TMISSEDPOTDEAD
**Format:** `XXX INTERNAL ERROR: missed potential deadlock for fhlock=0x%x id=0x%x req=0x%x`
**Level:** 1

Emitted in `lock_fh()` on Windows when re-evaluating an existing lock for a retransmission, and the lock is in WAITING state. This indicates a potential deadlock condition was previously missed. It is an internal consistency warning.

---

### TRN_RETEST
**Format:** `(lock) req=0x%x lock fhcache=0x%x id=0x%x retest : conflict`
**Level:** 6

Emitted in `lock_fh()` when a retransmitted request re-tests its existing lock and finds that the conflict with another lock still exists. The request continues waiting.

---

### TRN_CONFLICT
**Format:** `(lock) conflicts with req=0x%x xid=0x%x id=0x%x`
**Level:** (short trace, level set by caller)

Emitted in `lock_fh()` when a new lock request conflicts with an already-held lock. Logs the conflicting lock owner's request pointer, XID, and lock ID. The incoming request will be put in a wait queue until the conflicting lock is released.

---

### TPOTDEAD
**Format:** `XXX potential deadlock`
**Level:** 1

Emitted in `lock_fh()` on Windows when a shortcut (kernel) request conflicts with an active lock held by a reintegration request. This is a potential deadlock situation because the kernel cannot proceed while holding kernel resources. The shortcut request is completed early via a deadlock solver to break the cycle.

---

### TCONCURRENT
**Format:** `XXX concurrent access from local & remote on fhcache=0x%x (req=0x%x)`
**Level:** 1

Emitted in `lock_fh()` on Windows when a shortcut (kernel) request conflicts with a lock held by a request from `ORIGIN_NFSBOX` (the remote machine's replication stream). This logs concurrent local and remote access to the same file, which may indicate a replication contention scenario.

---

### TULOCKALL
**Format:** `unlock_all req=0x%x force:%d fhlocked:%d`
**Level:** 6

Emitted at the entry of `unlock_all()` when releasing all file handle locks held by a request. Logs the request pointer, the force flag (whether to force unlock even in abnormal states), and the current `fhlocked` count (number of locks held).

---

### TULOCKALLPB
**Format:** `unlock_all pb fhlocked %d xid:0x%x state %d`
**Level:** 0

Emitted in `unlock_all()` after all locks have been iterated but `fhlocked` is still nonzero. This is a consistency error — the lock count doesn't match the actual number of locks found and freed. Logs the remaining lock count, request XID, and request state (`etat`). This condition should not occur in normal operation.
