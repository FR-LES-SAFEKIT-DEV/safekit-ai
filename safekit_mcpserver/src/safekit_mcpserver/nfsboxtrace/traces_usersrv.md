# Trace Events Documentation: usersrv.c

This file implements the user-mode NFS server dispatch logic, handling post-processing
of NFS operations such as rename, create, and namespace updates.

## Trace Events

### TRN_RENPOSTOP
**Format:** `Rename postop: req=0x%x srcdir=0x%x unknown dstdir`
**Level:** 1

Emitted during RENAME post-operation handling when the destination directory is unknown. The source vnode has been identified, but the target directory for the rename could not be resolved. The request's lock is released to allow a local removal of the stale source entry. This situation can occur when a rename crosses directory boundaries and the destination hasn't been cached in the namespace yet.
