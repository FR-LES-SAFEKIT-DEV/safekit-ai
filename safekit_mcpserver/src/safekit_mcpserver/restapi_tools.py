# Copyright 2026 Eviden
from fastmcp import FastMCP
from fastmcp.exceptions import ToolError
from fastmcp.utilities.types import File
from pathlib import Path
from datetime import datetime
from concurrent.futures import ThreadPoolExecutor
import uuid
import httpx
import os
import logging
from mcp.types import ToolAnnotations

from typing import Literal

logger = logging.getLogger(__name__)
SKAPIKEY = os.getenv("SAFEKIT_APIKEY", "default_api_key")
SKURL = os.getenv("SAFEKIT_URL", "http://localhost:9010")


def register(mcp: FastMCP):

    def _check_response(response, context):
        """Raise ToolError with actionable message on HTTP failure."""
        try:
            response.raise_for_status()
        except httpx.HTTPStatusError as e:
            status = e.response.status_code
            if status == 404:
                hint = f"{context} not found. Use get_safekit_modules to list available modules and node names."
            elif status == 401 or status == 403:
                hint = f"Access denied for {context}. Check SAFEKIT_APIKEY permissions."
            else:
                hint = f"{context} failed (HTTP {status})."
            raise ToolError(hint) from None

    def _fetch_multinode(endpoint_tpl, nodeNames, headers, params=None, sort_key="date"):
        """Fetch an endpoint across multiple nodes, merge and sort results.
        endpoint_tpl: format string with {node} placeholder (e.g. "/api/v1.0/nodes/{node}/modules/mirror/log").
        """
        def fetch_one(node):
            url = f"{SKURL}" + endpoint_tpl.format(node=node)
            resp = httpx.get(url, headers=headers, params=params, timeout=30)
            _check_response(resp, f"Node '{node}'")
            result = []
            for entry in resp.json():
                entry["nodeName"] = node
                result.append(entry)
            return result

        entries = []
        with ThreadPoolExecutor() as pool:
            for result in pool.map(fetch_one, nodeNames):
                entries.extend(result)
        entries.sort(key=lambda e: e.get(sort_key, 0))
        return entries

    def _slice_entries(entries, first_element, element_count):
        """Apply first_element / element_count slicing."""
        if first_element < 0:
            sliced = entries[first_element:]
            if element_count > 0:
                return sliced[:element_count]
            return sliced
        if element_count > 0:
            return entries[first_element:first_element + element_count]
        return entries[first_element:]

    def _parse_datestr(value, name):
        """Parse an ISO 8601 date string to a unix timestamp in microseconds."""
        for fmt in ("%Y-%m-%dT%H:%M:%S", "%Y-%m-%d %H:%M:%S", "%Y-%m-%d"):
            try:
                return int(datetime.strptime(value, fmt).timestamp() * 1_000_000)
            except ValueError:
                continue
        raise ToolError(f"Invalid {name} format: {value!r}. Use ISO 8601 (e.g. '2026-02-27' or '2026-02-27 10:00:00').")

    @mcp.tool(tags={"restapi"},annotations=ToolAnnotations(readOnlyHint=True, openWorldHint=True))
    def get_safekit_level(nodeName:str|None=None) -> dict:
        """ Returns information about the installed safekit package.
         If the nodeName parameter is specified, the information will be retrieved from the specified node. Otherwise, the information will be retrieved from the current node.
         The returned json object contains the following fields:
         hostname: the hostname of the machine on which safekit is installed.
         license: the license type of the installed safekit package (expiration, name, targethost, targetos, type. See safekit documentation.)
         os: the operating system of the machine on which safekit is installed.
         safeKit: the version of the installed safekit package.
         """

        url = f"{SKURL}/api/v1.0/nodes/{nodeName}/level" if nodeName else f"{SKURL}/api/v1.0/level"
        headers = {
            "Authentication": f"Bearer {SKAPIKEY}",
            "Accept": "application/json",
        }

        response = httpx.get(url, headers=headers, timeout=30)
        _check_response(response, f"Node '{nodeName or SKURL}'")
        return response.json()

    @mcp.tool(tags={"restapi"},annotations=ToolAnnotations(readOnlyHint=True, openWorldHint=True))
    def get_safekit_modules(nodeName:str|None=None) -> list[dict]:
        """ Returns the list of all module instances across the cluster as seen by the queried node.
        If the nodeName parameter is specified, the list reflects that node's view of the cluster. Otherwise, it reflects the current node's view.
        When comparing results from different nodes:
        - nodeId inversion is NORMAL (each node numbers itself as 1).
        - Flag as anomaly ONLY: different nodeConfig.sign across nodes, or for the same moduleName: different moduleId or different moduleConfig.active.sign.
        The moduleName field uniquely identifies a module instance and is used as a parameter in other tools.
        The moduleConfig.mode field indicates the module type: "mirror" (high availability with replication) or "farm" (high availability with load balancing). This determines which actions are valid in control_safekit_module.
        SafeKit runs on a cluster of nodes. Node names can be found in node.nodeName for each module instance returned by this tool. These names are used as the "nodeName" parameter in other tools."""
        url = f"{SKURL}/api/v1.0/nodes/{nodeName}/modules" if nodeName else f"{SKURL}/api/v1.0/modules"
        headers = {
            "Authentication": f"Bearer {SKAPIKEY}",
            "Accept": "application/json",
        }

        response = httpx.get(url, headers=headers, params={"_expand": "true"}, timeout=60)
        _check_response(response, f"Modules list on node '{nodeName or SKURL}'")
        return response.json()

    @mcp.tool(tags={"restapi"},annotations=ToolAnnotations(readOnlyHint=True, openWorldHint=True))
    def get_safekit_module_log(moduleName:str, first_element:int = 0, element_count:int = 0, nodeNames:list[str]=[], start_datestr:str = "", end_datestr:str = "") -> list[dict]:
        """ Returns the module log of the safekit module instance named moduleName as a list of json objects, ordered chronologically (oldest first).
        nodeNames: list of node names to query. When multiple nodes are specified, results from all nodes are merged and sorted by date, with a "nodeName" field added to each entry. When empty, queries the current node only.
        first_element: the 0-based index of the first log entry to return (default 0). Negative values count from the end: use first_element=-N to get the last N entries (most recent).
        element_count: maximum number of log entries to return. 0 means all entries from first_element to the end (default 0).
        start_datestr: date/time string in local time (ISO 8601 format, e.g. "2026-02-27", "2026-02-27 10:00:00", "2026-02-27T10:00:00"). When set, only log entries with a date >= start_datestr are returned. Default "" (no filtering). The date is interpreted as local server time.
        end_datestr: date/time string in local time (ISO 8601 format, e.g. "2026-02-27", "2026-02-27 18:00:00", "2026-02-27T18:00:00"). When set, only log entries with a date <= end_datestr are returned. Default "" (no filtering). The date is interpreted as local server time.
        To get the current/recent state, use first_element=-N (e.g. first_element=-10 returns the 10 most recent entries).
        To correlate logs across a cluster, pass all node names discovered via get_safekit_modules (e.g. nodeNames=["Rocky9Test2","Rocky9Test3"]).
        the json object structure is the following:
        {
        "date": 1772183683965978,
        "datestr": "2026-02-27 10:14:43.965978",
        "href": "help.html#LogKey512",
        "level": "E",
        "nodeName": "Rocky9Test2",
        "origin": "config",
        "text": "Local state STOP NotReady\n"
        }
        the date field is the unix filetime in microseconds of the event.
        the datestr field is the human readable date of the event.
        the href field is the link to the help page in the safekit documentation describing the event.
        the level field indicates the log severity:
        - C: critical (e.g. error detection)
        - E: event (e.g. local/remote state changes)
        - U: user action (e.g. user-triggered start/stop)
        - S: script execution. The text field contains the userlog filename (e.g. "Script start_prim > userlog_2026-06-17T082408_start_prim.ulog"). Use this filename as the userlogName parameter of get_safekit_module_userlog to retrieve the script output.
        the nodeName field is the name of the node that reported this log entry (only present when querying multiple nodes).
        the origin field is the origin of the event (e.g. config, replication, etc.)
        the text field is the log text of the event.
        Use query_safekit_doc to look up unclear messages in the results.
        """

        headers = {
            "Authentication": f"Bearer {SKAPIKEY}",
            "Accept": "application/json",
        }

        params = {}
        if start_datestr:
            params["start"] = _parse_datestr(start_datestr, "start_datestr")
        if end_datestr:
            params["end"] = _parse_datestr(end_datestr, "end_datestr")

        if not nodeNames:
            url = f"{SKURL}/api/v1.0/modules/{moduleName}/log"
            response = httpx.get(url, headers=headers, params=params, timeout=30)
            _check_response(response, f"Module '{moduleName}' log on node '{SKURL}'")
            entries = response.json()
        else:
            entries = _fetch_multinode(
                f"/api/v1.0/nodes/{{node}}/modules/{moduleName}/log",
                nodeNames, headers, params=params, sort_key="date",
            )

        return _slice_entries(entries, first_element, element_count)

    @mcp.tool(tags={"restapi"},annotations=ToolAnnotations(readOnlyHint=True, openWorldHint=True))
    def get_safekit_module_state_log(moduleName:str, first_element:int = 0, element_count:int = 0, nodeNames:list[str]=[]) -> list[dict]:
        """ Returns the log of the safekit module state changes as a list of json objects, ordered chronologically (oldest first).
        nodeNames: list of node names to query. When multiple nodes are specified, results from all nodes are merged and sorted by timestamp, with a "nodeName" field added to each entry. When empty, queries the current node only.
        first_element: the 0-based index of the first log entry to return (default 0). Negative values count from the end: use first_element=-N to get the last N entries (most recent).
        element_count: maximum number of log entries to return. 0 means all entries from first_element to the end (default 0).
        To get the current/recent state, use first_element=-N (e.g. first_element=-10 returns the 10 most recent state changes).
        To build a cluster timeline, pass all node names discovered via get_safekit_modules (e.g. nodeNames=["Rocky9Test2","Rocky9Test3"]).
        the json object structure is the following:
      {
        "attr": "NotReady",
        "category": "state",
        "date": 1772183662,
        "datestr": "2026-02-27 10:14:22.250681",
        "name": "local",
        "nodeName": "Rocky9Test2",
        "state": "STOP",
        "timestamp": 1772183662250681,
        "type": "SET"
      }
        the datestr field is the human readable local date of the event.
        the attr field is the name of the state attribute that changed (e.g. local state, replication state, etc.)
        the category field is the category of the state change (e.g. state, config).
        the date field is the unix filetime in seconds of the event.
        the name field is the location of the source of the event (local,remote).
        the nodeName field is the name of the node that reported this state change (only present when querying multiple nodes).
        the state field is the state of the module instance.
        the timestamp field is the unix filetime timestamp of the event in microseconds.
        the type field is the type of the event.
        This tool can be called with multiple nodeNames to build a timeline of module state transitions across the cluster.
        Note: timestamps are per-node local clocks. If the timeline seems inconsistent, consider possible NTP synchronization issues between nodes.
        State+attr interpretation:
         - STOP NotReady: stopped (normal idle state).
         - WAIT Transient: starting/stopping normally.
         - WAIT NotReady: BLOCKED (waiting for remote node, checker, or admin decision). NOT normal.
         - ALONE Ready (mirror only): primary without secondary — no failover possible.
         - PRIM Ready (mirror only): primary with synchronized secondary — failover possible.
         - SECOND Ready (mirror only): secondary synchronized — failover possible.
         - SECOND Transient (mirror only): secondary synchronizing data.
         - UP Ready (farm only): stable operational state.
        After reviewing state transitions, use query_safekit_doc to look up unexpected states or blocked conditions.
        """

        headers = {
            "Authentication": f"Bearer {SKAPIKEY}",
            "Accept": "application/json",
        }

        if not nodeNames:
            url = f"{SKURL}/api/v1.0/modules/{moduleName}/statelog"
            response = httpx.get(url, headers=headers, timeout=30)
            _check_response(response, f"Module '{moduleName}' state log on node '{SKURL}'")
            entries = response.json()
        else:
            entries = _fetch_multinode(
                f"/api/v1.0/nodes/{{node}}/modules/{moduleName}/statelog",
                nodeNames, headers, sort_key="timestamp",
            )

        for entry in entries:
            if "timestamp" in entry:
                dt = datetime.fromtimestamp(entry["timestamp"] / 1_000_000)
                entry["datestr"] = dt.strftime("%Y-%m-%d %H:%M:%S.%f")

        return _slice_entries(entries, first_element, element_count)

    @mcp.tool(tags={"restapi"},annotations=ToolAnnotations(readOnlyHint=True, openWorldHint=True))
    def get_safekit_module_userlog(moduleName:str, userlogName:str, nodeName:str|None=None) -> str:
        """ Returns the content of a module script log (userlog) of the safekit module instance named moduleName.
        If the nodeName parameter is specified, the module script log will be retrieved from the specified node. Otherwise, the module script log will be retrieved from the current node.
        The module script log is a file that contains the messages logged by the module instance's user scripts (start_prim,stop_prim, etc).
        Its name follows the pattern: userlog_YYYY_MM_DDThhmmss_<script_name>.ulog
        To discover available userlog names, use get_safekit_module_log and look for entries with level "S" — the text field contains the userlog filename.
        After reading a userlog, use query_safekit_doc to look up error messages or script hooks you don't understand."""
        
        url = f"{SKURL}/api/v1.0/nodes/{nodeName}/modules/{moduleName}/userlog/{userlogName}" if nodeName else f"{SKURL}/api/v1.0/modules/{moduleName}/userlog/{userlogName}"
        headers = {
            "Authentication": f"Bearer {SKAPIKEY}",
            "Accept": "text/plain",
        }

        response = httpx.get(url, headers=headers, timeout=30)
        _check_response(response, f"Userlog '{userlogName}' of module '{moduleName}' on node '{nodeName or SKURL}'")
        return response.text

    @mcp.tool(tags={"restapi"},annotations=ToolAnnotations(readOnlyHint=True, openWorldHint=True))
    def get_safekit_module_snapshot(moduleName:str, nodeName:str|None=None) -> File:
        """ Returns the path of a local ZIP file containing the snapshot of the safekit module instance named moduleName.
        If the nodeName parameter is specified, the snapshot will be retrieved from the specified node. Otherwise, the snapshot will be retrieved from the current node.
        The snapshot is a zip file that contains the configuration files and the user logs of the module instance at a given time.
        After downloading, use get_safekit_snapshot_filenames to list the ZIP contents, then extract_safekit_snapshot_textfile to read configuration or log files, or get_safekit_snapshot_nfsbox_trace to decode binary trace files.
        See safekit documentation for more information about snapshots."""

        url = f"{SKURL}/api/v1.0/nodes/{nodeName}/modules/{moduleName}/snapshot" if nodeName else f"{SKURL}/api/v1.0/modules/{moduleName}/snapshot"
        headers = {
            "Authentication": f"Bearer {SKAPIKEY}",
            "Accept": "application/zip",
        }

        response = httpx.get(url, headers=headers, timeout=120)
        _check_response(response, f"Snapshot of module '{moduleName}' on node '{nodeName or SKURL}'")
        filename = f"snapshot_{nodeName or 'current'}_{moduleName}_{uuid.uuid4().hex}.zip"
        Path(filename).write_bytes(response.content)
        return File(path=filename)  

    @mcp.tool(tags={"restapi"},annotations=ToolAnnotations(destructiveHint=True, openWorldHint=True))
    def control_safekit_module(moduleName:str, action:Literal["start", "stop", "prim", "second"], nodeName:str|None=None) -> dict:
        """ Controls the safekit module instance named moduleName.
        if the nodeName parameter is specified, the module instance will be controlled on the specified node. Otherwise, the module instance will be controlled on the current node.
        If the apikey used has the rights to control the module instance, the module instance will be controlled and the function will return a success message. Otherwise, an error will be raised.
        Action selection:
        - "start": preferred default action for both mirror and farm modules. For mirror modules, SafeKit automatically determines the appropriate role (primary or secondary) based on uptodate replicated data.
        - "stop": stops the module on the target node.
        - "prim": forces the module to start as primary (mirror modules only). Required only on the very first start after module configuration, to designate which node holds the authoritative data. After that, use "start" which auto-determines the role. Use only when explicitly requested by the user.
        - "second": forces the module to start as secondary (mirror modules only). Use only when explicitly requested by the user.
        On success, returns a json object with the following fields:
      "node": the node on which the module instance is started,
      "info": {
        "module": the name of the module instance,
        "user": the user who started the module instance
      },
      "detail": the result of the action,
      "status": the returned code of the action,
      "type": "success"
    }
        """
        
        url = f"{SKURL}/api/v1.0/nodes/{nodeName}/modules/{moduleName}/{action}" if nodeName else f"{SKURL}/api/v1.0/modules/{moduleName}/{action}"
        headers = {
            "Authentication": f"Bearer {SKAPIKEY}",
            "Accept": "application/json",
        }

        response = httpx.post(url, headers=headers, timeout=20)
        _check_response(response, f"Action '{action}' on module '{moduleName}' on node '{nodeName or SKURL}'")
        return response.json()
