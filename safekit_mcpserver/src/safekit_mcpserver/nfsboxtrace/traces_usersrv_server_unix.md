# Trace Events Documentation: usersrv_server_unix.c

This file implements the Unix-specific vnode server layer. It manages file descriptors
for open files, reference counting, and cleanup of Unix vnodes (file nodes backed by
POSIX file descriptors).

## Trace Events

### TRS_UCLEAN
**Format:** `server node 0x%0x clean (fd=%d,open_count=%d,res=%d)`
**Level:** 6

Emitted in `clean_vnode_mt()` when cleaning a Unix vnode (closing its file descriptor).

| res | Meaning |
|---|---|
| 1 | The vnode was busy (still referenced by other operations). Cleanup was deferred. |
| 0 | The vnode was successfully cleaned. File descriptor closed. |

---

### TRS_UGETNODE
**Format:** `server getnode 0x%0x (fd=%d,use=%d,res=%d)`
**Level:** 6

Emitted in `getfdbynode()` when obtaining a file descriptor for a namespace node.

| res | Meaning |
|---|---|
| 0 | The node already had an open file descriptor. It was reused. |
| 2 | The node was newly opened. A new file descriptor was obtained. |

Logs the node pointer, file descriptor, and current use count.

---

### TRS_UDUSE
**Format:** `server decuse node 0x%0x (use=%d)`
**Level:** 6

Emitted in `decusenode()` and `decuseandcleannode()` when decrementing the use count of a Unix vnode. Logs the vnode pointer and the remaining use count after decrement. When the count drops to zero, the vnode may be eligible for cleanup.

---

### TRS_UDGETNODE
**Format:** `server getdirnode 0x%0x (fd=%d,use=%d,res=%d)`
**Level:** 6

Similar to TRS_UGETNODE but specifically for directory nodes. Emitted when obtaining a directory file descriptor.
