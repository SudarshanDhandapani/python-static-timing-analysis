#!/usr/bin/env python3
from __future__ import annotations

import argparse
import math
import random
import re
from collections import deque
from pathlib import Path
from typing import Dict, List, Optional, Tuple



PI_ARRIVAL_NS: float = 0.0
PI_SLEW_PS: float = 2.0
PI_SLEW_NS: float = PI_SLEW_PS / 1000.0  # LUT time unit is ns



class GateNode:
    __slots__ = (
        "out_net",
        "gate_type",
        "input_nets",
        "fanin",
        "fanout",
        # STA fields
        "cload_ff",
        "arrival_out_ns",
        "tau_out_ns",
        "req_out_ns",
        "slack_ns",
        "path_delays_ns",
        "path_slews_ns",
        "max_input_idx",
    )

    def __init__(self, out_net: str, gate_type: str, input_nets: List[str]) -> None:
        self.out_net: str = out_net
        self.gate_type: str = gate_type  
        self.input_nets: List[str] = input_nets  # raw net names (strings)
        self.fanin: List[str] = []   # printable descriptors (INPUT-x / TYPE-net)
        self.fanout: List[str] = []  # printable descriptors (TYPE-net / OUTPUT-x)

       
        self.cload_ff: float = 0.0
        self.arrival_out_ns: float = 0.0
        self.tau_out_ns: float = PI_SLEW_NS
        self.req_out_ns: float = float("inf")
        self.slack_ns: float = float("inf")
        self.path_delays_ns: List[float] = []
        self.path_slews_ns: List[float] = []
        self.max_input_idx: int = 0

    @property
    def desc(self) -> str:
        return f"{self.gate_type}-{self.out_net}"


def _strip_inline_comment(line: str) -> str:
    h = line.find("#")
    if h != -1:
        line = line[:h]
    s = line.find("//")
    if s != -1:
        line = line[:s]
    return line.strip()


def parse_bench(bench_path: Path) -> Tuple[List[str], List[str], List[GateNode]]:
    primary_inputs: List[str] = []
    primary_outputs: List[str] = []
    gates: List[GateNode] = []

    with bench_path.open("r", encoding="utf-8", errors="ignore") as f:
        for raw in f:
            line = _strip_inline_comment(raw.strip())
            if not line:
                continue

            if line.startswith("**") or line.startswith("*"):
                continue

            u = line.upper()
            if u.startswith("INPUT"):
                lpar = line.find("(")
                rpar = line.rfind(")")
                if lpar != -1 and rpar != -1 and rpar > lpar:
                    net = line[lpar + 1:rpar].strip()
                    if net:
                        primary_inputs.append(net)
                continue

            if u.startswith("OUTPUT"):
                lpar = line.find("(")
                rpar = line.rfind(")")
                if lpar != -1 and rpar != -1 and rpar > lpar:
                    net = line[lpar + 1:rpar].strip()
                    if net:
                        primary_outputs.append(net)
                continue

            # gate line: out = TYPE(in1, in2, ...)
            if "=" in line and "(" in line and ")" in line:
                lhs, rhs = line.split("=", 1)
                out_net = lhs.strip()

                rhs = rhs.strip()
                lpar = rhs.find("(")
                rpar = rhs.rfind(")")
                if lpar == -1 or rpar == -1 or rpar <= lpar:
                    continue

                gate_type = rhs[:lpar].strip().upper()
                ins_str = rhs[lpar + 1:rpar]
                input_nets = [tok.strip() for tok in ins_str.split(",") if tok.strip()]

                if out_net and gate_type:
                    gates.append(GateNode(out_net=out_net, gate_type=gate_type, input_nets=input_nets))

    return primary_inputs, primary_outputs, gates


def build_connectivity(
    primary_inputs: List[str],
    primary_outputs: List[str],
    gates: List[GateNode],
) -> None:
    pi_set = set(primary_inputs)
    po_set = set(primary_outputs)

    gate_by_net: Dict[str, GateNode] = {}
    for g in gates:
        gate_by_net[g.out_net] = g

    # fanin printable
    for g in gates:
        inputs_first: List[str] = []
        gates_second: List[str] = []
        others_last: List[str] = []

        for in_net in g.input_nets:
            if in_net in pi_set:
                inputs_first.append(f"INPUT-{in_net}")
            elif in_net in gate_by_net:
                gates_second.append(gate_by_net[in_net].desc)
            else:
                others_last.append(f"WIRE-{in_net}")

        g.fanin = inputs_first + gates_second + others_last

    # fanout printable
    for g in gates:
        g.fanout = []

    for sink in gates:
        sink_desc = sink.desc
        for in_net in sink.input_nets:
            driver = gate_by_net.get(in_net)
            if driver is not None:
                driver.fanout.append(sink_desc)

    for g in gates:
        if g.out_net in po_set:
            g.fanout.append(f"OUTPUT-{g.out_net}")


