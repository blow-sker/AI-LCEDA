"""Author the 555 breather schematic design and resolve explicit pin stubs.

The SDK's build.js only resolves library geometry and validates; placement and
stub-routing policy below are explicit and deterministic.
"""

from __future__ import annotations

import copy
import json
import subprocess
from pathlib import Path


ROOT = Path(__file__).resolve().parents[1]
SDK = Path.home() / ".codex" / "skills" / "easyeda-eprj3"
BUILD = SDK / "scripts" / "build.js"
OUTPUT = ROOT / "designs" / "555_breather.design.json"
PROBE = ROOT / "tmp" / "555-breather-geometry.json"
PROBE_DIR = ROOT / "tmp" / "555-breather-probe-project"
POWER_KINDS = {
    "VBUS_5V": "up",
    "BAT_PLUS": "up",
    "VCC_SW": "up",
    "GND": "down",
}


def part_res(ref: str, value: str, net1: str, net2: str) -> dict:
    return {
        "id": ref,
        "symbol": "RES",
        "footprint": "R0603",
        "value": value,
        "pins": {"1": net1, "2": net2},
    }


def part_cap(ref: str, value: str, net1: str, net2: str) -> dict:
    return {
        "id": ref,
        "symbol": "CAP",
        "footprint": "C0603",
        "value": value,
        "pins": {"1": net1, "2": net2},
    }


def part_led(ref: str, value: str, anode: str, cathode: str) -> dict:
    return {
        "id": ref,
        "symbol": "LED",
        "footprint": "LED0603",
        "value": value,
        "polarity": {"1": "+", "2": "-"},
        "pins": {"1": anode, "2": cathode},
    }


