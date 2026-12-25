"""Versioned, deterministic reference blocks used before model generation."""

from __future__ import annotations

import copy
import json
import re
from pathlib import Path
from typing import Any

from .schemas import validate_design_response


class ReferenceBlockError(ValueError):
    """Raised when a reference block violates netlist invariants."""


def _endpoint(value: str) -> tuple[str, str]:
    if not isinstance(value, str) or "." not in value:
        raise ReferenceBlockError(f"invalid endpoint: {value!r}")
    ref, pin = value.split(".", 1)
    if not ref or not pin:
        raise ReferenceBlockError(f"invalid endpoint: {value!r}")
    return ref, pin


def validate_reference_netlist(design: dict[str, Any]) -> dict[str, Any]:
    plan = design["build_plan"]
    components = plan["components"]
    refs = [str(component.get("ref") or "") for component in components]
    if any(not re.fullmatch(r"[A-Z][A-Z0-9_]*", ref) for ref in refs):
        raise ReferenceBlockError("every reference block component needs an exact ref")
    if len(refs) != len(set(refs)):
        raise ReferenceBlockError("component references must be unique")

    connected: dict[str, set[str]] = {ref: set() for ref in refs}
    used_endpoints: dict[str, str] = {}
    for net in plan.get("connections", []):
        endpoints = net.get("endpoints") or []
        if len(endpoints) < 2:
            raise ReferenceBlockError(
                f"net {net.get('name')!r} must contain at least two endpoints"
            )
        if len(endpoints) != len(set(endpoints)):
            raise ReferenceBlockError(
                f"net {net.get('name')!r} contains duplicate endpoints"
            )
        for endpoint in endpoints:
            ref, pin = _endpoint(endpoint)
            if ref not in connected:
                raise ReferenceBlockError(
                    f"net {net.get('name')!r} references unknown component {ref}"
                )
            if endpoint in used_endpoints:
                raise ReferenceBlockError(
                    f"{endpoint} is assigned to both {used_endpoints[endpoint]} "
                    f"and {net.get('name')}"
                )
            used_endpoints[endpoint] = str(net.get("name"))
            connected[ref].add(pin)

    unconnected = plan.get("unconnected_pins") or []
    for item in unconnected:
        ref = str(item.get("ref") or "")
        pin = str(item.get("pin") or "")
        if ref not in connected:
            raise ReferenceBlockError(f"unconnected pin references unknown component {ref}")
        endpoint = f"{ref}.{pin}"
        if endpoint in used_endpoints:
            raise ReferenceBlockError(f"{endpoint} cannot be both connected and NC")
        used_endpoints[endpoint] = "NC"

    missing = [ref for ref, pins in connected.items() if not pins]
    if missing:
        raise ReferenceBlockError(
            "components missing from netlist/NC list: " + ", ".join(missing)
        )
    if len(used_endpoints) != len(set(used_endpoints)):
        raise ReferenceBlockError("netlist contains conflicting endpoint assignments")
    return design


class ReferenceBlockLibrary:
    def __init__(self, root: Path | None = None) -> None:
        self.root = (root or Path(__file__).with_name("knowledge") / "blocks").resolve()

    def names(self) -> list[str]:
        return sorted(path.stem for path in self.root.glob("*.json"))

    def load(self, name: str) -> dict[str, Any]:
        if not re.fullmatch(r"[a-zA-Z0-9_-]+", name):
            raise ReferenceBlockError("invalid reference block name")
        path = self.root / f"{name}.json"
        if not path.is_file():
            raise ReferenceBlockError(f"reference block not found: {name}")
        block = json.loads(path.read_text(encoding="utf-8"))
        if not isinstance(block, dict):
            raise ReferenceBlockError("reference block must be a JSON object")
        block_id = block.get("block_id")
        version = block.get("version")
        if not isinstance(block_id, str) or not block_id:
            raise ReferenceBlockError("reference block needs block_id")
        if not isinstance(version, str) or not version:
            raise ReferenceBlockError("reference block needs version")
        design = validate_design_response(
            {"spec": block.get("spec"), "build_plan": block.get("build_plan")}
        )
        validate_reference_netlist(design)
        design["block"] = {
            "id": block_id,
            "version": version,
            "description": block.get("description", ""),
        }
        return design

    def instantiate(self, name: str, project_id: str) -> dict[str, Any]:
        block = self.load(name)
        return {
            "schema_version": 1,
            "project_id": project_id,
            "spec": copy.deepcopy(block["spec"]),
            "build_plan": copy.deepcopy(block["build_plan"]),
            "metadata": {
                "provider": "reference-library",
                "block_id": block["block"]["id"],
                "block_version": block["block"]["version"],
                "description": block["block"]["description"],
            },
        }