def write_ckt_details(
    out_path: Path,
    primary_inputs: List[str],
    primary_outputs: List[str],
    gates: List[GateNode],
) -> None:
    type_counts: Dict[str, int] = {}
    type_order: List[str] = []
    for g in gates:
        t = g.gate_type
        if t not in type_counts:
            type_counts[t] = 0
            type_order.append(t)
        type_counts[t] += 1

    with out_path.open("w", encoding="utf-8") as w:
        w.write(f"{len(primary_inputs)} primary inputs\n")
        w.write(f"{len(primary_outputs)} primary outputs\n")

        for t in type_order:
            c = type_counts[t]
            w.write(f"{c} {t} gate" + ("" if c == 1 else "s") + "\n")

        w.write("Fanout...\n")
        for g in gates:
            fo = ", ".join(g.fanout) if g.fanout else "None"
            w.write(f"{g.desc}: {fo}\n")

        w.write("\nFanin...\n")
        for g in gates:
            fi = ", ".join(g.fanin) if g.fanin else "None"
            w.write(f"{g.desc}: {fi}\n")



# Liberty parsing (NLDM LUTs)

class NLDMCell:
    __slots__ = (
        "name",
        "capacitance_ff",
        "delay_idx1_ns", "delay_idx2_ff", "delay_table_ns",
        "slew_idx1_ns", "slew_idx2_ff", "slew_table_ns",
    )

    def __init__(self, name: str) -> None:
        self.name: str = name
        self.capacitance_ff: Optional[float] = None

        self.delay_idx1_ns: List[float] = []
        self.delay_idx2_ff: List[float] = []
        self.delay_table_ns: List[List[float]] = []

        self.slew_idx1_ns: List[float] = []
        self.slew_idx2_ff: List[float] = []
        self.slew_table_ns: List[List[float]] = []


def _find_matching_brace(s: str, open_idx: int) -> int:
    depth = 0
    for i in range(open_idx, len(s)):
        c = s[i]
        if c == "{":
            depth += 1
        elif c == "}":
            depth -= 1
            if depth == 0:
                return i + 1
    raise ValueError("Unmatched '{' in liberty file parsing")


def _extract_named_block(parent: str, keyword: str) -> Optional[str]:
    m = re.search(r"\b" + re.escape(keyword) + r"\b", parent, flags=re.IGNORECASE)
    if not m:
        return None
    brace_start = parent.find("{", m.end())
    if brace_start == -1:
        return None
    brace_end = _find_matching_brace(parent, brace_start)
    return parent[brace_start:brace_end]


def _parse_index_floats(block: str, idx_kw: str) -> List[float]:
    m = re.search(
        r"\b" + re.escape(idx_kw) + r"\s*\(\s*\"([^\"]+)\"\s*\)\s*;",
        block,
        flags=re.IGNORECASE | re.DOTALL,
    )
    if not m:
        return []
    raw = m.group(1)
    out: List[float] = []
    for tok in raw.split(","):
        t = tok.strip()
        if not t:
            continue
        try:
            out.append(float(t))
        except ValueError:
            pass
    return out


def _parse_values_floats(block: str) -> List[List[float]]:
    m = re.search(
        r"\bvalues\s*\(\s*(.*?)\s*\)\s*;",
        block,
        flags=re.IGNORECASE | re.DOTALL,
    )
    if not m:
        return []

    body = m.group(1)
    row_strs = re.findall(r"\"([^\"]+)\"", body, flags=re.DOTALL)

    table: List[List[float]] = []
    for r in row_strs:
        row: List[float] = []
        for tok in r.split(","):
            t = tok.strip()
            if not t:
                continue
            try:
                row.append(float(t))
            except ValueError:
                pass
        if row:
            table.append(row)
    return table


