"""Every test that needs the full route list goes through here rather than reading app.routes."""

from __future__ import annotations

import inspect

from fastapi.routing import iter_route_contexts


def mounted_routes(app):
    """Includes endpoints behind include_router wrappers, which app.routes alone does not list."""
    return list(iter_route_contexts(app.routes))


def mounted_operations(app) -> set[tuple[str, str]]:
    return {
        (method, route.path)
        for route in mounted_routes(app)
        for method in (getattr(route, "methods", None) or ())
        if method not in ("HEAD", "OPTIONS")
    }


def mounted_paths(app) -> set[str]:
    return {route.path for route in mounted_routes(app) if route.path}


def rate_limit_classes(route) -> set[str]:
    """The endpoint classes of every limit_by_user / limit_by_ip dependency on a route, nested ones included."""
    found: set[str] = set()
    pending = list(route.dependant.dependencies)
    while pending:
        dependency = pending.pop()
        pending.extend(dependency.dependencies)
        call = getattr(dependency, "call", None)
        if call is None:
            continue
        try:
            nonlocals = inspect.getclosurevars(call).nonlocals
        except TypeError:
            continue
        if "endpoint_class" in nonlocals:
            found.add(str(nonlocals["endpoint_class"]))
    return found
