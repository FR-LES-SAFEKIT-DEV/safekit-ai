# Trace Events Documentation: usersrv_vnodes.c

This file implements the vnode (virtual node) layer on Windows — the local file system
abstraction that opens, reads, writes, creates, and manages files via the Windows API.
It also handles USN journal checking, directory enumeration, and security descriptor retrieval.

## Trace Events

### TRS_VLOCK / TRS_VUNLOCK
**Format:** `(vnod) -> VnodeLock conflict=%d` / `(vnod) <- VnodeUnlock`
**Level:** 6

Emitted in `VnodeExclusiveLock()` and `VnodeExclusiveUnlock()`. The lock protects the global vnode table during modifications. The conflict argument is 0 if the lock was acquired immediately (trylock succeeded), 1 if the thread had to wait.

---

### TR_WALK_USNJOURNAL
**Format:** `(usn) Read %d records from USN [0x%x%08x,0x%x%08x]. %d fhnode discarded`
**Level:** 0

Emitted after walking the USN change journal for a volume. Logs the number of records processed, the first and last USN values, and the count of fhnode entries discarded (invalidated). Used to verify namespace consistency after nfsbox restart.

---

### TR_USNVOLCHECK_PART1 / TR_USNVOLCHECK_PART2
**Format:** `(usn) Check volume SerialNumber=0x%x FhnodeCount=%d UsnJournalID=0x%x%08x` / `(usn) FirstUsn=0x%x%08x NextUsn=0x%x%08x StartUsnCheck=0x%x%08x`
**Level:** 0

Emitted in `VnodeCheckVolume()` before checking a volume's USN journal. Logs the volume serial number, number of tracked fhnodes, journal ID, and USN range to check.

---

### TRS_FILEMARKED
**Format:** `(usn) Last modification record was marked by reintegre: file already reintegrated`
**Level:** 1

Emitted during USN record analysis when the last modification record for a file was created by the reintegre process itself. The file is already consistent and doesn't need reintegration. A fake modification time is returned to skip it.

---

### TRN_FIDLOOKUP
**Format:** `(fhc) Lookup FID=%.8lx%.8lx'%.8lx%.8lx ->vnode=0x%x`
**Level:** 1

Emitted in `VnodeFileIndex2NfsArgs()` when looking up a file by its 128-bit file index in the namespace. Logs the complete file ID and the found node pointer.

---

### TRS_VALLOC
**Format:** `(vnod) vnodeAlloc vnode=0x%x for fhcache=0x%x (isdir=0x%x)`
**Level:** 6

Emitted in `VnodeAlloc()` when allocating a new vnode for a file handle cache entry. Logs the vnode pointer, the associated fhcache object, and whether it is a directory.

---

### TRS_VDESTROY
**Format:** `(vnod) vnodeDestroy vnode=0x%x`
**Level:** 1

Emitted in `vnodeDestroyAndUnlock()` when a vnode is being permanently destroyed. All associated file handles are closed and resources freed.

---

### TRS_VRESTATTR
**Format:** `(vnod) VnodeClose: Restoring attr for vnode=0x%x`
**Level:** 1

Emitted during vnode close when file attributes (e.g., hidden, system) that were temporarily removed to allow file access are being restored to their original values.

---

### TRS_VCLOSECHILD
**Format:** `(vnod) vnodeCloseChildrenOf(0x%x) openCount=%d`
**Level:** 6

Emitted in `vnodeCloseChildrenOf()` when closing all vnode children of a given parent node. Logs the parent node and the current open count. Used during directory removal to ensure all child file handles are closed.

---

### TRS_VCLOSE
**Format:** `(vnod) vnodeClose vnode=0x%x (ref=0x%x) sync=0x%x`
**Level:** 1

Emitted in `vnodeClose()` when closing a vnode. Logs the vnode pointer, current reference count, and sync mode (whether to flush data before closing).

---

### TRS_VCLOSE1
**Format:** `(vnod) VnodeClose: Closing handle for vnode=0x%x`
**Level:** 6

Emitted in `vnodeClose()` when the reference count reaches zero and the file handle is actually being released. The file will be flushed and the OS handle closed.