def parse_liberty(lib_path: Path) -> List[NLDMCell]:
    text = lib_path.read_text(encoding="utf-8", errors="ignore")

    cells: List[NLDMCell] = []
    pos = 0
    header_re = re.compile(r"\bcell\s*\(\s*([^)]+?)\s*\)\s*\{", flags=re.IGNORECASE)

    while True:
        m = header_re.search(text, pos)
        if not m:
            break

        cell_name = m.group(1).strip()
        cell = NLDMCell(cell_name)

        brace_start = m.end() - 1
        brace_end = _find_matching_brace(text, brace_start)
        cell_block = text[brace_start:brace_end]

        cap_m = re.search(
            r"\bcapacitance\s*:\s*([0-9eE\+\-\.]+)\s*;",
            cell_block,
            flags=re.IGNORECASE,
        )
        if cap_m:
            try:
                cell.capacitance_ff = float(cap_m.group(1))
            except ValueError:
                cell.capacitance_ff = None

        delay_block = _extract_named_block(cell_block, "cell_delay")
        if delay_block:
            cell.delay_idx1_ns = _parse_index_floats(delay_block, "index_1")
            cell.delay_idx2_ff = _parse_index_floats(delay_block, "index_2")
            cell.delay_table_ns = _parse_values_floats(delay_block)

        slew_block = _extract_named_block(cell_block, "output_slew")
        if slew_block:
            cell.slew_idx1_ns = _parse_index_floats(slew_block, "index_1")
            cell.slew_idx2_ff = _parse_index_floats(slew_block, "index_2")
            cell.slew_table_ns = _parse_values_floats(slew_block)

        cells.append(cell)
        pos = brace_end

    return cells


def write_lut_file(out_path: Path, cells: List[NLDMCell], kind: str) -> None:
    kind_lower = kind.lower()
    if kind_lower not in {"delays", "slews"}:
        raise ValueError("kind must be 'delays' or 'slews'")

    with out_path.open("w", encoding="utf-8") as w:
        for cell in cells:
            if kind_lower == "delays":
                idx1, idx2, table = cell.delay_idx1_ns, cell.delay_idx2_ff, cell.delay_table_ns
            else:
                idx1, idx2, table = cell.slew_idx1_ns, cell.slew_idx2_ff, cell.slew_table_ns

            if not idx1 or not idx2 or not table:
                continue

            w.write(f"cell: {cell.name}\n")
            w.write("input slews: " + ",".join(str(x) for x in idx1) + "\n")
            w.write("load cap: " + ",".join(str(x) for x in idx2) + "\n")
            w.write(f"{kind_lower}: \n")
            for row in table:
                w.write(",".join(str(x) for x in row) + ";\n")



# LUT interpolation 

def _find_bounds(vals: List[float], x: float) -> Tuple[int, int]:
    """
    Return (lo, hi) such that vals[lo] <= x < vals[hi].
    If x is outside the range, clamp: lo==hi at an endpoint.
    Implemented with a simple loop (no bisect).
    """
    if not vals:
        return (0, 0)

    if x <= vals[0]:
        return (0, 0)

    n = len(vals)
    for i in range(1, n):
        if x < vals[i]:
            return (i - 1, i)

    return (n - 1, n - 1)


def lut_lookup_2d(
    idx1: List[float],
    idx2: List[float],
    table: List[List[float]],
    tau_ns: float,
    cap_ff: float,
) -> float:
    
    if not idx1 or not idx2 or not table:
        raise ValueError("Empty LUT indices/table")

    i1, i2 = _find_bounds(idx1, tau_ns)
    j1, j2 = _find_bounds(idx2, cap_ff)

    v11 = table[i1][j1]
    if i1 == i2 and j1 == j2:
        return v11

    # 1D along C
    if i1 == i2 and j1 != j2:
        c1, c2 = idx2[j1], idx2[j2]
        if c2 == c1:
            return v11
        v12 = table[i1][j2]
        return v11 + (v12 - v11) * (cap_ff - c1) / (c2 - c1)

    # 1D along tau
    if j1 == j2 and i1 != i2:
        t1, t2 = idx1[i1], idx1[i2]
        if t2 == t1:
            return v11
        v21 = table[i2][j1]
        return v11 + (v21 - v11) * (tau_ns - t1) / (t2 - t1)

    # True 2D bilinear interpolation (Appendix-3)
    t1, t2 = idx1[i1], idx1[i2]
    c1, c2 = idx2[j1], idx2[j2]
    if (t2 == t1) or (c2 == c1):
        return v11

    v12 = table[i1][j2]
    v21 = table[i2][j1]
    v22 = table[i2][j2]

    num = (
        v11 * (c2 - cap_ff) * (t2 - tau_ns)
        + v12 * (cap_ff - c1) * (t2 - tau_ns)
        + v21 * (c2 - cap_ff) * (tau_ns - t1)
        + v22 * (cap_ff - c1) * (tau_ns - t1)
    )
    den = (c2 - c1) * (t2 - t1)
    return num / den



