# Trace Events Documentation: services.c

This file manages the socket service infrastructure: the dispatch loop that waits for
socket events via I/O completion ports, and the reply thread lifecycle.

## Trace Events

### TRC_GETCOMPLETION_IN
**Format:** `(wrk) -> GetCompletion`
**Level:** 6

Emitted in the dispatch loop just before calling `GetQueuedCompletionStatus()` on the I/O completion port. The thread is about to block waiting for the next socket event (incoming call, reply, or connection).

---

### TRC_GETCOMPLETION_OUT
**Format:** `(wrk) <- GetCompletion`
**Level:** 6

Emitted immediately after `GetQueuedCompletionStatus()` returns. A socket event has been dequeued and is about to be dispatched.

---

### TRT_SOCKSTATE
**Format:** `(soct) sock=0x%x state=%d -> %d`
**Level:** 2

Emitted when a reply socket thread is ending. The socket state is transitioned to ENDED, indicating no further operations will be performed on this socket. Logs the socket pointer, its previous state, and the ENDED state.