def base_design() -> dict:
    parts = [
        {
            "id": "J1",
            "symbol": {
                "name": "USB_C_PWR",
                "designator": "J",
                "pitch": 30,
                "pins": [
                    "A4B9:VBUS",
                    "B4A9:VBUS",
                    "A1B12:GND",
                    "B1A12:GND",
                    "A5:CC1",
                    "B5:CC2",
                ],
            },
            "footprint": {
                "name": "USB-C_SMD-TYPE-C-31-M-12_PWR",
                "designator": "J",
                "pads": [
                    ["A4B9", -94.5, -97.4, 23.6, 51.2],
                    ["A1B12", -126, -97.4, 23.6, 51.2],
                    ["A5", -49.2, -97.4, 11.8, 51.2],
                    ["B5", 68.9, -97.4, 11.8, 51.2],
                    ["B4A9", 94.5, -97.4, 23.6, 51.2],
                    ["B1A12", 126, -97.4, 23.6, 51.2],
                ],
                "outline": [-194, -123, 194, 123],
            },
            "name": "USB_C",
            "value": "USB-C 16P",
            "pins": {
                "A4B9": "VBUS_5V",
                "B4A9": "VBUS_5V",
                "A1B12": "GND",
                "B1A12": "GND",
                "A5": "CC1",
                "B5": "CC2",
            },
        },
        part_res("R1", "5.1k", "CC1", "GND"),
        part_res("R2", "5.1k", "CC2", "GND"),
        {
            "id": "U1",
            "ic": "TP4056",
            "value": "TP4056",
            "autoNC": True,
            "pins": {
                "1": "GND",
                "2": "PROG",
                "3": "GND",
                "4": "VBUS_5V",
                "5": "BAT_PLUS",
                "6": "STDBY_N",
                "7": "CHRG_N",
                "8": "VBUS_5V",
                "9": "NC",
            },
        },
        part_res("R3", "2.4k", "PROG", "GND"),
        part_cap("C1", "10uF", "VBUS_5V", "GND"),
        part_cap("C2", "10uF", "BAT_PLUS", "GND"),
        part_led("D1", "RED", "CHRG_LED_A", "CHRG_N"),
        part_res("R4", "1k", "VBUS_5V", "CHRG_LED_A"),
        part_led("D2", "GREEN", "STDBY_LED_A", "STDBY_N"),
        part_res("R5", "1k", "VBUS_5V", "STDBY_LED_A"),
        {
            "id": "J2",
            "symbol": {
                "name": "HDR_2P_BAT",
                "designator": "J",
                "pitch": 30,
                "pins": ["1:BAT+", "2:GND"],
            },
            "footprint": {
                "name": "JST_PH_2P",
                "designator": "J",
                "pads": [[1, -50, 0, 60, 60], [2, 50, 0, 60, 60]],
                "outline": [-90, -50, 90, 50],
            },
            "name": "BATTERY",
            "value": "1S Li-ion",
            "polarity": {"1": "+", "2": "-"},
            "pins": {"1": "BAT_PLUS", "2": "GND"},
        },
        {
            "id": "SW1",
            "symbol": {
                "name": "SW_SPST",
                "designator": "SW",
                "pitch": 30,
                "pins": ["1:BAT+", "2:VCC_SW"],
            },
            "footprint": {
                "name": "SW_SPST_SMD",
                "designator": "SW",
                "pads": [[1, -65, 0, 65, 45], [2, 65, 0, 65, 45]],
                "outline": [-105, -45, 105, 45],
            },
            "name": "POWER",
            "value": "SPST",
            "pins": {"1": "BAT_PLUS", "2": "VCC_SW"},
        },
        {
            "id": "U2",
            "ic": "TLC555",
            "value": "TLC555",
            "autoNC": True,
            "pins": {
                "1": "GND",
                "2": "TIMING_C",
                "3": "PWM_OUT",
                "4": "VCC_SW",
                "5": "CONTROL_REF",
                "6": "TIMING_C",
                "7": "DISCHARGE",
                "8": "VCC_SW",
            },
        },
        part_res("R6", "10k", "VCC_SW", "DISCHARGE"),
        part_res("R7", "100k", "DISCHARGE", "TIMING_C"),
        part_cap("C3", "10uF", "TIMING_C", "GND"),
        part_cap("C4", "10uF", "VCC_SW", "GND"),
        part_cap("C5", "100nF", "VCC_SW", "GND"),
        part_cap("C6", "10nF", "CONTROL_REF", "GND"),
        part_res("R8", "47k", "PWM_OUT", "SMOOTH_RC"),
        {
            "id": "C7",
            "symbol": {
                "name": "ECAP_POL",
                "designator": "C",
                "pitch": 30,
                "pins": ["1:+", "2:-"],
            },
            "footprint": {
                "name": "ECAP_SMD_6P3",
                "designator": "C",
                "pads": [[1, -70, 0, 90, 110], [2, 70, 0, 90, 110]],
                "outline": [-125, -75, 125, 75],
            },
            "name": "SMOOTH",
            "value": "220uF",
            "polarity": {"1": "+", "2": "-"},
            "pins": {"1": "SMOOTH_RC", "2": "GND"},
        },
        part_res("R9", "10k", "SMOOTH_RC", "DRIVE_BASE"),
        {
            "id": "Q1",
            "ic": "S8050",
            "value": "S8050",
            "autoNC": True,
            "pins": {
                "1": "DRIVE_BASE",
                "2": "GND",
                "3": "DRIVE_COLLECTOR",
            },
        },
        part_led("D3", "WARM_WHITE", "VCC_SW", "LED_K"),
        part_res("R10", "100R", "LED_K", "DRIVE_COLLECTOR"),
    ]

    places = {
        "J1": [180, 920, 0],
        "R1": [410, 1080, 0],
        "R2": [410, 980, 0],
        "U1": [760, 900, 0],
        "R3": [430, 690, 0],
        "C1": [430, 820, 0],
        "C2": [1050, 820, 0],
        "D1": [650, 690, 0],
        "R4": [860, 690, 0],
        "D2": [650, 560, 0],
        "R5": [860, 560, 0],
        "J2": [1050, 1080, 0],
        "SW1": [1280, 950, 0],
        "U2": [1620, 900, 0],
        "R6": [1320, 760, 0],
        "R7": [1320, 650, 0],
        "C3": [1500, 560, 0],
        "C4": [1900, 1080, 0],
        "C5": [2060, 1040, 0],
        "C6": [1940, 720, 0],
        "R8": [2180, 930, 0],
        "C7": [2180, 770, 0],
        "R9": [2380, 830, 0],
        "Q1": [2570, 720, 0],
        "D3": [2420, 1080, 0],
        "R10": [2630, 950, 0],
    }
    pcb_places = {
        "J1": [240, 520, 0],
        "R1": [455, 700, 0],
        "R2": [455, 590, 0],
        "U1": [650, 650, 0],
        "R3": [650, 410, 0],
        "C1": [440, 830, 0],
        "C2": [820, 700, 0],
        "D1": [820, 900, 0],
        "R4": [950, 900, 0],
        "D2": [820, 820, 0],
        "R5": [950, 820, 0],
        "J2": [1450, 530, 0],
        "SW1": [1280, 820, 0],
        "U2": [1050, 610, 0],
        "R6": [960, 430, 0],
        "R7": [1070, 430, 0],
        "C3": [1160, 430, 0],
        "C4": [900, 760, 0],
        "C5": [1050, 800, 0],
        "C6": [1210, 650, 0],
        "R8": [1260, 560, 0],
        "C7": [1370, 380, 0],
        "R9": [1260, 110, 0],
        "Q1": [1400, 120, 0],
        "D3": [1080, 180, 0],
        "R10": [1200, 180, 0],
    }

    return {
        "name": "555_breather",
        "notes": [
            "Type-C charging and protected 1S Li-ion battery",
            "TLC555 astable oscillator, 47k/220uF smoothing, S8050 low-side LED driver",
            "PCB placement is authored here; copper is produced by the JLCEDA client auto-router and stored in the delivered project artifact.",
        ],
        "sheet": {"schematic": "555_Breather", "name": "P1"},
        "board": {"width": 1575, "height": 984, "layers": 2},
        "powers": POWER_KINDS,
        "blocks": [
            {
                "title": "USB-C AND CHARGER",
                "parts": ["J1", "R1", "R2", "U1", "R3", "C1", "C2", "D1", "R4", "D2", "R5"],
            },
            {
                "title": "BATTERY AND POWER SWITCH",
                "parts": ["J2", "SW1", "C4", "C5"],
            },
            {
                "title": "TLC555 OSCILLATOR",
                "parts": ["U2", "R6", "R7", "C3", "C6"],
            },
            {
                "title": "RC SMOOTHING AND LED DRIVER",
                "parts": ["R8", "C7", "R9", "Q1", "D3", "R10"],
            },
        ],
        "parts": parts,
        "sch": {
            "place": places,
            "wires": [],
            "flags": [],
        },
        "pcb": {
            "place": pcb_places,
            "mode": "placed-only",
            "tracks": [],
            "vias": [],
            "rules": {
                "clearance": 8,
                "trackWidth": 8,
                "edgeClearance": 12,
                "minDrill": 12,
                "minRing": 4,
                "minAngle": 45,
            },
        },
    }