def _cell_signature(cell_name: str) -> Tuple[str, int]:
    base = cell_name.strip()
    us = base.find("_")
    if us != -1:
        base = base[:us]

    m = re.match(r"^([A-Za-z]+)(\d*)$", base)
    if not m:
        return (cell_name.upper(), 1)

    logic = m.group(1).upper()
    d = m.group(2)
    if d:
        try:
            return (logic, int(d))
        except ValueError:
            return (logic, 1)
    return (logic, 1)


def _normalize_gate_type(gate_type: str) -> str:
    
    gt = gate_type.upper().strip()

    if gt in {"NOT", "INV", "INVERTER"}:
        return "INV"

    if gt in {"BUFF", "BUF", "BUFFER"}:
        return "BUF"

    return gt


class CellLibrary:
    def __init__(self, cells: List[NLDMCell]) -> None:
        self.cells_by_name: Dict[str, NLDMCell] = {}
        self.cells_by_sig: Dict[Tuple[str, int], NLDMCell] = {}
        self.cells_by_logic: Dict[str, List[NLDMCell]] = {}

        for c in cells:
            self.cells_by_name[c.name] = c
            logic, nin = _cell_signature(c.name)

            if logic not in self.cells_by_logic:
                self.cells_by_logic[logic] = []
            self.cells_by_logic[logic].append(c)

            key = (logic, nin)
            if key not in self.cells_by_sig:
                self.cells_by_sig[key] = c

        self.inv_cell: Optional[NLDMCell] = self._pick_inverter()

    def _pick_inverter(self) -> Optional[NLDMCell]:
        inv_list = self.cells_by_logic.get("INV", [])
        if inv_list:
            return inv_list[0]

        for name, c in self.cells_by_name.items():
            if name.upper().startswith("INV"):
                return c

        not_list = self.cells_by_logic.get("NOT", [])
        if not_list:
            return not_list[0]

        return None

    def pick_cell_for_gate(self, gate_type: str, n_inputs: int) -> NLDMCell:
        logic = _normalize_gate_type(gate_type)

        if logic == "INV":
            if self.inv_cell is None:
                raise KeyError("No inverter cell found in liberty file (needed for final-stage load).")
            return self.inv_cell

        # Prefer 2-input cell if it exists (library provides mainly 2-input)
        if (logic, 2) in self.cells_by_sig:
            return self.cells_by_sig[(logic, 2)]
        if (logic, 1) in self.cells_by_sig:
            return self.cells_by_sig[(logic, 1)]

        lst = self.cells_by_logic.get(logic, [])
        if lst:
            return lst[0]

        raise KeyError(f"No liberty cell found for gate type '{gate_type}' (normalized '{logic}').")

    def input_cap_ff_for_gate(self, gate_type: str, n_inputs: int) -> float:
        cell = self.pick_cell_for_gate(gate_type, n_inputs)
        if cell.capacitance_ff is None:
            raise ValueError(f"Cell '{cell.name}' missing capacitance; cannot compute load caps.")
        return float(cell.capacitance_ff)

    def inv_cap_ff(self) -> float:
        if self.inv_cell is None or self.inv_cell.capacitance_ff is None:
            raise ValueError("Inverter capacitance missing; needed for primary-output load assumption.")
        return float(self.inv_cell.capacitance_ff)

    def delay_ns(self, gate_type: str, n_inputs: int, tau_in_ns: float, cload_ff: float) -> float:
        """
        Delay for a path using LUT + (n/2) scaling if n>2.
        """
        cell = self.pick_cell_for_gate(gate_type, n_inputs)
        if not cell.delay_idx1_ns or not cell.delay_idx2_ff or not cell.delay_table_ns:
            raise ValueError(f"Cell '{cell.name}' missing delay LUT data.")
        base = lut_lookup_2d(cell.delay_idx1_ns, cell.delay_idx2_ff, cell.delay_table_ns, tau_in_ns, cload_ff)
        if n_inputs > 2:
            base *= (float(n_inputs) / 2.0)
        return base

    def slew_ns(self, gate_type: str, n_inputs: int, tau_in_ns: float, cload_ff: float) -> float:
        """
        Output slew for a path using LUT + (n/2) scaling if n>2.
        """
        cell = self.pick_cell_for_gate(gate_type, n_inputs)
        if not cell.slew_idx1_ns or not cell.slew_idx2_ff or not cell.slew_table_ns:
            raise ValueError(f"Cell '{cell.name}' missing slew LUT data.")
        base = lut_lookup_2d(cell.slew_idx1_ns, cell.slew_idx2_ff, cell.slew_table_ns, tau_in_ns, cload_ff)
        if n_inputs > 2:
            base *= (float(n_inputs) / 2.0)
        return base


