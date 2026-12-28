import sys
import tempfile
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "src"))
import main_sta as sta


def run(bench, lib_file):
    pis, pos, gates = sta.parse_bench(bench)
    lib = sta.CellLibrary(sta.parse_liberty(lib_file))
    by_net, adj, indeg = sta.build_graph(pis, pos, gates)
    topo = sta.topological_order(gates, adj, indeg)
    sta.compute_load_caps(pos, gates, by_net, lib)
    arrival, delay = sta.forward_sta(pis, pos, topo, by_net, lib)
    req_pi, slack_po, _ = sta.backward_sta(pis, pos, topo, by_net, arrival, delay)
    path = sta.find_critical_path(pis, pos, by_net, req_pi, slack_po)
    return by_net, delay, slack_po, path


class TestLookup(unittest.TestCase):
    table = [[1.0, 2.0], [3.0, 4.0]]

    def lookup(self, tau, cap):
        return sta.lut_lookup_2d([0.0, 1.0], [0.0, 1.0], self.table, tau, cap)

    def test_bilinear_midpoint(self):
        self.assertAlmostEqual(self.lookup(0.5, 0.5), 2.5)

    def test_clamps_outside_table(self):
        self.assertEqual(self.lookup(-1.0, -1.0), 1.0)
        self.assertEqual(self.lookup(9.0, 9.0), 4.0)


class TestExampleCircuit(unittest.TestCase):
    def setUp(self):
        ex = ROOT / "examples"
        self.gates, self.delay, self.slack_po, self.path = run(ex / "example.bench", ex / "example.lib")

    def test_load_capacitance(self):
        self.assertAlmostEqual(self.gates["n1"].cload_ff, 1.6)
        self.assertAlmostEqual(self.gates["y"].cload_ff, 4.0)

    def test_delay_matches_hand_calculation(self):
        # The synthetic tables are linear: delay = a + 0.2*slew + 0.001*load
        n1 = 0.008 + 0.2 * 0.002 + 0.001 * 1.6
        n1_slew = 0.004 + 0.1 * 0.002 + 0.0015 * 1.6
        y = n1 + 0.010 + 0.2 * n1_slew + 0.001 * 4.0
        self.assertAlmostEqual(self.delay, y)

    def test_slack_and_critical_path(self):
        self.assertAlmostEqual(self.slack_po["y"], 0.1 * self.delay)
        self.assertEqual(self.path, ["INPUT-a", "NAND-n1", "NOR-y", "OUTPUT-y"])


class TestBadNetlist(unittest.TestCase):
    def check(self, text, message):
        with tempfile.TemporaryDirectory() as d:
            bench = Path(d) / "bad.bench"
            bench.write_text(text)
            with self.assertRaisesRegex(ValueError, message):
                run(bench, ROOT / "examples" / "example.lib")

    def test_undriven_net(self):
        self.check("INPUT(a)\nOUTPUT(y)\ny = NAND(a, typo)\n", "Undriven")

    def test_two_drivers(self):
        self.check("INPUT(a)\nOUTPUT(y)\ny = NOT(a)\ny = NOT(a)\n", "more than one driver")


if __name__ == "__main__":
    unittest.main()