def resolve_geometry(design: dict) -> dict:
    OUTPUT.parent.mkdir(parents=True, exist_ok=True)
    PROBE.parent.mkdir(parents=True, exist_ok=True)
    base_path = ROOT / "tmp" / "555-breather-base.json"
    base_path.write_text(
        json.dumps(design, ensure_ascii=False, indent=2) + "\n",
        encoding="utf-8",
    )
    command = [
        "node",
        str(BUILD),
        "--design",
        str(base_path),
        "--dir",
        str(PROBE_DIR),
        "--geometry",
    ]
    result = subprocess.run(
        command,
        check=False,
        capture_output=True,
        text=True,
        encoding="utf-8",
        errors="replace",
        timeout=120,
    )
    if result.returncode != 0:
        raise RuntimeError(
            f"SDK geometry resolution failed ({result.returncode}):\n"
            f"{result.stdout}\n{result.stderr}"
        )
    start = result.stdout.find("{")
    if start < 0:
        raise RuntimeError("SDK geometry output did not contain JSON")
    geometry = json.loads(result.stdout[start:])
    PROBE.write_text(json.dumps(geometry, ensure_ascii=False, indent=2), encoding="utf-8")
    return geometry


def add_explicit_stubs(design: dict, geometry: dict) -> None:
    wires: list[dict] = []
    flags: list[dict] = []
    pin_counts = 0
    for part in geometry["parts"]:
        placement = design["sch"]["place"][part["ref"]]
        for pin in part.get("pins", []):
            net = pin.get("net")
            if not net or net == "NC":
                continue
            point = pin.get("sheetAt")
            if not point:
                raise RuntimeError(
                    f"geometry for {part['ref']} pin {pin['num']} has no sheetAt"
                )
            dx = point[0] - placement[0]
            dy = point[1] - placement[1]
            if abs(dx) >= abs(dy):
                delta = (40 if dx >= 0 else -40, 0)
            else:
                delta = (0, 40 if dy >= 0 else -40)
            outer = [point[0] + delta[0], point[1] + delta[1]]
            wires.append(
                {
                    "net": net,
                    "points": [point, outer],
                    "label": True,
                }
            )
            if net in POWER_KINDS:
                flags.append(
                    {
                        "net": net,
                        "at": outer,
                        "kind": POWER_KINDS[net],
                    }
                )
            pin_counts += 1
    design["sch"]["wires"] = wires
    design["sch"]["flags"] = flags
    print(f"Resolved {pin_counts} connected pins into explicit labelled stubs")


def main() -> None:
    design = base_design()
    geometry = resolve_geometry(design)
    add_explicit_stubs(design, geometry)
    OUTPUT.write_text(
        json.dumps(design, ensure_ascii=False, indent=2) + "\n",
        encoding="utf-8",
    )
    print(f"Wrote {OUTPUT}")


if __name__ == "__main__":
    main()