# STA: build dependency graph + topo

def build_graph(
    primary_inputs: List[str],
    primary_outputs: List[str],
    gates: List[GateNode],
) -> Tuple[Dict[str, GateNode], Dict[str, List[GateNode]], Dict[str, int]]:
    """
    Build:
      - gate_by_net: output_net -> GateNode
      - adj: driver_net -> list of sink GateNode (one per edge occurrence)
      - indegree: gate_out_net -> #incoming edges from other gates
    """
    gate_by_net: Dict[str, GateNode] = {}
    for g in gates:
        if g.out_net in gate_by_net or g.out_net in primary_inputs:
            raise ValueError(f"Net '{g.out_net}' has more than one driver.")
        gate_by_net[g.out_net] = g

    # every net that is read must be driven by a primary input or a gate
    driven = set(primary_inputs) | set(gate_by_net)
    used = [n for g in gates for n in g.input_nets] + list(primary_outputs)
    undriven = sorted(set(used) - driven)
    if undriven:
        raise ValueError(f"Undriven net(s) in netlist: {', '.join(undriven[:5])}")

    adj: Dict[str, List[GateNode]] = {}
    indeg: Dict[str, int] = {g.out_net: 0 for g in gates}

    for sink in gates:
        for in_net in sink.input_nets:
            driver = gate_by_net.get(in_net)
            if driver is None:
                continue
            if driver.out_net not in adj:
                adj[driver.out_net] = []
            adj[driver.out_net].append(sink)
            indeg[sink.out_net] += 1

    for g in gates:
        if g.out_net not in adj:
            adj[g.out_net] = []

    return gate_by_net, adj, indeg


def topological_order(gates: List[GateNode], adj: Dict[str, List[GateNode]], indeg: Dict[str, int]) -> List[GateNode]:
    """
    Manual Kahn topological sort.
    """
    q = deque()
    for g in gates:
        if indeg.get(g.out_net, 0) == 0:
            q.append(g)

    topo: List[GateNode] = []
    while q:
        cur = q.popleft()
        topo.append(cur)
        for sink in adj.get(cur.out_net, []):
            indeg[sink.out_net] -= 1
            if indeg[sink.out_net] == 0:
                q.append(sink)

    if len(topo) != len(gates):
        raise ValueError("Topo sort failed (cycle or malformed netlist).")

    return topo



# STA computations

def compute_load_caps(
    primary_outputs: List[str],
    gates: List[GateNode],
    gate_by_net: Dict[str, GateNode],
    lib: CellLibrary,
) -> None:
    
    for g in gates:
        g.cload_ff = 0.0

    # Track whether a gate actually drives any OTHER gate (gate fanout)
    has_gate_fanout: Dict[str, bool] = {g.out_net: False for g in gates}

    # Sum fanout gate input caps (one per edge)
    for sink in gates:
        cap_in_ff = lib.input_cap_ff_for_gate(sink.gate_type, len(sink.input_nets))
        for in_net in sink.input_nets:
            driver = gate_by_net.get(in_net)
            if driver is not None:
                driver.cload_ff += cap_in_ff
                has_gate_fanout[driver.out_net] = True

    # Add PO load = 4 * Cinv ONLY for final-stage gates (no gate fanout)
    po_set = set(primary_outputs)
    extra = 4.0 * lib.inv_cap_ff()
    for g in gates:
        if g.out_net in po_set and (not has_gate_fanout.get(g.out_net, False)):
            g.cload_ff += extra


