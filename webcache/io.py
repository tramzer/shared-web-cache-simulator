"""Read the supplied CSV schema; keep input mistakes visible to the user."""

import csv
import math
from datetime import datetime
from pathlib import Path
from typing import Dict, Iterator, List, Tuple

from .models import Request, Resource


def _rows(path: Path, required: Tuple[str, ...]) -> Iterator[Tuple[int, dict]]:
    with Path(path).open(newline="", encoding="utf-8-sig") as source:
        reader = csv.DictReader(source)
        headers = reader.fieldnames or []
        missing = set(required) - set(headers)
        if missing:
            raise ValueError(f"{path}: missing columns: {', '.join(sorted(missing))}")
        if len(headers) != len(set(headers)):
            raise ValueError(f"{path}: duplicate column names")
        for row in reader:
            line = reader.line_num
            if None in row or any(row.get(key) is None for key in headers):
                raise ValueError(f"{path}:{line}: row length does not match header")
            if any(not row[key].strip() for key in required):
                raise ValueError(f"{path}:{line}: a required value is blank")
            yield line, row


def _url(row: dict) -> str:
    # The exact scheme + host + path identifies a resource, across all clients.
    return f"{row['scheme']}://{row['host']}{row['path']}"


def load_resources(path: Path) -> Dict[str, Resource]:
    resources = {}
    required = ("scheme", "host", "path", "size_bytes", "origin_latency_ms")
    for line, row in _rows(path, required):
        url = _url(row)
        if url in resources:
            raise ValueError(f"{path}:{line}: duplicate resource {url}")
        try:
            size = int(row["size_bytes"])
            latency = float(row["origin_latency_ms"])
        except ValueError as error:
            raise ValueError(f"{path}:{line}: invalid size or latency") from error
        if size < 0 or not math.isfinite(latency) or latency < 0:
            raise ValueError(f"{path}:{line}: size and latency must be finite and nonnegative")
        resources[url] = Resource(url, size, latency)
    return resources


def load_requests(path: Path, resources: Dict[str, Resource]) -> List[Request]:
    requests = []
    previous = None
    required = ("timestamp", "client_id", "method", "scheme", "host", "path")
    for line, row in _rows(path, required):
        if row["method"] != "GET":
            raise ValueError(f"{path}:{line}: only GET requests are supported")
        url = _url(row)
        if url not in resources:
            raise ValueError(f"{path}:{line}: resource missing from metadata: {url}")
        try:
            raw_timestamp = row["timestamp"]
            if raw_timestamp.endswith("Z"):
                raw_timestamp = raw_timestamp[:-1] + "+00:00"
            timestamp = datetime.fromisoformat(raw_timestamp)
        except ValueError as error:
            raise ValueError(f"{path}:{line}: invalid ISO 8601 timestamp") from error
        if timestamp.utcoffset() is None:
            raise ValueError(f"{path}:{line}: timestamp must include a timezone")
        if previous is not None and timestamp < previous:
            raise ValueError(f"{path}:{line}: requests must be in chronological order")
        # Equal timestamps retain their original CSV order.
        previous = timestamp
        requests.append(Request(timestamp, row["client_id"], url))
    return requests
