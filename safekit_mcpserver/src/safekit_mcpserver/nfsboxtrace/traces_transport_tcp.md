# Trace Events Documentation: transport_tcp.c

This file implements TCP-based RPC transport for the nfsbox middleware. It manages
TCP socket lifecycle (connect, disconnect, reconnect), RPC record framing,
sending requests/replies, and receiving RPC messages from both clients and servers.

## Trace Events

### TRT_SOCKSTATE
**Format:** `(soct) sock=0x%x state=%d -> %d`
**Level:** 2

Emitted on every socket state transition. Logs the socket pointer, old state, and new state.

| Location | New State | Context |
|---|---|---|
| `new_socket()` | OPEN | Socket successfully created and configured. |
| `close_socket()` (OPEN) | CLOSED | Socket handle is being closed. |
| `sockClose()` (REPLY type) | WAIT | A reply-type socket is closed and enters WAIT state for reconnection. |
| `sockTerminate()` | TERM | Socket permanently terminated, no further operations. |
| `init_call_socket()` | CONN | A call socket accepted a new NFS client connection. |
| `init_reply_socket()` | varies | A reply socket initialized (may start in WAIT depending on nfsbox state). |
| `sockRpcReplyInputMsg()` | CONN | Reply socket successfully connected to server. |
| `services.c` reply thread end | ENDED | Reply socket thread is exiting. |

---

### TRT_SOCKDISCONNECT
**Format:** `(soct) sock=0x%x disconnected`
**Level:** 6

Emitted in `close_socket()` when a CONNECTED socket is being disconnected. SSL context is closed, the socket is shut down. This happens during state transitions (e.g., going from replicated to alone mode).

---

### TRT_SOCKCONNECT
**Format:** `(soct) sock=0x%x connected`
**Level:** 1

Emitted when a socket successfully completes TCP connection establishment.

---

### TRT_SOCKWAIT / TRT_SOCKWAITEND
**Format:** `(soct) sock=0x%x state=%d waiting` / `(soct) sock=0x%x state=%d wait end`
**Level:** 3

Emitted in pairs when a thread is waiting for a socket to transition from a non-ready state (CLOSED, OPEN, WAIT) to a usable state (CONN). The "waiting" trace is logged before the wait, and "wait end" after the condition is satisfied or the wait times out.

| Location | Context |
|---|---|
| `socksend_serv()` | Waiting for the server socket to become connected before sending a replicated request. |
| `sockAcceptConn()` | After a bind failure, waiting for the socket to be reset by dynamic configuration. |
| `sockRpcReplyInputMsg()` | Reply socket thread waiting for the socket to leave WAIT state (pending reconnection). |

---

### TRN_PAD
**Format:** `socksend_writev: padlen=%d`
**Level:** (short trace)

Emitted in `socksend_writev()` on Unix when RPC record data requires padding to align to a 4-byte boundary. Logs the number of padding bytes added.

---

### TSENDVRES
**Format:** `socksend_writev: type=0x%x sent=%d errno=%d`
**Level:** 6

Emitted in `socksend_writev()` on Unix after each `writev()` system call. Logs the socket type, bytes sent, and errno. Helps diagnose network send failures.

---

### TRACE_INET4_ADDR
**Format:** `in4_addr=0x%x port=%d`
**Level:** 6

Emitted in `socksend_writev()` after a send error to log the destination IPv4 address and port of the failed socket. Also used in `mount_sfclnt.c` to log the source address of mount requests.

---

### TRACE_INET6_ADDR
**Format:** `in6_addr=0x%x%x%x%x scope_id=%d port=%d`
**Level:** 6

Same as TRACE_INET4_ADDR but for IPv6 addresses. Logs the full 128-bit address as four 32-bit words, the scope ID, and the port.

---

### TRT_SOCKSNDCLNTB
**Format:** `(soct) [begin C<-] req=0x%x xid=0x%x`
**Level:** 6

Emitted in `socksend_clnt()` at the start of sending an RPC reply to an NFS client. Logs the request and XID. Also emitted in `socksend_error()` when sending an RPC error reply.

---

### TRT_SOCKSNDCLNTE
**Format:** `(soct)C<- [end] req=0x%x xid=0x%x res=0x%x`
**Level:** 6 (or 3 for errors)

Emitted at the end of sending a reply to an NFS client.

| Result | Meaning |
|---|---|
| Positive value | Success — bytes sent. |
| -2 | Socket not in CONN state, send skipped. |
| Negative | Network error during send. |

---

### TRT_SOCKSNDSERVB
**Format:** `(soct) [begin S<-] req=0x%x xid=0x%x`
**Level:** 6

Emitted in `socksend_serv()` at the start of sending an NFS request to a server (local or remote). Logs the request and XID.

---

### TRT_SOCKSNDSERVE
**Format:** `(soct)S<- [end] req=0x%x xid=0x%x res=0x%x`
**Level:** 6 (or 3 for errors)

Emitted at the end of sending a request to a server. Result codes follow the same convention as TRT_SOCKSNDCLNTE.

---

### TRT_SOCKEVENTER
**Format:** `(debug) Enter tcpreceive`
**Level:** 6

Emitted at the entry of `tcpreceive()`, the function that reads a complete TCP RPC record. Marks the start of a receive operation.

---

### TRT_TCPRECVHDR
**Format:** `Record header: 0x%x`
**Level:** 6

Emitted in `tcpreceive()` after reading the 4-byte TCP RPC record header. The value contains the EOR (End-of-Record) flag in the high bit and the fragment length in the remaining bits.

---

### TRT_TCPRECVREC
**Format:** `Record : size=0x%x`
**Level:** 6

Emitted in `tcpreceive()` after reading the TCP record body. Logs the total bytes received for this RPC fragment.

---

### TRT_SOCKEVEXITR
**Format:** `(debug) tcpreceive lenbuff=%d xid=0x%x`
**Level:** 6

Emitted at the completion of a TCP receive operation. Logs the total buffer length and the XID (first 4 bytes of the received message).

| Location | Context |
|---|---|
| `tcp_getbytes()` (SSL early exit) | SSL read returned data immediately. |
| `tcp_getbytes()` (after recv) | Normal TCP recv completed. |
| `tcpreceive()` (complete) | Full RPC record assembled. |

---

### TRT_TCPRECVERR
**Format:** `Receive (sock=0x%x) : error=%d`
**Level:** 6

Emitted in `tcp_getbytes()` when a TCP receive error occurs. On Unix, logs errno; on Windows, logs the WSA error code. This typically indicates a connection reset or timeout.

---

### TRT_RECVCALL
**Format:** `(soct)N-> call xid=0x%x from sock=0x%x (0x%x)`
**Level:** 6

Emitted in `sockRpcCallInputMsg()` when an incoming NFS call RPC message is received on a TCP socket. Logs the XID (from the first 4 bytes), the socket pointer, and the socket file descriptor.

---

### TRT_RECVREPL
**Format:** `(soct)N-> reply xid=0x%x from sock=0x%x (0x%x)`
**Level:** 6

Emitted in `sockRpcReplyInputMsg()` when an NFS server reply is received. Logs the XID, socket pointer, and socket file descriptor. This reply is then dispatched to `rpc_reply_input()` for processing.