def forward_sta(
    primary_inputs: List[str],
    primary_outputs: List[str],
    topo: List[GateNode],
    gate_by_net: Dict[str, GateNode],
    lib: CellLibrary,
) -> Tuple[Dict[str, float], float]:
    """
    Forward traversal (Fig-1):
      - PI arrival = 0, PI slew = 2ps
      - For each gate input path i:
          d_i = LUT_delay(tau_i, C_L) 
          tau_d_i = LUT_slew(tau_i, C_L) 
      - Gate output arrival:
          a_out = max_i (a_i + d_i)
      - Gate output slew:
          tau_out = tau_d_(argmax_i (a_i + d_i))
      - Circuit delay = max arrival at primary outputs
    """
    pi_set = set(primary_inputs)

    for g in topo:
        n_in = len(g.input_nets)
        g.path_delays_ns = []
        g.path_slews_ns = []

        best_arr = -1.0
        best_idx = 0
        best_tau = PI_SLEW_NS

        for i, in_net in enumerate(g.input_nets):
            if in_net in pi_set:
                a_in = PI_ARRIVAL_NS
                tau_in = PI_SLEW_NS
            else:
                drv = gate_by_net.get(in_net)
                if drv is None:
                    a_in = PI_ARRIVAL_NS
                    tau_in = PI_SLEW_NS
                else:
                    a_in = drv.arrival_out_ns
                    tau_in = drv.tau_out_ns

            # LUT delay & slew;  
            d_ns = lib.delay_ns(g.gate_type, n_in, tau_in, g.cload_ff)
            s_ns = lib.slew_ns(g.gate_type, n_in, tau_in, g.cload_ff)

            g.path_delays_ns.append(d_ns)
            g.path_slews_ns.append(s_ns)

            cand = a_in + d_ns
            if cand > best_arr:
                best_arr = cand
                best_idx = i
                best_tau = s_ns

        if best_arr < 0.0:
            best_arr = 0.0

        g.arrival_out_ns = best_arr
        g.tau_out_ns = best_tau
        g.max_input_idx = best_idx

    arrival_po_ns: Dict[str, float] = {}
    ckt_delay_ns = 0.0
    for po in primary_outputs:
        drv = gate_by_net.get(po)
        a = drv.arrival_out_ns if drv is not None else 0.0
        arrival_po_ns[po] = a
        if a > ckt_delay_ns:
            ckt_delay_ns = a

    return arrival_po_ns, ckt_delay_ns


def backward_sta(
    primary_inputs: List[str],
    primary_outputs: List[str],
    topo: List[GateNode],
    gate_by_net: Dict[str, GateNode],
    arrival_po_ns: Dict[str, float],
    circuit_delay_ns: float,
) -> Tuple[Dict[str, float], Dict[str, float], float]:
    """
    Backward traversal:
      - Required arrival at each primary output = 1.1 * circuit_delay (same for all POs)
      - For each gate output: required time is min over fanout constraints
      - Slack at node output = required - actual (actual from forward traversal)
    """
    pi_set = set(primary_inputs)
    required_po_ns = 1.1 * circuit_delay_ns

    # required times at PIs (for printing INPUT slacks)
    req_pi_ns: Dict[str, float] = {pi: float("inf") for pi in primary_inputs}

    # init all gate required times to inf
    for g in topo:
        g.req_out_ns = float("inf")

    # set required time at each PO net:
    # - if PO is driven by a gate, set that gate's required time
    # - if PO is directly a PI (edge case), set PI required time
    po_set = set(primary_outputs)
    for po in primary_outputs:
        if po in pi_set:
            req_pi_ns[po] = min(req_pi_ns[po], required_po_ns)

    for g in topo:
        if g.out_net in po_set:
            g.req_out_ns = min(g.req_out_ns, required_po_ns)

    # propagate backward over gates in reverse topological order
    for g in reversed(topo):
        if math.isinf(g.req_out_ns):
            continue

        # For each input path i to this gate:
        # required at driver output = required_at_this_gate_out - delay_i
        for i, in_net in enumerate(g.input_nets):
            d_ns = g.path_delays_ns[i] if i < len(g.path_delays_ns) else 0.0
            req_at_driver = g.req_out_ns - d_ns

            if in_net in pi_set:
                req_pi_ns[in_net] = min(req_pi_ns[in_net], req_at_driver)
            else:
                drv = gate_by_net.get(in_net)
                if drv is not None:
                    drv.req_out_ns = min(drv.req_out_ns, req_at_driver)

    # output slacks
    slack_po_ns: Dict[str, float] = {}
    for po in primary_outputs:
        slack_po_ns[po] = required_po_ns - arrival_po_ns.get(po, 0.0)

    # gate slacks
    for g in topo:
        g.slack_ns = g.req_out_ns - g.arrival_out_ns if not math.isinf(g.req_out_ns) else float("inf")

    return req_pi_ns, slack_po_ns, required_po_ns


