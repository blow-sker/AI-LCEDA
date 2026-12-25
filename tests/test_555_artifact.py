from __future__ import annotations

import json
import unittest
from pathlib import Path


ROOT = Path(__file__).resolve().parents[1]


class BreatherArtifactTests(unittest.TestCase):
    def test_design_has_complete_555_netlist(self) -> None:
        design = json.loads(
            (ROOT / "designs" / "555_breather.design.json").read_text(encoding="utf-8")
        )
        self.assertEqual(len(design["parts"]), 26)
        self.assertEqual(len(design["sch"]["wires"]), 69)
        self.assertEqual(len(design["sch"]["flags"]), 35)
        nets = {wire["net"] for wire in design["sch"]["wires"]}
        self.assertIn("PWM_OUT", nets)
        self.assertIn("DRIVE_BASE", nets)
        self.assertIn("LED_K", nets)

        by_ref = {part["id"]: part for part in design["parts"]}
        self.assertEqual(by_ref["U1"]["pins"]["8"], "VBUS_5V")
        self.assertEqual(by_ref["U2"]["pins"]["4"], "VCC_SW")
        self.assertEqual(by_ref["Q1"]["pins"]["2"], "GND")

    def test_generated_project_and_client_checks(self) -> None:
        project = ROOT / "artifacts" / "555_breather" / "555_breather.eprj3"
        schematic = (
            ROOT
            / "artifacts"
            / "555_breather"
            / "sch"
            / "555_Breather"
            / "P1.esch2"
        )
        report = json.loads(
            (ROOT / "artifacts" / "555_breather-build-report.json").read_text(
                encoding="utf-8"
            )
        )
        pcb = ROOT / "artifacts" / "555_breather" / "pcb" / "PCB1.epcb2"
        pcb_preview = ROOT / "artifacts" / "555_breather-previews" / "pcb.png"
        preview_3d = ROOT / "artifacts" / "555_breather-3d.png"
        client_drc = json.loads(
            (ROOT / "artifacts" / "555_breather-client-drc.json").read_text(
                encoding="utf-8"
            )
        )
        routing = json.loads(
            (ROOT / "artifacts" / "555_breather-routing-summary.json").read_text(
                encoding="utf-8"
            )
        )

        self.assertTrue(project.is_file())
        self.assertTrue(schematic.is_file())
        self.assertTrue(pcb.is_file())
        self.assertGreater(pcb_preview.stat().st_size, 50_000)
        self.assertGreater(preview_3d.stat().st_size, 500_000)
        self.assertTrue(report["schDrc"]["passed"])
        self.assertEqual(report["schDrc"]["total"], 0)
        self.assertEqual(report["erc"]["errors"], [])
        self.assertTrue(report["audit"]["ok"])
        self.assertTrue(report["audit"]["netcheck"]["match"])
        self.assertEqual(client_drc["state"], "passed")
        self.assertEqual(client_drc["totalCount"], 0)
        self.assertEqual(routing["tracks"], 171)
        self.assertEqual(routing["vias"], 9)
        self.assertEqual(routing["client_drc"]["total_violations"], 0)


if __name__ == "__main__":
    unittest.main()
