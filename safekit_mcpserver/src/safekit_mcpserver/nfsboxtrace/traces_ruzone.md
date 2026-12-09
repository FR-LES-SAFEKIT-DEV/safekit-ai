# Trace Events Documentation: ruzone.c

This file implements the replication update zone (ruzone) tracking system for smart
reintegration. It tracks which file zones have been modified during normal operation,
so that after a failover only the modified zones need to be reintegrated rather than
entire files.

## Trace Events

### TRC_RUZONE_CALL_OFFSET64
**Format:** `(ruzone) begin_io_zone type=0x%x size=%d offset=0x%08x:%08x zone=%d nb=%d`
**Level:** 1

Emitted in `write_call_input()` when an I/O operation (write) begins and the offset exceeds 32-bit range. Logs the I/O type, write size, 64-bit offset, the starting zone number, and the number of zones affected. Used to mark zones as "dirty" for future reintegration.

---

### TRC_RUZONE_CALL_OFFSET32
**Format:** `(ruzone) begin_io_zone type=0x%x size=%d offset=0x%08x zone=%d nb=%d`
**Level:** 1

Same as TRC_RUZONE_CALL_OFFSET64 but for offsets within 32-bit range (more compact 5-argument trace).

---

### TRC_RUZONE_REPLY_OFFSET64
**Format:** `(ruzone) end_io_zone type=0x%x size=%d offset=0x%08x:%08x zone=%d nb=%d`
**Level:** 1

Emitted in `write_reply_input()` when a write operation completes successfully and its zone marks are confirmed.

| Location | Context |
|---|---|
| `write_reply_input()` | The local server confirmed the write. Zone marks become permanent. |
| `reicopy_reply_input()` | A reicopy (zone-level reintegration copy) completed. The copied zones are now synchronized. |

---

### TRC_RUZONE_REPLY_OFFSET32
**Format:** `(ruzone) end_io_zone type=0x%x size=%d offset=0x%08x zone=%d nb=%d`
**Level:** 1

Same as TRC_RUZONE_REPLY_OFFSET64 but for 32-bit offsets.

---

### TRC_ZONELIST_CLEAN
**Format:** `(ruzone) clean_list: list=0x%x start_zone=%d (fhnode=0x%x ruzone_list=0x%x reizone_list=0x%x)`
**Level:** 1

Emitted in `clean_zone_list()` when zones are being removed from a zone list starting at a given zone number. Logs the list head pointer, starting zone, and the fhnode's ruzone and reizone list pointers.

---

### TRC_REIZONE_INIT1
**Format:** `(ruzone) -> init_reizone: (fhnode=0x%x ruzone_list=0x%x reizone_list=0x%x)`
**Level:** 1

Emitted at the entry of `init_reizone()` when preparing the reintegration zone list for a file. Logs the fhnode and the current ruzone/reizone list pointers. This is called at the start of a reintegration session for each file that has dirty zones.

---

### TRC_REIZONE_INIT2
**Format:** `(ruzone) ruzone_boundary=0x%x%08x reizone_boundary=0x%x%08x ruzone_valid=%d`
**Level:** 1

Emitted during `init_reizone()` to log the current boundary values and validity state. Boundaries indicate up to which offset the zone data is tracked. Emitted at multiple points:
- At the start of init to show initial state.
- After merge, to show computed state.

---

### TRC_REIZONE_INIT3
**Format:** `(ruzone) <- init_reizone: reizone_list=0x%x reizone_boundary=0x%x%08x nb=%d`
**Level:** 1

Emitted at the completion of `init_reizone()`. Logs the final reizone list head, the reintegration boundary, and the total number of zones queued for reintegration.

---

### TRC_RUZONE_BOUNDARY_EOF / TRC_RUZONE_STATE_VALID
**Level:** 1

Emitted after zone initialization when the ruzone boundary is set to EOF and the state to VALID, indicating that zone-level reintegration can proceed for the next failover.

---

### TRC_REIZONE_BOUNDARY_EOF
**Format:** `(ruzone) reizone_boundary=EOF`
**Level:** 1

Emitted when the reintegration boundary for a file is set to end-of-file, meaning the entire file is considered for zone-level reintegration (all zones beyond EOF are implicitly clean).

---

### TRC_REIZONE_DESC
**Format:** `(ruzone) getreizonedesc: (fhnode=0x%x reizone_list=0x%x nb=%d boundary=0x%x%08x)`
**Level:** 1

Emitted in `getreizonedesc()` when building the zone descriptor to send to the reintegre process. Logs the fhnode, reizone list head, number of zones, and the boundary offset. The descriptor tells reintegre exactly which file zones need to be copied.