def _fmt_ps(x_ns: float) -> str:
    if math.isinf(x_ns):
        return "inf"
    ps = x_ns * 1000.0
    s = f"{ps:.5f}"
    s = s.rstrip("0").rstrip(".")
    if s == "-0":
        s = "0"
    return s


def find_critical_path(
    primary_inputs: List[str],
    primary_outputs: List[str],
    gate_by_net: Dict[str, GateNode],
    req_pi_ns: Dict[str, float],
    slack_po_ns: Dict[str, float],
    seed: int = 0,
) -> List[str]:
   
    rng = random.Random(seed)
    pi_set = set(primary_inputs)

    # Build slack lookup for nodes we might pick during path trace
    slack_desc: Dict[str, float] = {}
    for pi in primary_inputs:
        req = req_pi_ns.get(pi, float("inf"))
        slack_desc[f"INPUT-{pi}"] = (req - 0.0) if (not math.isinf(req)) else float("inf")
    for g in gate_by_net.values():
        slack_desc[g.desc] = g.slack_ns

    # Choose start primary output with minimum slack; random only if tie at PO
    best_slack = float("inf")
    ties: List[str] = []
    for po in primary_outputs:
        s = slack_po_ns.get(po, float("inf"))
        if s < best_slack:
            best_slack = s
            ties = [po]
        elif s == best_slack:
            ties.append(po)

    if not ties:
        return []

    start_po = rng.choice(ties)  # random tie-break at PO selection only
    path_back: List[str] = [f"OUTPUT-{start_po}"]

    
    cur = gate_by_net.get(start_po)
    if cur is None:
        
        if start_po in pi_set:
            path_back.append(f"INPUT-{start_po}")
        return list(reversed(path_back))

    path_back.append(cur.desc)

    # Backward trace using minimum slack predecessor each step
    while True:
        best_pred_desc: Optional[str] = None
        best_pred_gate: Optional[GateNode] = None
        best_pred_slack = float("inf")

        for in_net in cur.input_nets:
            if in_net in pi_set:
                d = f"INPUT-{in_net}"
                s = slack_desc.get(d, float("inf"))
                if s < best_pred_slack:
                    best_pred_slack = s
                    best_pred_desc = d
                    best_pred_gate = None
            else:
                pred = gate_by_net.get(in_net)
                if pred is not None:
                    d = pred.desc
                    s = slack_desc.get(d, float("inf"))
                    if s < best_pred_slack:
                        best_pred_slack = s
                        best_pred_desc = d
                        best_pred_gate = pred

        if best_pred_desc is None:
            break

        path_back.append(best_pred_desc)

        if best_pred_gate is None:
            break

        cur = best_pred_gate

    return list(reversed(path_back))


def write_ckt_traversal(
    out_path: Path,
    primary_inputs: List[str],
    primary_outputs: List[str],
    gate_print_order: List[GateNode],
    req_pi_ns: Dict[str, float],
    slack_po_ns: Dict[str, float],
    circuit_delay_ns: float,
    critical_path: List[str],
) -> None:
    with out_path.open("w", encoding="utf-8") as w:
        w.write(f"Circuit delay: {_fmt_ps(circuit_delay_ns)}ps\n")
        w.write("Gate slacks:\n")

        # INPUT slacks 
        for pi in primary_inputs:
            req = req_pi_ns.get(pi, float("inf"))
            slack_ns = (req - 0.0) if (not math.isinf(req)) else float("inf")
            w.write(f"INPUT-{pi}: {_fmt_ps(slack_ns)} ps\n")

        # OUTPUT slacks
        for po in primary_outputs:
            w.write(f"OUTPUT-{po}: {_fmt_ps(slack_po_ns.get(po, float('inf')))} ps\n")

        # Gate slacks (printed in topological order)
        for g in gate_print_order:
            w.write(f"{g.desc}: {_fmt_ps(g.slack_ns)} ps\n")

        w.write("Critical path:\n")
        if critical_path:
            w.write(", ".join(critical_path) + "\n")
        else:
            w.write("None\n")


