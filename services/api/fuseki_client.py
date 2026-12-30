from __future__ import annotations

import hashlib
import logging
import os
import re
from collections.abc import AsyncIterator, Sequence
from contextlib import asynccontextmanager
from functools import lru_cache
from pathlib import Path
from typing import Any

import httpx
from credentials import required
from endpoints import endpoint_from_env_or
from stream_ids import DEFAULT_INDUSTRY, VALID_STREAMS, is_custom_stream_type

FUSEKI_URL = endpoint_from_env_or("FUSEKI_URL", "services.fuseki.url").rstrip("/")
FUSEKI_DATASET = endpoint_from_env_or("FUSEKI_DATASET", "services.fuseki.dataset")
FUSEKI_USER = required("FUSEKI_USER")
FUSEKI_PASSWORD = required("FUSEKI_PASSWORD")
_REPO_DATA_DIR = Path(__file__).resolve().parents[2] / "data"
BASELINE_DIR = Path(
    os.getenv("OTS_BASELINE_DIR", str(_REPO_DATA_DIR / "baselines"))
).resolve()
THESAURUS_DIR = Path(
    os.getenv("OTS_THESAURUS_DIR", str(_REPO_DATA_DIR / "thesaurus"))
).resolve()


logger = logging.getLogger(__name__)

# The characters SPARQL allows between < and >.
_SAFE_IRI = re.compile(r"https?://[^\x00-\x20<>\"{}|\\^`]+")
_CONCEPT_FRAMEWORK = re.compile(r"/thesaurus/([^/]+)/")
_THESAURUS_CONCEPT = re.compile(r"http://ots\.local/thesaurus/[\w.-]+/[\w.-]+")

# Curated links from another thesaurus's concepts, kept apart from it (PB-126).
ALIGNMENTS = "alignments"
# Every thesaurus file that holds a skos:exactMatch, about 6 KB together.
# test_alignment_seeds.py compares this with the files.
EXACT_MATCH_GRAPHS = (ALIGNMENTS, "dc", "schema")


# Only `create_class` in ontology_router makes these, so the URI says that a
# consultant added the concept. No template uses it (PB-156, tested).
ADDED_CONCEPT_PREFIX = "http://ots.local/ontology/Concept_"

_THESAURUS_GRAPH_PREFIX = "urn:ots:thesaurus:"
# In a thesaurus graph: the SHA-256 of the file it was loaded from (PB-155).
_SOURCE_SHA256 = "http://ots.local/ontology/sourceSha256"


@lru_cache(maxsize=64)
def _sha256(path: Path, _mtime_ns: int, _size: int) -> str:
    """Hashed once per version of the file: a search asks every time."""
    return hashlib.sha256(path.read_bytes()).hexdigest()


class FusekiError(Exception):
    def __init__(self, message: str, status_code: int = 502) -> None:
        super().__init__(message)
        self.status_code = status_code


@asynccontextmanager
async def _fuseki_http(timeout: float) -> AsyncIterator[httpx.AsyncClient]:
    """A client for Fuseki. No answer is 503, which is not a refused change."""
    try:
        async with httpx.AsyncClient(timeout=timeout) as client:
            yield client
    except httpx.HTTPError as error:
        raise FusekiError("The data service did not answer.", 503) from error


def engagement_graph_prefix(engagement_id: str) -> str:
    """Every graph this engagement owns starts with this.

    The trailing colon matters: without it `eng-1` would claim `eng-10`'s
    graphs.
    """
    return f"urn:ots:engagement:{engagement_id}:"


def is_engagement_graph(graph_uri: str, engagement_id: str) -> bool:
    """Whether this named graph belongs to this engagement, by name alone."""
    return graph_uri.startswith(engagement_graph_prefix(engagement_id))


