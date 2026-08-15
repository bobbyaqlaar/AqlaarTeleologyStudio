"""Safe Fuseki graph reads that degrade to empty on failure."""

from __future__ import annotations

from typing import Any, Protocol


class _FusekiGraphClient(Protocol):
    def graph_uri(self, engagement_id: str, stream_type: str) -> str: ...

    async def fetch_graph(self, graph_uri: str) -> list[dict[str, Any]]: ...


async def fetch_graph_or_empty(
    fuseki: _FusekiGraphClient,
    engagement_id: str,
    stream_type: str,
) -> list[dict[str, Any]]:
    """Return ontology class dicts, or [] if Fuseki is down / graph missing."""
    try:
        return await fuseki.fetch_graph(
            fuseki.graph_uri(engagement_id, stream_type)
        )
    except Exception:
        return []
