# Trace Events Documentation: mount_sfserv.c

This file processes MOUNT protocol replies from the local NFS server and handles
mount point registration in the namespace.

## Trace Events

### TMOUNTREP
**Format:** `mount reply proc %d svn:%d`
**Level:** 3

Emitted when a MOUNT protocol reply is received from a server. Logs the mount procedure number and the server index (`svn`: 0 for local server, 1 for remote server). This trace tracks mount operation progress through the replication middleware.

---

### TMOUNTREPFAIL
**Format:** `mount reply: Insertion failed (node=0x%x)`
**Level:** 3

Emitted when a successful MOUNT reply is received from the server, but the corresponding mount point file handle node could not be inserted into the namespace. Logs the failed mountfh pointer. The node is freed and the mount operation fails at the middleware level. This can happen due to duplicate mount points or namespace corruption.
