from __future__ import annotations

from fuseki_client import FusekiClient


def test_seeds_graph_uri() -> None:
    assert (
        FusekiClient.seeds_graph_uri("eng-abc")
        == "urn:ots:engagement:eng-abc:seeds"
    )


def test_stream_graph_uri_unchanged() -> None:
    client = FusekiClient()
    assert client.graph_uri("eng-abc", "o2c") == "urn:ots:engagement:eng-abc:stream:o2c"


def test_classes_from_bindings_includes_equivalent_seeds() -> None:
    result = {
        "results": {
            "bindings": [
                {
                    "class": {"value": "http://ots.local/o2c/Order"},
                    "label": {"value": "Order"},
                    "equiv": {"value": "https://schema.org/Order"},
                },
                {
                    "class": {"value": "http://ots.local/o2c/Order"},
                    "label": {"value": "Order"},
                    "equiv": {"value": "https://schema.org/Order"},
                },
            ]
        }
    }
    classes = FusekiClient._classes_from_bindings(result)
    assert len(classes) == 1
    assert classes[0]["equivalentSeeds"] == ["https://schema.org/Order"]
