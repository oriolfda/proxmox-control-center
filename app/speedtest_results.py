"""Parse Ookla JSON progress/result events; bandwidth is bytes per second."""
import json
import math


def number(value):
    if isinstance(value, bool) or not isinstance(value, (int, float)):
        return None
    return value if math.isfinite(value) and value >= 0 else None


def parse_speedtest_line(line):
    try:
        event = json.loads(line)
    except (ValueError, TypeError):
        return {}
    if not isinstance(event, dict):
        return {}
    kind = event.get("type")
    update = {}
    ping = event.get("ping") or {}
    if isinstance(ping, dict):
        for key, source in (("ping_ms", "latency"), ("jitter_ms", "jitter")):
            value = number(ping.get(source))
            if value is not None:
                update[key] = value
    if kind in ("download", "upload"):
        data = event.get(kind) or {}
        if isinstance(data, dict):
            update["phase"] = kind
            bandwidth = number(data.get("bandwidth"))
            progress = number(data.get("progress"))
            if bandwidth is not None:
                update["current_mbps"] = bandwidth * 8 / 1_000_000
            if progress is not None:
                update["progress"] = min(100, round(progress * 100))
    elif kind == "result":
        for direction in ("download", "upload"):
            data = event.get(direction) or {}
            if not isinstance(data, dict):
                continue
            bandwidth = number(data.get("bandwidth"))
            used = number(data.get("bytes"))
            if bandwidth is not None:
                update[direction + "_mbps"] = bandwidth * 8 / 1_000_000
            if used is not None:
                update[direction + "_data_mb"] = used / 1_000_000
        loss = number(event.get("packetLoss"))
        if loss is not None:
            update["packet_loss"] = loss
        result = event.get("result") or {}
        if isinstance(result, dict) and result.get("url"):
            update["result_url"] = result["url"]
        update.update(phase="finishing", progress=100, current_mbps=None)
    server = event.get("server") or {}
    if isinstance(server, dict):
        if server.get("name"):
            update["server"] = server["name"]
        if server.get("id") is not None:
            update["server_id"] = str(server["id"])
    if isinstance(event.get("isp"), str):
        update["isp"] = event["isp"]
    return update
