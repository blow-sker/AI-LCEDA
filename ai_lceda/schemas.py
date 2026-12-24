"""Validated data contracts shared by planning, EDA execution, and revisions."""

from __future__ import annotations

from typing import Any


class SchemaError(ValueError):
    """Raised when a model-produced hardware design violates the contract."""


def _mapping(value: Any, path: str) -> dict[str, Any]:
    if not isinstance(value, dict):
        raise SchemaError(f"{path} must be an object")
    return value


def _list(value: Any, path: str, *, non_empty: bool = False) -> list[Any]:
    if not isinstance(value, list):
        raise SchemaError(f"{path} must be an array")
    if non_empty and not value:
        raise SchemaError(f"{path} must not be empty")
    return value


def _text(value: Any, path: str) -> str:
    if not isinstance(value, str) or not value.strip():
        raise SchemaError(f"{path} must be a non-empty string")
    return value.strip()


def validate_design_response(
    payload: Any,
    *,
    project_id: str | None = None,
) -> dict[str, Any]:
    """Validate the two top-level artifacts produced by the hardware planner."""

    root = _mapping(payload, "response")
    spec = _mapping(root.get("spec"), "spec")
    plan = _mapping(root.get("build_plan"), "build_plan")

    _text(spec.get("title"), "spec.title")
    _text(spec.get("summary"), "spec.summary")
    _list(spec.get("assumptions"), "spec.assumptions")
    constraints = _list(spec.get("constraints"), "spec.constraints", non_empty=True)
    for index, constraint in enumerate(constraints):
        item = _mapping(constraint, f"spec.constraints[{index}]")
        _text(item.get("id"), f"spec.constraints[{index}].id")
        _text(item.get("type"), f"spec.constraints[{index}].type")
        if "value" not in item:
            raise SchemaError(f"spec.constraints[{index}].value is required")
        if not isinstance(item.get("locked", False), bool):
            raise SchemaError(f"spec.constraints[{index}].locked must be boolean")

    architecture = _mapping(plan.get("architecture"), "build_plan.architecture")
    blocks = _list(
        architecture.get("blocks"),
        "build_plan.architecture.blocks",
        non_empty=True,
    )
    for index, block in enumerate(blocks):
        item = _mapping(block, f"build_plan.architecture.blocks[{index}]")
        _text(item.get("id"), f"build_plan.architecture.blocks[{index}].id")
        _text(item.get("name"), f"build_plan.architecture.blocks[{index}].name")
        _text(item.get("purpose"), f"build_plan.architecture.blocks[{index}].purpose")

    components = _list(
        plan.get("components"),
        "build_plan.components",
        non_empty=True,
    )
    for index, component in enumerate(components):
        item = _mapping(component, f"build_plan.components[{index}]")
        _text(item.get("role"), f"build_plan.components[{index}].role")
        _text(item.get("part_number"), f"build_plan.components[{index}].part_number")
        _text(item.get("package"), f"build_plan.components[{index}].package")
        quantity = item.get("quantity")
        if not isinstance(quantity, int) or isinstance(quantity, bool) or quantity < 1:
            raise SchemaError(
                f"build_plan.components[{index}].quantity must be a positive integer"
            )
        item.setdefault("jlc_part_number", None)
        item.setdefault("alternatives", [])

    _list(plan.get("connections"), "build_plan.connections")
    pcb_constraints = _mapping(plan.get("pcb_constraints"), "build_plan.pcb_constraints")
    layers = pcb_constraints.get("layers")
    if not isinstance(layers, int) or layers not in (1, 2, 4, 6, 8):
        raise SchemaError("build_plan.pcb_constraints.layers must be 1, 2, 4, 6, or 8")
    _list(plan.get("locks"), "build_plan.locks")
    _list(plan.get("verification"), "build_plan.verification", non_empty=True)
    _list(plan.get("actions"), "build_plan.actions", non_empty=True)

    normalized = {
        "schema_version": 1,
        "project_id": project_id,
        "spec": spec,
        "build_plan": plan,
    }
    metadata = root.get("metadata")
    if isinstance(metadata, dict):
        normalized["metadata"] = metadata
    return normalized


def sample_design_response(project_id: str | None = None) -> dict[str, Any]:
    """Return a compact valid fixture used by tests and local contract checks."""

    return {
        "spec": {
            "title": "555 呼吸灯板",
            "summary": "锂电池供电、Type-C 充电的 555 呼吸灯控制板。",
            "assumptions": ["默认板框不超过 60×40mm"],
            "constraints": [
                {
                    "id": "input-type",
                    "type": "power_input",
                    "value": "Type-C 5V",
                    "locked": True,
                    "source": "requirement",
                }
            ],
        },
        "build_plan": {
            "architecture": {
                "blocks": [
                    {
                        "id": "power",
                        "name": "充电与电池保护",
                        "purpose": "为系统提供受保护的电池供电",
                    },
                    {
                        "id": "oscillator",
                        "name": "555 振荡与 LED",
                        "purpose": "产生呼吸灯驱动波形",
                    },
                ],
                "power_tree": [],
            },
            "components": [
                {
                    "ref_hint": "U1",
                    "role": "锂电池充电管理",
                    "part_number": "TP4056",
                    "package": "ESOP-8",
                    "quantity": 1,
                    "jlc_part_number": None,
                    "alternatives": [],
                    "reason": "常用单节锂电池线性充电器",
                },
                {
                    "ref_hint": "U2",
                    "role": "定时器",
                    "part_number": "TLC555",
                    "package": "SOIC-8",
                    "quantity": 1,
                    "jlc_part_number": None,
                    "alternatives": [],
                    "reason": "用于低功耗呼吸灯振荡",
                },
            ],
            "connections": [
                {
                    "name": "VBAT",
                    "endpoints": ["U1.BAT", "U2.VCC"],
                    "net_class": "power",
                }
            ],
            "pcb_constraints": {
                "layers": 2,
                "board_shape": "rectangle",
                "placement_groups": [],
            },
            "locks": [],
            "verification": ["ERC", "DRC", "DFM"],
            "actions": [
                {
                    "action": "create_project",
                    "description": "创建呼吸灯板工程",
                }
            ],
        },
    }

