from __future__ import annotations

import unittest

from ai_lceda.knowledge import (
    ReferenceBlockError,
    ReferenceBlockLibrary,
    validate_reference_netlist,
)


class ReferenceBlockTests(unittest.TestCase):
    def setUp(self) -> None:
        self.library = ReferenceBlockLibrary()

    def test_555_breather_block_loads(self) -> None:
        block = self.library.load("555_breather")

        self.assertEqual(block["block"]["id"], "555_breather")
        self.assertEqual(len(block["build_plan"]["components"]), 26)
        self.assertEqual(len(block["build_plan"]["connections"]), 19)

    def test_rejects_pin_assigned_to_two_nets(self) -> None:
        block = self.library.load("555_breather")
        block["build_plan"]["connections"][1]["endpoints"].append("U2.3")

        with self.assertRaisesRegex(ReferenceBlockError, "assigned to both"):
            validate_reference_netlist(block)

    def test_rejects_unknown_component(self) -> None:
        block = self.library.load("555_breather")
        block["build_plan"]["connections"][0]["endpoints"].append("UNKNOWN.1")

        with self.assertRaisesRegex(ReferenceBlockError, "unknown component"):
            validate_reference_netlist(block)


if __name__ == "__main__":
    unittest.main()