class FusekiClient:
    def __init__(self) -> None:
        self._auth = (FUSEKI_USER, FUSEKI_PASSWORD)
        self._dataset_base = f"{FUSEKI_URL}/{FUSEKI_DATASET}"

    async def ensure_dataset(self) -> None:
        """Create the dataset, stored on Fuseki's volume, when it is not there.

        Fuseki does not say how an existing dataset is stored. That is why PB-155
        gave the stored one a new name instead of reusing `ots`.
        """
        async with _fuseki_http(timeout=30.0) as client:
            response = await client.get(
                f"{FUSEKI_URL}/$/datasets",
                auth=self._auth,
            )
            if response.status_code == 401:
                return
            response.raise_for_status()
            payload = response.json()
            names = {item["ds.name"] for item in payload.get("datasets", [])}
            if f"/{FUSEKI_DATASET}" in names or FUSEKI_DATASET in names:
                return

            create = await client.post(
                f"{FUSEKI_URL}/$/datasets",
                auth=self._auth,
                data={"dbName": FUSEKI_DATASET, "dbType": "tdb2"},
            )
            if create.status_code not in {200, 201, 409}:
                raise FusekiError(
                    f"Failed to create dataset: {create.text}",
                    create.status_code,
                )

    async def ping(self) -> bool:
        try:
            async with httpx.AsyncClient(timeout=5.0) as client:
                response = await client.get(f"{FUSEKI_URL}/$/ping")
                return response.status_code == 200
        except httpx.HTTPError:
            return False

    def graph_uri(self, engagement_id: str, stream_type: str) -> str:
        return f"urn:ots:engagement:{engagement_id}:stream:{stream_type}"

    @staticmethod
    def seeds_graph_uri(engagement_id: str) -> str:
        return f"urn:ots:engagement:{engagement_id}:seeds"

    async def graph_triple_count(self, graph_uri: str) -> int:
        query = f"""
        SELECT (COUNT(?s) AS ?count) WHERE {{
          GRAPH <{graph_uri}> {{
            ?s ?p ?o .
          }}
        }}
        """
        result = await self.query(query)
        bindings = result.get("results", {}).get("bindings", [])
        if not bindings:
            return 0
        return int(bindings[0]["count"]["value"])

    async def filled_graphs(self, graph_uris: Sequence[str]) -> set[str]:
        """Which of these graphs hold anything, in one request."""
        graphs = " ".join(f"<{graph}>" for graph in graph_uris)
        result = await self.query(
            f"SELECT ?g WHERE {{ VALUES ?g {{ {graphs} }} "
            "FILTER EXISTS { GRAPH ?g { ?s ?p ?o } } }"
        )
        return {row["g"]["value"] for row in result["results"]["bindings"]}

    async def clear_graph(self, graph_uri: str) -> None:
        update = f"""
        CLEAR SILENT GRAPH <{graph_uri}>
        """
        await self.update(update)

    async def list_graph_uris(self) -> list[str]:
        """Every named graph in the dataset that holds at least one triple.

        The empty pattern reads the graph index, not every triple (PB-155).
        """
        result = await self.query("SELECT ?g WHERE { GRAPH ?g { } }")
        bindings = result.get("results", {}).get("bindings", [])
        return [
            binding["g"]["value"]
            for binding in bindings
            if binding.get("g", {}).get("value")
        ]

    async def engagement_graph_uris(self, engagement_id: str) -> list[str]:
        """This engagement's named graphs, as the store actually holds them.

        Nothing is interpolated into the query: every graph is listed and the
        prefix match happens here, so an engagement id can never reach SPARQL.
        Catches a graph whose stream row is already gone, and a custom stream
        nobody recorded.
        """
        return [
            uri
            for uri in await self.list_graph_uris()
            if is_engagement_graph(uri, engagement_id)
        ]

    @staticmethod
    def baseline_path(stream_type: str, industry: str = DEFAULT_INDUSTRY) -> Path:
        return BASELINE_DIR / industry / f"{stream_type}.ttl"

    @staticmethod
    def list_baselines() -> dict[str, list[str]]:
        """industry → available stream types, from data/baselines/{industry}/."""
        catalog: dict[str, list[str]] = {}
        if not BASELINE_DIR.exists():
            return catalog
        for child in sorted(BASELINE_DIR.iterdir()):
            if child.is_dir():
                streams = sorted(
                    p.stem for p in child.glob("*.ttl") if p.stem in VALID_STREAMS
                )
                if streams:
                    catalog[child.name] = streams
        return catalog

    async def _put_ttl(self, graph_uri: str, ttl: str, context: str) -> None:
        """Replace the graph in one request: a load that fails leaves it as it was."""
        url = f"{self._dataset_base}/data"
        async with _fuseki_http(timeout=60.0) as client:
            response = await client.put(
                url,
                params={"graph": graph_uri},
                content=ttl,
                headers={"Content-Type": "text/turtle"},
                auth=self._auth,
            )
            if response.status_code not in {200, 201, 204}:
                raise FusekiError(
                    f"Failed to load {context}: {response.text}",
                    response.status_code,
                )

    async def load_baseline(
        self,
        graph_uri: str,
        stream_type: str,
        industry: str = DEFAULT_INDUSTRY,
    ) -> None:
        if stream_type not in VALID_STREAMS:
            raise FusekiError("Invalid stream type", 400)

        ttl_path = self.baseline_path(stream_type, industry)
        if not ttl_path.exists():
            raise FusekiError(f"Baseline TTL not found: {ttl_path}", 404)

        await self._put_ttl(
            graph_uri, ttl_path.read_text(encoding="utf-8"), "baseline graph"
        )

    async def seed_blank_ontology(self, graph_uri: str, stream_type: str) -> None:
        """Seed a minimal blank ontology graph for custom processes (no baseline TTL)."""
        if not is_custom_stream_type(stream_type):
            raise FusekiError("Blank ontology seed is only for custom processes", 400)
        safe = "".join(
            ch if ch.isalnum() or ch in ("_", "-") else "_" for ch in stream_type
        )
        ttl = (
            "@prefix owl: <http://www.w3.org/2002/07/owl#> .\n"
            "@prefix rdfs: <http://www.w3.org/2000/01/rdf-schema#> .\n"
            "@prefix ots: <http://ots.local/ontology/> .\n\n"
            f"ots:CustomRoot_{safe} a owl:Class ;\n"
            '  rdfs:label "Business concept" .\n'
        )
        await self._put_ttl(graph_uri, ttl, "blank custom ontology")

    # --- Thesaurus -----------------------------------------------------

    @staticmethod
    def thesaurus_graph_uri(framework: str) -> str:
        return f"{_THESAURUS_GRAPH_PREFIX}{framework}"

    @staticmethod
    def list_thesauri() -> list[str]:
        if not THESAURUS_DIR.exists():
            return []
        return sorted(p.stem for p in THESAURUS_DIR.glob("*.ttl"))

    async def ensure_thesaurus_loaded(self, framework: str) -> None:
        """Load the thesaurus unless the store holds this version of its file.

        The digest is written in the same request as the content, so it is never
        there without it.
        """
        ttl_path = THESAURUS_DIR / f"{framework}.ttl"
        if not ttl_path.exists():
            raise FusekiError(f"Thesaurus TTL not found: {ttl_path}", 404)
        graph_uri = self.thesaurus_graph_uri(framework)
        stat = ttl_path.stat()
        digest = _sha256(ttl_path, stat.st_mtime_ns, stat.st_size)
        mark = f'<{graph_uri}> <{_SOURCE_SHA256}> "{digest}" .'
        current = await self.query(f"ASK {{ GRAPH <{graph_uri}> {{ {mark} }} }}")
        if current["boolean"]:
            return
        ttl = ttl_path.read_text(encoding="utf-8")
        await self._put_ttl(graph_uri, f"{ttl}\n{mark}\n", "thesaurus graph")

    async def search_thesaurus(
        self,
        framework: str,
        text: str,
        limit: int = 25,
    ) -> list[dict[str, Any]]:
        await self.ensure_thesaurus_loaded(framework)
        graph_uri = self.thesaurus_graph_uri(framework)
        query = f"""
        PREFIX skos: <http://www.w3.org/2004/02/skos/core#>

        SELECT ?concept ?label ?notation ?definition ?broader WHERE {{
          GRAPH <{graph_uri}> {{
            ?concept a skos:Concept ;
                     skos:prefLabel ?label .
            OPTIONAL {{ ?concept skos:notation ?notation }}
            OPTIONAL {{ ?concept skos:definition ?definition }}
            OPTIONAL {{ ?concept skos:broader ?broader }}
            FILTER(REGEX(STR(?label), "{self._escape(text)}", "i"))
          }}
        }}
        ORDER BY STRLEN(STR(?notation)) ?notation
        LIMIT {int(limit)}
        """
        result = await self.query(query)
        concepts: list[dict[str, Any]] = []
        for binding in result.get("results", {}).get("bindings", []):
            concepts.append(
                {
                    "uri": binding["concept"]["value"],
                    "label": binding["label"]["value"],
                    "notation": binding.get("notation", {}).get("value"),
                    "definition": binding.get("definition", {}).get("value"),
                    "broaderUri": binding.get("broader", {}).get("value"),
                }
            )
        return concepts

    async def ancestor_map(
        self, engagement_id: str, concept_uris: list[str]
    ) -> dict[str, set[str]]:
        """For each concept URI, its transitive supertypes in this engagement's
        graphs and the thesauri (rdfs:subClassOf+ for OWL classes, skos:broader+
        for thesaurus concepts). Another client's graphs do not count (PB-155).

        Used by process-model validation so a variable typed by a subclass
        satisfies an input expecting the superclass. Best-effort: returns {} on
        any error, and skips non-http URIs (which cannot be in Fuseki)."""
        uris = [u for u in dict.fromkeys(concept_uris) if u.startswith("http")]
        if not uris:
            return {}
        values = " ".join(f"<{u}>" for u in uris)
        try:
            graphs = " ".join(
                f"<{graph}>"
                for graph in await self.list_graph_uris()
                if is_engagement_graph(graph, engagement_id)
                or graph.startswith(_THESAURUS_GRAPH_PREFIX)
            )
            result = await self.query(
                f"""
                PREFIX rdfs: <http://www.w3.org/2000/01/rdf-schema#>
                PREFIX skos: <http://www.w3.org/2004/02/skos/core#>
                SELECT ?c ?super WHERE {{
                  VALUES ?g {{ {graphs} }}
                  VALUES ?c {{ {values} }}
                  GRAPH ?g {{ ?c (rdfs:subClassOf|skos:broader)+ ?super }}
                }}
                """
            )
        except Exception:  # noqa: BLE001 — Fuseki query failures return empty ancestry
            return {}
        ancestors: dict[str, set[str]] = {}
        for binding in result.get("results", {}).get("bindings", []):
            child = binding["c"]["value"]
            ancestors.setdefault(child, set()).add(binding["super"]["value"])
        return ancestors

    async def set_concept_mapping(
        self,
        graph_uri: str,
        class_uri: str,
        concept_uri: str,
    ) -> None:
        await self._insert_if_class(
            graph_uri, class_uri, f"ots:mapsToConcept {self._iri(concept_uri)}"
        )

    async def remove_concept_mapping(
        self,
        graph_uri: str,
        class_uri: str,
        concept_uri: str,
    ) -> None:
        await self.update(
            f"""
            PREFIX ots: <http://ots.local/ontology/>
            DELETE DATA {{
              GRAPH <{graph_uri}> {{
                {self._iri(class_uri)} ots:mapsToConcept {self._iri(concept_uri)} .
              }}
            }}
            """
        )

    async def set_goal_link(
        self,
        graph_uri: str,
        class_uri: str,
        teleology_row_id: str,
    ) -> None:
        """Assert that an ontology class supports a teleology row (goal)."""
        await self._insert_if_class(
            graph_uri,
            class_uri,
            f'ots:supportsGoal "{self._escape(teleology_row_id)}"',
        )

    async def _insert_if_class(
        self, graph_uri: str, class_uri: str, link: str, *, before: str = ""
    ) -> None:
        """Add a link to a class that is still there; without it, write nothing.

        A link can arrive after its concept was removed (PB-156). ``before`` is
        an update that runs in the same request, so in the same transaction.
        """
        iri = self._iri(class_uri)
        await self.update(
            f"""
            {self._CLASS_PREFIXES}
            {before}
            INSERT {{ GRAPH <{graph_uri}> {{ {iri} {link} . }} }}
            WHERE {{ GRAPH <{graph_uri}> {{ {iri} a owl:Class }} }}
            """
        )

    async def remove_goal_link(
        self,
        graph_uri: str,
        class_uri: str,
        teleology_row_id: str,
    ) -> None:
        await self.update(
            f"""
            PREFIX ots: <http://ots.local/ontology/>
            DELETE DATA {{
              GRAPH <{graph_uri}> {{
                {self._iri(class_uri)} ots:supportsGoal "{self._escape(teleology_row_id)}" .
              }}
            }}
            """
        )

    async def query(self, sparql: str) -> dict[str, Any]:
        async with _fuseki_http(timeout=30.0) as client:
            response = await client.post(
                f"{self._dataset_base}/sparql",
                data={"query": sparql},
                headers={"Accept": "application/sparql-results+json"},
                auth=self._auth,
            )
            if response.status_code != 200:
                raise FusekiError(
                    f"SPARQL query failed: {response.text}", response.status_code
                )
            return response.json()

    async def update(self, update_query: str) -> None:
        async with _fuseki_http(timeout=30.0) as client:
            response = await client.post(
                f"{self._dataset_base}/update",
                data={"update": update_query},
                auth=self._auth,
            )
            if response.status_code not in {200, 204}:
                raise FusekiError(
                    f"SPARQL update failed: {response.text}", response.status_code
                )

    async def fetch_graph(self, graph_uri: str) -> list[dict[str, Any]]:
        query = f"""
        PREFIX ots: <http://ots.local/ontology/>
        PREFIX rdfs: <http://www.w3.org/2000/01/rdf-schema#>
        PREFIX owl: <http://www.w3.org/2002/07/owl#>

        SELECT ?class ?label ?functionUnit ?bpmnElement ?concept ?goalRow ?equiv WHERE {{
          GRAPH <{graph_uri}> {{
            ?class a owl:Class .
            OPTIONAL {{ ?class rdfs:label ?label }}
            OPTIONAL {{ ?class ots:functionUnit ?functionUnit }}
            OPTIONAL {{ ?class ots:linkedBpmnElement ?bpmnElement }}
            OPTIONAL {{ ?class ots:mapsToConcept ?concept }}
            OPTIONAL {{ ?class ots:supportsGoal ?goalRow }}
            OPTIONAL {{ ?class owl:equivalentClass ?equiv }}
          }}
        }}
        ORDER BY ?label
        """
        result = await self.query(query)
        return self._classes_from_bindings(result)

    async def fetch_class(
        self, graph_uri: str, class_uri: str
    ) -> dict[str, Any] | None:
        iri = self._iri(class_uri)
        query = f"""
        PREFIX ots: <http://ots.local/ontology/>
        PREFIX rdfs: <http://www.w3.org/2000/01/rdf-schema#>
        PREFIX owl: <http://www.w3.org/2002/07/owl#>

        SELECT ?class ?label ?functionUnit ?bpmnElement ?concept ?goalRow ?equiv WHERE {{
          GRAPH <{graph_uri}> {{
            BIND({iri} AS ?class)
            ?class a owl:Class .
            OPTIONAL {{ ?class rdfs:label ?label }}
            OPTIONAL {{ ?class ots:functionUnit ?functionUnit }}
            OPTIONAL {{ ?class ots:linkedBpmnElement ?bpmnElement }}
            OPTIONAL {{ ?class ots:mapsToConcept ?concept }}
            OPTIONAL {{ ?class ots:supportsGoal ?goalRow }}
            OPTIONAL {{ ?class owl:equivalentClass ?equiv }}
          }}
        }}
        """
        result = await self.query(query)
        classes = self._classes_from_bindings(result)
        return classes[0] if classes else None

    @staticmethod
    def _classes_from_bindings(result: dict[str, Any]) -> list[dict[str, Any]]:
        class_map: dict[str, dict[str, Any]] = {}

        for binding in result.get("results", {}).get("bindings", []):
            class_uri = binding["class"]["value"]
            if class_uri not in class_map:
                class_map[class_uri] = {
                    "uri": class_uri,
                    "label": binding.get("label", {}).get(
                        "value", class_uri.split("/")[-1]
                    ),
                    "functionUnit": binding.get("functionUnit", {}).get("value"),
                    "linkedBpmnElements": [],
                    "mappedConcepts": [],
                    "supportsGoals": [],
                    "equivalentSeeds": [],
                    "addedByConsultant": class_uri.startswith(ADDED_CONCEPT_PREFIX),
                }

            bpmn = binding.get("bpmnElement", {}).get("value")
            if bpmn and bpmn not in class_map[class_uri]["linkedBpmnElements"]:
                class_map[class_uri]["linkedBpmnElements"].append(bpmn)

            concept = binding.get("concept", {}).get("value")
            if concept and concept not in class_map[class_uri]["mappedConcepts"]:
                class_map[class_uri]["mappedConcepts"].append(concept)

            goal_row = binding.get("goalRow", {}).get("value")
            if goal_row and goal_row not in class_map[class_uri]["supportsGoals"]:
                class_map[class_uri]["supportsGoals"].append(goal_row)

            equiv = binding.get("equiv", {}).get("value")
            if equiv and equiv not in class_map[class_uri]["equivalentSeeds"]:
                class_map[class_uri]["equivalentSeeds"].append(equiv)

        return list(class_map.values())

    async def fetch_edges(self, graph_uri: str) -> list[dict[str, Any]]:
        query = f"""
        PREFIX ots: <http://ots.local/ontology/>
        PREFIX rdfs: <http://www.w3.org/2000/01/rdf-schema#>
        PREFIX owl: <http://www.w3.org/2002/07/owl#>

        SELECT ?source ?target ?predicate WHERE {{
          GRAPH <{graph_uri}> {{
            ?source ?predicate ?target .
            FILTER(
              ?predicate IN (rdfs:subClassOf, ots:precedes) &&
              isIRI(?target)
            )
          }}
        }}
        """
        result = await self.query(query)
        edges: list[dict[str, Any]] = []
        seen: set[str] = set()

        predicate_labels = {
            "http://www.w3.org/2000/01/rdf-schema#subClassOf": "subClassOf",
            "http://ots.local/ontology/precedes": "precedes",
        }

        for binding in result.get("results", {}).get("bindings", []):
            source = binding["source"]["value"]
            target = binding["target"]["value"]
            predicate = binding["predicate"]["value"]
            edge_id = f"{source}|{predicate}|{target}"
            if edge_id in seen:
                continue
            seen.add(edge_id)
            edges.append(
                {
                    "id": edge_id,
                    "source": source,
                    "target": target,
                    "label": predicate_labels.get(predicate, predicate.split("/")[-1]),
                    "edgeType": predicate_labels.get(predicate, "relation"),
                }
            )

        return edges

    async def fetch_ontology(self, graph_uri: str) -> dict[str, Any]:
        classes = await self.fetch_graph(graph_uri)
        edges = await self.fetch_edges(graph_uri)
        return {"classes": classes, "edges": edges}

    async def create_class(
        self,
        graph_uri: str,
        class_uri: str,
        label: str,
        function_unit: str | None,
        name_graphs: Sequence[str],
    ) -> None:
        """Add one class, unless a class in ``name_graphs`` has the name.

        The check is part of the write, so two people cannot both pass it. The
        caller reads the class back to see whether it was written.
        """
        await self.update(
            f"""
            {self._CLASS_PREFIXES}
            INSERT {{ GRAPH <{graph_uri}> {{
              {self._class_triples(class_uri, label, function_unit)}
            }} }}
            WHERE {{ {self._name_is_free(label, name_graphs)} }}
            """
        )

    async def update_class(
        self,
        graph_uri: str,
        class_uri: str,
        label: str,
        function_unit: str | None,
        name_graphs: Sequence[str] = (),
    ) -> None:
        """Replace a class's name and owner; no owner when it is empty.

        ``name_graphs`` works as in ``create_class``; empty means no check.
        """
        iri = self._iri(class_uri)
        await self.update(
            f"""
            {self._CLASS_PREFIXES}
            DELETE {{ GRAPH <{graph_uri}> {{
              {iri} rdfs:label ?label ; ots:functionUnit ?fn .
            }} }}
            INSERT {{ GRAPH <{graph_uri}> {{
              {self._class_triples(class_uri, label, function_unit)}
            }} }}
            WHERE {{
              GRAPH <{graph_uri}> {{
                {iri} a owl:Class .
                OPTIONAL {{ {iri} rdfs:label ?label }}
                OPTIONAL {{ {iri} ots:functionUnit ?fn }}
              }}
              {self._name_is_free(label, name_graphs)}
            }}
            """
        )

    async def class_links(
        self, graph_uri: str, class_uri: str
    ) -> list[tuple[str, str]]:
        """(predicate, other end) of everything that links to or from a class.

        Its type, name and owner are its own; any other triple is a link, so a
        kind of link nobody thought of counts too.
        """
        result = await self.query(
            f"""
            {self._CLASS_PREFIXES}
            SELECT DISTINCT ?link ?end WHERE {{
              {self._links_of(graph_uri, class_uri)}
            }} ORDER BY ?link ?end
            """
        )
        return [
            (row["link"]["value"], row["end"]["value"])
            for row in result["results"]["bindings"]
        ]

    async def remove_class(
        self, graph_uri: str, class_uri: str, dead_ends: Sequence[str]
    ) -> None:
        """Remove a class, unless something links to it.

        The check is part of the write, as in ``create_class``, so the caller
        reads back whether it is gone. A link to one of ``dead_ends`` does not
        count and goes with the class.
        """
        iri = self._iri(class_uri)
        dead = ", ".join(f'"{self._escape(end)}"' for end in dead_ends)
        await self.update(
            f"""
            {self._CLASS_PREFIXES}
            DELETE {{ GRAPH <{graph_uri}> {{ {iri} ?p ?o }} }}
            WHERE {{
              GRAPH <{graph_uri}> {{ {iri} ?p ?o }}
              FILTER NOT EXISTS {{
                {self._links_of(graph_uri, class_uri)}
                FILTER(STR(?end) NOT IN ({dead}))
              }}
            }}
            """
        )

    def _links_of(self, graph_uri: str, class_uri: str) -> str:
        iri = self._iri(class_uri)
        return (
            f"{{ GRAPH <{graph_uri}> {{ {iri} ?link ?end }} "
            f"FILTER(?link NOT IN (rdf:type, rdfs:label, ots:functionUnit)) }} "
            f"UNION {{ GRAPH ?from {{ ?end ?link {iri} }} }}"
        )

    async def name_holder(
        self, label: str, name_graphs: Sequence[str]
    ) -> tuple[str, str] | None:
        """(graph, stored name) of a class that has this name, if there is one."""
        result = await self.query(
            f"""
            {self._CLASS_PREFIXES}
            SELECT ?held ?heldLabel WHERE {{
              {self._has_name(label, name_graphs)}
            }} LIMIT 1
            """
        )
        for row in result["results"]["bindings"]:
            return row["held"]["value"], row["heldLabel"]["value"]
        return None

    _CLASS_PREFIXES = """
            PREFIX rdf: <http://www.w3.org/1999/02/22-rdf-syntax-ns#>
            PREFIX ots: <http://ots.local/ontology/>
            PREFIX rdfs: <http://www.w3.org/2000/01/rdf-schema#>
            PREFIX owl: <http://www.w3.org/2002/07/owl#>"""

    def _class_triples(
        self, class_uri: str, label: str, function_unit: str | None
    ) -> str:
        owner = (
            f' ; ots:functionUnit "{self._escape(function_unit)}"'
            if function_unit
            else ""
        )
        return (
            f"{self._iri(class_uri)} a owl:Class ; "
            f'rdfs:label "{self._escape(label)}"@en{owner} .'
        )

    def _has_name(self, label: str, name_graphs: Sequence[str]) -> str:
        """Matches a class with this name, whatever its case."""
        graphs = " ".join(f"<{graph}>" for graph in name_graphs)
        return (
            f"VALUES ?held {{ {graphs} }} "
            "GRAPH ?held { ?heldClass a owl:Class ; rdfs:label ?heldLabel } "
            f'FILTER(LCASE(STR(?heldLabel)) = LCASE("{self._escape(label)}"))'
        )

    def _name_is_free(self, label: str, name_graphs: Sequence[str]) -> str:
        if not name_graphs:
            return ""
        return f"FILTER NOT EXISTS {{ {self._has_name(label, name_graphs)} }}"

    async def set_link(
        self,
        graph_uri: str,
        class_uri: str,
        bpmn_element_id: str,
    ) -> None:
        """Link a step to this class, taking it from the class that had it."""
        iri = self._iri(class_uri)
        link = f'ots:linkedBpmnElement "{self._escape(bpmn_element_id)}"'
        await self._insert_if_class(
            graph_uri,
            class_uri,
            link,
            before=f"""
            DELETE {{ GRAPH <{graph_uri}> {{ ?class {link} . }} }}
            WHERE {{ GRAPH <{graph_uri}> {{ ?class {link} . {iri} a owl:Class }} }} ;
            """,
        )

    async def step_holders(
        self, graph_uri: str, bpmn_element_id: str
    ) -> dict[str, str]:
        """Name by URI of the classes a step is linked to."""
        result = await self.query(
            f"""
            {self._CLASS_PREFIXES}
            SELECT ?class ?label WHERE {{ GRAPH <{graph_uri}> {{
              ?class ots:linkedBpmnElement "{self._escape(bpmn_element_id)}" .
              OPTIONAL {{ ?class rdfs:label ?label }}
            }} }}
            """
        )
        return {
            row["class"]["value"]: row.get("label", row["class"])["value"]
            for row in result["results"]["bindings"]
        }

    async def remove_class_link(
        self,
        graph_uri: str,
        class_uri: str,
        bpmn_element_id: str,
    ) -> None:
        update = f"""
        PREFIX ots: <http://ots.local/ontology/>

        DELETE DATA {{
          GRAPH <{graph_uri}> {{
            {self._iri(class_uri)} ots:linkedBpmnElement "{self._escape(bpmn_element_id)}" .
          }}
        }}
        """
        await self.update(update)

    def framework_from_concept_uri(self, concept_uri: str) -> str | None:
        """The thesaurus a concept URI names, when we ship that thesaurus.

        Concept URIs are `http://ots.local/thesaurus/<framework>/<local>`, so
        the framework is already in the URI and does not have to be found by
        loading every graph in turn (PB-125). Returns None when the URI names no
        thesaurus we have, so the caller falls back to the scan: the segment is
        checked against `list_thesauri()`, which reads the TTLs on disk, so
        nothing taken from the URI is ever interpolated into a graph name.
        """
        found = _CONCEPT_FRAMEWORK.search(concept_uri)
        if not found:
            return None
        framework = found.group(1)
        return framework if framework in self.list_thesauri() else None

    async def _concept_exact_match_in(
        self, framework: str, concept_uri: str
    ) -> tuple[str | None, str] | None:
        """(match, label) from one thesaurus graph, or None if it is silent.

        `match` is None when the graph declares the concept and links it to
        nothing, which is not the same as not knowing the concept.
        """
        await self.ensure_thesaurus_loaded(framework)
        concept_iri = self._iri(concept_uri)
        graph_uri = self.thesaurus_graph_uri(framework)
        query = f"""
        PREFIX skos: <http://www.w3.org/2004/02/skos/core#>

        SELECT ?match ?label WHERE {{
          GRAPH <{graph_uri}> {{
            {concept_iri} a skos:Concept .
            OPTIONAL {{ {concept_iri} skos:prefLabel ?label }}
            OPTIONAL {{ {concept_iri} skos:exactMatch ?match }}
          }}
        }}
        LIMIT 1
        """
        result = await self.query(query)
        bindings = result.get("results", {}).get("bindings", [])
        if not bindings:
            return None
        binding = bindings[0]
        label = binding.get("label", {}).get(
            "value", concept_uri.rstrip("/").split("/")[-1]
        )
        return binding.get("match", {}).get("value"), label

    async def resolve_concept_exact_match(self, concept_uri: str) -> tuple[str, str]:
        """Return (seed_iri, label) for a thesaurus concept URI.

        The graph the URI names is tried first. Everything else is a fallback
        and is only paid for when that graph does not answer, because loading
        the other sixteen costs 12.9 MB of TTL at up to 60s an upload to answer
        a lookup in one of them (PB-125).

        When the named graph knows the concept but links it to nothing, the
        curated alignments are asked for the seed; the name stays the concept's
        own (PB-126). If they cannot be read this raises: answering with the
        concept itself would promote the wrong seed.
        """
        named = self.framework_from_concept_uri(concept_uri)
        if named is not None:
            found = await self._concept_exact_match_in(named, concept_uri)
            if found is not None:
                match, label = found
                if match is None and named != ALIGNMENTS:
                    aligned = await self._concept_exact_match_in(
                        ALIGNMENTS, concept_uri
                    )
                    match = aligned[0] if aligned else None
                return match or concept_uri, label
        for framework in self.list_thesauri():
            if framework == named:
                continue
            found = await self._concept_exact_match_in(framework, concept_uri)
            if found is not None:
                return found[0] or concept_uri, found[1]
        raise FusekiError(f"Thesaurus concept not found: {concept_uri}", 404)

    async def concepts_with_exact_match(self, concept_uris: list[str]) -> set[str]:
        """Which of these concepts have a curated link to a seed (PB-126).

        Reads only the graphs that hold links, so asking never loads the large
        thesauri.
        """
        uris = [
            uri
            for uri in dict.fromkeys(concept_uris)
            if _THESAURUS_CONCEPT.fullmatch(uri)
        ]
        if not uris:
            return set()
        for framework in EXACT_MATCH_GRAPHS:
            await self.ensure_thesaurus_loaded(framework)
        values = " ".join(f"<{uri}>" for uri in uris)
        graphs = " ".join(
            f"<{self.thesaurus_graph_uri(framework)}>"
            for framework in EXACT_MATCH_GRAPHS
        )
        result = await self.query(
            f"""
            PREFIX skos: <http://www.w3.org/2004/02/skos/core#>
            SELECT DISTINCT ?concept WHERE {{
              VALUES ?concept {{ {values} }}
              VALUES ?g {{ {graphs} }}
              GRAPH ?g {{ ?concept a skos:Concept ; skos:exactMatch ?match }}
            }}
            """
        )
        return {
            binding["concept"]["value"]
            for binding in result.get("results", {}).get("bindings", [])
        }

    async def _set_promotable_concepts(self, classes: list[dict[str, Any]]) -> None:
        """Set `promotableConcepts` on every class; None when it cannot be read."""
        mapped = [uri for item in classes for uri in item.get("mappedConcepts") or []]
        matched: set[str] | None
        try:
            matched = await self.concepts_with_exact_match(mapped)
        except FusekiError as error:
            logger.warning("promotable concepts not read: %s", error)
            matched = None
        for item in classes:
            item["promotableConcepts"] = (
                None
                if matched is None
                else [uri for uri in item.get("mappedConcepts") or [] if uri in matched]
            )

    async def _class_has_concept_mapping(
        self, graph_uri: str, class_uri: str, concept_uri: str
    ) -> bool:
        query = f"""
        PREFIX ots: <http://ots.local/ontology/>
        ASK {{
          GRAPH <{graph_uri}> {{
            {self._iri(class_uri)} ots:mapsToConcept {self._iri(concept_uri)} .
          }}
        }}
        """
        result = await self.query(query)
        return bool(result.get("boolean"))

    async def promote_seed(
        self,
        engagement_id: str,
        stream_type: str,
        class_uri: str,
        concept_uri: str,
    ) -> str:
        """Returns the seed's URI."""
        stream_uri = self.graph_uri(engagement_id, stream_type)
        seeds_uri = self.seeds_graph_uri(engagement_id)
        if not await self._class_has_concept_mapping(
            stream_uri, class_uri, concept_uri
        ):
            raise FusekiError(
                "Map the thesaurus concept before promoting a seed",
                400,
            )
        seed_iri, label = await self.resolve_concept_exact_match(concept_uri)
        await self._insert_if_class(
            stream_uri,
            class_uri,
            f"owl:equivalentClass <{seed_iri}>",
            before=f"""
            INSERT {{ GRAPH <{seeds_uri}> {{
              <{seed_iri}> a owl:Class ; rdfs:label "{self._escape(label)}"@en .
            }} }}
            WHERE {{ GRAPH <{stream_uri}> {{ {self._iri(class_uri)} a owl:Class }} }} ;
            """,
        )
        return seed_iri

    async def demote_seed(
        self,
        engagement_id: str,
        stream_type: str,
        class_uri: str,
        concept_uri: str,
    ) -> str:
        """Returns the seed's URI."""
        stream_uri = self.graph_uri(engagement_id, stream_type)
        seeds_uri = self.seeds_graph_uri(engagement_id)
        seed_iri, _label = await self.resolve_concept_exact_match(concept_uri)
        await self.update(
            f"""
            PREFIX owl: <http://www.w3.org/2002/07/owl#>
            DELETE DATA {{
              GRAPH <{stream_uri}> {{
                {self._iri(class_uri)} owl:equivalentClass <{seed_iri}> .
              }}
            }} ;
            DELETE {{ GRAPH <{seeds_uri}> {{ <{seed_iri}> ?p ?o . }} }}
            WHERE {{
              GRAPH <{seeds_uri}> {{ <{seed_iri}> ?p ?o . }}
              FILTER NOT EXISTS {{
                GRAPH ?g {{ ?c owl:equivalentClass <{seed_iri}> . }}
                FILTER(STRSTARTS(STR(?g), "urn:ots:engagement:{engagement_id}:stream:"))
              }}
            }}
            """
        )
        return seed_iri

    async def enrich_equivalent_seeds(
        self,
        engagement_id: str,
        classes: list[dict[str, Any]],
    ) -> list[dict[str, Any]]:
        """Union owl:equivalentClass with mapped concepts whose exactMatch is in seeds.

        Also records WHICH concept each seed came from, as `promotedConcepts`
        (PB-127). The pairing was already computed here and discarded, and it
        is the only place that can compute it: a client holds concept URIs and
        seed IRIs with no way to relate them. `promotedConcepts` is set on
        every class on every path out of this method, the two early returns
        included — a field that is sometimes absent is a third state, and the
        web side reads absence as "this server does not say".

        And which concepts CAN be promoted, as `promotableConcepts` (PB-126).
        """
        if not classes:
            return classes
        await self._set_promotable_concepts(classes)
        for item in classes:
            # Assigned, not setdefault: the field is DERIVED here on every
            # path, so a value that arrived with the dict must not survive.
            item["promotedConcepts"] = []
        try:
            seeds = await self.fetch_graph(self.seeds_graph_uri(engagement_id))
        except FusekiError:
            return classes
        seed_uris = {item["uri"] for item in seeds}
        if not seed_uris:
            return classes

        concept_cache: dict[str, str] = {}
        for item in classes:
            seeds_list: list[str] = list(item.get("equivalentSeeds") or [])
            promoted: list[str] = []
            for concept_uri in item.get("mappedConcepts") or []:
                if concept_uri not in concept_cache:
                    try:
                        seed_iri, _ = await self.resolve_concept_exact_match(
                            concept_uri
                        )
                        concept_cache[concept_uri] = seed_iri
                    except FusekiError:
                        concept_cache[concept_uri] = ""
                seed_iri = concept_cache[concept_uri]
                if seed_iri and seed_iri in seed_uris and seed_iri not in seeds_list:
                    seeds_list.append(seed_iri)
                # Membership, not append order: two concepts can resolve to one
                # seed, and `seeds_list` de-duplicates seeds. Both concepts are
                # promoted — `demote_seed` undoes either one.
                if seed_iri and seed_iri in seeds_list:
                    promoted.append(concept_uri)
            item["equivalentSeeds"] = seeds_list
            item["promotedConcepts"] = promoted
        return classes

    @staticmethod
    def _iri(value: str) -> str:
        """A URI in brackets. One that could close them early is refused."""
        if not _SAFE_IRI.fullmatch(value):
            raise FusekiError("Invalid URI", 400)
        return f"<{value}>"

    @staticmethod
    def _escape(value: str) -> str:
        return value.replace("\\", "\\\\").replace('"', '\\"')