---

### TRS_FLUSHFILE
**Format:** `(vnod) Flush file vnode=0x%x fd=0x%x`
**Level:** 6

Emitted when flushing file data to disk before closing. Logs the vnode and the file descriptor being flushed.

---

### TRS_VUNREFIN / TRS_VUNREFOUT
**Format:** `(vnod) -> VnodeUnref(vnode=0x%x)` / `(vnod) <- VnodeUnref(vnode=0x%x) ref=0x%x`
**Level:** 6

Emitted at the entry and exit of `vnodeUnref()`. Logs the vnode and the remaining reference count after decrement. If the refcount drops to zero and the vnode is marked for closing, the close path is triggered.

---

### TRS_VCLOSEALL
**Format:** `(vnod) vnodeCloseAll(0x%x) ...`
**Level:** 1

Emitted in `dovnodeCloseAll()` when closing all open vnodes, typically during stable state transitions (e.g., entering ALONE or WAIT state). Logs the "how" parameter indicating sync behavior (flush vs. discard).

---

### TRN_VCLOSEALLD
**Format:** `(debug) vnodeCloseAll : vnode=0x%x nvnode=0x%x`
**Level:** 1

Emitted for each vnode processed during the close-all loop. Logs the current vnode and the next vnode in the list.

---

### TRS_LRNL
**Format:** `(vnod) VnodeLruRehashNolock: vnode=0x%x vnode->lrulink=0x%x vnode->open=0x%x`
**Level:** 6

Emitted in `vnodeLruRehashNolock()` when rehashing a vnode within the LRU cache (moving it to the head). Logs the vnode, its LRU link status, and open status.

---

### TRS_RECLAIM
**Format:** `(srv) Reclaim vnode=0x%x phase=%d`
**Level:** 6

Emitted during LRU vnode reclaim. Phase 1 means the vnode is being closed; phase 0 means it is being marked for reclaim but cannot be closed yet (still referenced).

---

### TRS_VOPEN
**Format:** `(vnod) vnodeOpen vnode=0x%x (ref=0x%x) -> fd=0x%x`
**Level:** 1

Emitted in `vnodeOpenByIdLocked()` (and similar) when a vnode is opened. Logs the vnode, reference count, and the obtained file descriptor.

---

### TRS_VLOOKUP
**Format:** `(vnod) vnodeOpsLookup(fhcache=0x%x) -> vnode=0x%x err=%d`
**Level:** 1 (normal) / 6 (access denied)

Emitted in `VnodeOpsLookup()` and related functions.

| Variant | Meaning |
|---|---|
| vnode=0, err=ERROR_ACCESS_DENIED | Lookup failed because the absolute path could not be resolved (access denied). |
| vnode=0, err=winerr | Lookup failed to open the file with the given Windows error code. |
| vnode=ptr, err=0 | Lookup succeeded. The found node is returned. |

---

### TRS_VREAD
**Format:** `(vnod) vnodeOpsRead(vnode=0x%x) offset=0x%08x:%08x len=0x%x -> size=0x%x eof=0x%x`
**Level:** 6

Emitted in `VnodeOpsRead()` for read completions. Logs the vnode, 64-bit offset, requested length, actual bytes read, and EOF flag. Also emitted on read failure (size=0, eof=error).

---

### TRS_VWRITE
**Format:** `(vnod) vnodeOpsWrite(vnode=0x%x) offset=0x%08x:%08x len=0x%x -> size=0x%x error=0x%x`
**Level:** 6

Emitted in `VnodeOpsWrite()` after a write completes. Logs the vnode, offset, requested length, bytes written, and Windows error code.

---

### TRS_FLUSHWRITE
**Format:** `(vnod) Flush file vnode=0x%x offset=0x%08x:%08x`
**Level:** 6

Emitted in `VnodeOpsWrite()` when flushing file data after a write. This flush is needed for modification time tracking accuracy.

---

### TRS_VCREATE
**Format:** `(vnod) vnodeOpsCreate(vnode=0x%x) : result=%d`
**Level:** 1 (failure) / 6 (success/cleanup)

Emitted in `VnodeOpsCreate()` and `VnodeOpsMkdir()`.