# CLI

def build_argparser() -> argparse.ArgumentParser:
    p = argparse.ArgumentParser()

    p.add_argument("--read_ckt", type=str, default=None, help="Path to a .bench circuit file.")
    p.add_argument("--read_nldm", type=str, default=None, help="Path to an NLDM .lib file.")
    p.add_argument("--delays", action="store_true", help="(Phase-1) Write delay_LUT.txt (requires --read_nldm).")
    p.add_argument("--slews", action="store_true", help="(Phase-1) Write slew_LUT.txt (requires --read_nldm).")
    p.add_argument("--seed", type=int, default=0, help="Seed for random PO tie-break in critical path (default 0).")

    return p


def main(argv: Optional[List[str]] = None) -> int:
    parser = build_argparser()
    args = parser.parse_args(argv)

    if not args.read_ckt and not args.read_nldm:
        parser.error("Nothing to do: provide --read_ckt and/or --read_nldm")

    script_dir = Path(__file__).resolve().parent

    # Phase-1: circuit details only
    if args.read_ckt and not args.read_nldm:
        bench_path = Path(args.read_ckt).expanduser().resolve()
        if not bench_path.exists():
            raise FileNotFoundError(f"Cannot find bench file: {bench_path}")

        pis, pos, gates = parse_bench(bench_path)
        build_connectivity(pis, pos, gates)
        write_ckt_details(script_dir / "ckt_details.txt", pis, pos, gates)
        return 0

    # Phase-1: liberty LUT dumps only
    if args.read_nldm and (args.delays or args.slews) and not args.read_ckt:
        lib_path = Path(args.read_nldm).expanduser().resolve()
        if not lib_path.exists():
            raise FileNotFoundError(f"Cannot find liberty file: {lib_path}")

        cells = parse_liberty(lib_path)
        if args.delays:
            write_lut_file(script_dir / "delay_LUT.txt", cells, kind="delays")
        if args.slews:
            write_lut_file(script_dir / "slew_LUT.txt", cells, kind="slews")
        return 0

    # Phase-2: STA requires BOTH
    if not args.read_ckt or not args.read_nldm:
        parser.error("Phase-2 STA requires BOTH --read_ckt and --read_nldm")

    bench_path = Path(args.read_ckt).expanduser().resolve()
    lib_path = Path(args.read_nldm).expanduser().resolve()

    if not bench_path.exists():
        raise FileNotFoundError(f"Cannot find bench file: {bench_path}")
    if not lib_path.exists():
        raise FileNotFoundError(f"Cannot find liberty file: {lib_path}")

    pis, pos, gates = parse_bench(bench_path)
    build_connectivity(pis, pos, gates)

    cells = parse_liberty(lib_path)

    # optional: write LUTs even during STA run
    if args.delays:
        write_lut_file(script_dir / "delay_LUT.txt", cells, kind="delays")
    if args.slews:
        write_lut_file(script_dir / "slew_LUT.txt", cells, kind="slews")

    lib = CellLibrary(cells)

    gate_by_net, adj, indeg = build_graph(pis, pos, gates)
    topo = topological_order(gates, adj, indeg)

    # Phase-2 forward -> delay, then backward -> slack, then critical path
    compute_load_caps(pos, gates, gate_by_net, lib)
    arrival_po_ns, ckt_delay_ns = forward_sta(pis, pos, topo, gate_by_net, lib)
    req_pi_ns, slack_po_ns, _ = backward_sta(pis, pos, topo, gate_by_net, arrival_po_ns, ckt_delay_ns)

    crit_path = find_critical_path(
        primary_inputs=pis,
        primary_outputs=pos,
        gate_by_net=gate_by_net,
        req_pi_ns=req_pi_ns,
        slack_po_ns=slack_po_ns,
        seed=args.seed,
    )

    write_ckt_traversal(
        out_path=script_dir / "ckt_traversal.txt",
        primary_inputs=pis,
        primary_outputs=pos,
        gate_print_order=topo,  # print gates in traversal order
        req_pi_ns=req_pi_ns,
        slack_po_ns=slack_po_ns,
        circuit_delay_ns=ckt_delay_ns,
        critical_path=crit_path,
    )

    return 0


if __name__ == "__main__":
    raise SystemExit(main())
