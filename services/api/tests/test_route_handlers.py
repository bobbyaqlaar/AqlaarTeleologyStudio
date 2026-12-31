"""PB-141 — every route is bound to its own handler, not to a helper above it.

A decorator binds the next function. A helper inserted between
``@router.post(...)`` and its handler therefore becomes the endpoint: the
import works, both functions still pass when called directly, and every request
answers 422. "Draft with AI" was broken that way for a month.

Reads the routers ``main`` serves. No database, no network.
"""

from __future__ import annotations

import inspect
import re

import pytest
from fastapi import APIRouter
from fastapi.routing import APIRoute
from pydantic import BaseModel


def _wrong_binding(route: APIRoute) -> list[str]:
    """Why ``route`` looks bound to something other than its handler."""
    handler = route.endpoint
    found = []
    if handler.__name__.startswith("_"):
        found.append("private name")
    unread = set(re.findall(r"{(\w+)}", route.path)) - {
        param.name for param in route.dependant.path_params
    }
    if unread:
        found.append(f"path parameters not declared: {sorted(unread)}")
    returns = inspect.signature(handler, eval_str=True).return_annotation
    # Four process-model handlers carry no annotation; there is nothing to hold.
    if returns is not inspect.Signature.empty and route.response_model is not None:
        if returns != route.response_model:
            found.append(f"returns {returns}, serves {route.response_model}")
    return found


def _is_agent_handler(route: APIRoute) -> bool:
    """/draft-teleology is served by draft_teleology."""
    return route.endpoint.__name__ == route.path.rsplit("/", 1)[1].replace("-", "_")


def _served_routes() -> list[APIRoute]:
    import main

    routers = [value for value in vars(main).values() if isinstance(value, APIRouter)]
    routes = [route for router in routers for route in router.routes]
    return [r for r in [*routes, *main.app.routes] if isinstance(r, APIRoute)]


def test_the_sweep_reads_every_operation_the_api_serves() -> None:
    import main

    # `path_format` is the path as OpenAPI writes it: `{id}` for `{id:path}`.
    swept = {
        (verb.lower(), r.path_format) for r in _served_routes() for verb in r.methods
    }
    served = {
        (verb, path)
        for path, operations in main.app.openapi()["paths"].items()
        for verb in operations
    }
    assert swept == served
    assert len(served) >= 91


def test_no_route_is_bound_to_a_helper() -> None:
    wrong = {
        f"{route.path} -> {route.endpoint.__name__}": reasons
        for route in _served_routes()
        if (reasons := _wrong_binding(route))
    }
    assert wrong == {}


def test_every_agent_route_is_bound_to_its_own_handler() -> None:
    import agents_router

    bound = {
        route.path: route.endpoint.__name__ for route in agents_router.router.routes
    }
    assert len(bound) >= 8
    wrong = [r.path for r in agents_router.router.routes if not _is_agent_handler(r)]
    assert wrong == [], bound


# --- the checks themselves can fail ------------------------------------------


class _Reply(BaseModel):
    ok: bool


def _private(item_id: str) -> _Reply: ...
def helper_without_the_id() -> _Reply: ...
def helper_returning_text(item_id: str) -> str: ...
def draft_thing(item_id: str) -> _Reply: ...


@pytest.mark.parametrize(
    ("bound_to", "reason"),
    [
        (_private, "private name"),
        (helper_without_the_id, "path parameters not declared: ['item_id']"),
        (helper_returning_text, "returns <class 'str'>"),
    ],
)
def test_a_planted_helper_is_reported(bound_to, reason: str) -> None:
    router = APIRouter()
    router.post("/{item_id}/draft-thing", response_model=_Reply)(bound_to)
    (route,) = router.routes
    reasons = _wrong_binding(route)
    assert len(reasons) == 1 and reasons[0].startswith(reason), reasons
    assert not _is_agent_handler(route)


def test_the_handler_itself_is_not_reported() -> None:
    router = APIRouter()
    router.post("/{item_id}/draft-thing", response_model=_Reply)(draft_thing)
    (route,) = router.routes
    assert _wrong_binding(route) == []
    assert _is_agent_handler(route)