| Location | Context |
|---|---|
| File already exists | CreateFile failed because the entry already exists in the namespace. |
| CreateFile API failure | The Windows CreateFile call failed. |
| Success path | File/directory created successfully. |
| Cleanup path | Cleanup after a partial create. |

---

### TRS_VSETATTR
**Format:** `(vnod) vnodeOpsSet(attr=0x%x)(vnode=0x%x err=%d)`
**Level:** 6

Emitted at the end of various set-attribute operations. The first argument is a 4-character tag identifying the attribute type:

| Tag | Meaning |
|---|---|
| `'ldv '` | SetValidDataLength (VDL) completion. |
| `'emit'` | SetFileTime (modification time) completion. |
| `'fni '` | SetFileInfos (combined attributes) completion. |
| `'rps '` | SetSparse attribute completion. |
| `'dzs '` | SetZeroData completion. |
| `'pmc'` | SetCompression completion. |

---

### TRS_VGETATTRB / TRS_VGETATTRA
**Format:** `(vnod) vnodeOpsGetInfo(vnode=0x%x)` / `(vnod) vnodeOpsGetInfo(vnode=0x%x) : result=%d`
**Level:** 6

Emitted at the entry (B) and exit (A) of `VnodeOpsGetInfo()` (`GetFileInformationByHandle`). Logs the vnode and the Windows error code on exit.

---

### TRC_RUZONE_BOUNDARY_EOF / TRC_REIZONE_BOUNDARY_EOF / TRC_RUZONE_STATE_VALID / TRC_RUZONE_STATE_UNKNOWN
**Level:** 1

Emitted during readdirplus processing in the vnode layer:

| Location | Context |
|---|---|
| REIPROC_READDIRPLUSZONEON_3 | New nodes from the readdir are considered fully synchronized. Boundaries set to EOF, state to VALID. |
| Partial namespace readdir | New node from readdir in partial namespace mode is marked with UNKNOWN zone state (synchronization status not known). |

---

### TRC_COOKIE
**Format:** `CloseCookie 0x%x`
**Level:** 6

Emitted when closing a directory enumeration cookie (calling `FindClose`). The cookie identifies the directory search context maintained by the OS.

---

### TRS_VFINDFILE
**Format:** `(vnod) vnodeFindFile(vnode=0x%x) : result=%d error=%d`
**Level:** varies (0 for errors, 1 for transitions, 6 for normal)

Emitted throughout directory enumeration (`FindFirstFile`/`FindNextFile`).

| Result | Meaning |
|---|---|
| 0 | FindFirstFile/FindNextFile failed. Logs the Windows error. |
| 1 | A directory entry was successfully found. |
| 2 | End of directory (no more entries). |
| NFS3ERR_BAD_COOKIE | The directory enumeration cookie is stale or invalid. |

---

### TRS_FINDFILE2
**Format:** `(vnod) findfile vnode=0x%x vnode->lastcookie=0x%x lastcookie=0x%x`
**Level:** 6

Emitted when a directory enumeration starts or restarts. Logs the vnode and the stored vs. requested cookie values to detect whether the directory scan needs to restart from the beginning.

---

### TRC_GETSD
**Format:** `(sec) Calling VnodeGetSD stage=%d rc=0x%x`
**Level:** 1

Emitted at multiple stages during security descriptor retrieval for a file node:

| Stage | Meaning |
|---|---|
| 0 | Before calling VnodeGetSD (usersrv_server.c). |
| 1 | Entry of VnodeGetSD / after usersrv_server.c call. |
| 2 | After namespace lookup for the fhnode. |
| 3 | Before calling GetNamedSecurityInfo. |
| 4 | After GetNamedSecurityInfo. |
| 6 | After final processing. |

---

### TRS_WRITEZERO
**Format:** `Set Zero Data: vnode=0x%x start=(0x%x,0x%x) end=(0x%x,0x%x)`
**Level:** 6

Emitted in `VnodeOpsSetZero()` when writing zeros to a file range via `FSCTL_SET_ZERO_DATA`. Logs the vnode and the 64-bit start and end offsets of the zeroed range.
