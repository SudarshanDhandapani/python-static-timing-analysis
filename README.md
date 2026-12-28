# Python-Based Static Timing Analysis (STA) Engine
![Tests](https://github.com/SudarshanDhandapani/python-static-timing-analysis/actions/workflows/tests.yml/badge.svg)
![Python](https://img.shields.io/badge/Python-3.7+-blue)
![EDA](https://img.shields.io/badge/EDA-Static%20Timing%20Analysis-green)
![ASIC](https://img.shields.io/badge/ASIC-Timing-orange)

A Python implementation of a graph-based Static Timing Analysis (STA) engine that parses digital circuit netlists and Liberty timing libraries to perform arrival-time analysis, timing slack computation, and critical-path extraction.

---

## Highlights

- Implemented a graph-based Static Timing Analysis engine in Python
- Parsed ISCAS85 benchmark circuits and NLDM Liberty timing libraries
- Built a complete forward/backward timing propagation engine
- Implemented bilinear interpolation for delay and slew lookup tables
- Generated timing reports with circuit delay, slack, and critical paths
- Evaluated the implementation on representative benchmark circuits

## Project Overview

Static Timing Analysis (STA) is a fundamental component of modern ASIC design flows used to verify timing correctness without simulation. This project implements an STA engine from scratch using native Python data structures and algorithms without relying on graph-processing libraries.

The implementation supports:

- Parsing ISCAS85-style `.bench` netlists
- Parsing simplified NLDM Liberty (`.lib`) timing libraries
- Constructing circuit connectivity graphs
- Forward timing propagation
- Backward required-time propagation
- Timing slack computation
- Critical path extraction
- Bilinear interpolation for NLDM lookup tables
- Load capacitance computation
- Timing report generation

---

## Software Architecture

The following diagram illustrates the overall architecture of the Static Timing Analysis engine, showing the flow from circuit and Liberty parsing through graph construction, timing propagation, critical-path extraction, and report generation.

<p align="center">
  <img src="images/sta_project_architecture.png" width="900">
</p>

---

## Repository Structure

```text
python-static-timing-analysis/
│
├── src/
│   └── main_sta.py                 # Static Timing Analysis engine
│
├── examples/
│   ├── example.bench
│   ├── example.lib
│   ├── c17.bench
│   ├── c7552.bench
│   ├── b15.bench
│   └── sample_NLDM.lib
│
├── outputs/
│   ├── delay_LUT.txt
│   ├── slew_LUT.txt
│   ├── ckt_details_c17.txt
│   ├── ckt_details_c7552.txt
│   ├── ckt_details_b15.txt
│   ├── ckt_traversal_c17.txt
│   ├── ckt_traversal_c7552.txt
│   └── ckt_traversal_b15.txt
│
├── tests/
│   └── test_sta.py
│
├── images/
│   └── sta_project_architecture.png
│
├── README.md
└── requirements.txt
```
---
## Algorithms Implemented

The project implements the following algorithms from scratch:

- Circuit graph construction
- Topological traversal (Kahn's Algorithm)
- Forward timing propagation
- Backward timing propagation
- Bilinear interpolation of NLDM lookup tables
- Load capacitance estimation
- Critical path extraction

No graph-processing libraries are used.

---

## Output Files

The tool generates:

### Phase 1

- `ckt_details.txt`
- `delay_LUT.txt`
- `slew_LUT.txt`

### Phase 2

- `ckt_traversal.txt`

The STA report (`ckt_traversal.txt`) includes:

- Circuit delay
- Slack at each input, output, and gate
- Critical path

---

## Example Results

Representative STA outputs are available in the `outputs/` directory.

Benchmarks evaluated:

| Benchmark | Generated Outputs |
|-----------|-------------------|
| c17 | Circuit details, delay/slew LUTs, timing report |
| c7552 | Circuit details, timing report |
| b15 | Circuit details, timing report |

### Example Timing Report

```text
Circuit delay: 62.5014 ps

Gate slacks:

INPUT-3:    6.25014 ps
NAND-11:    6.25014 ps
NAND-16:    6.25014 ps
NAND-23:    6.25014 ps
OUTPUT-23:  6.25014 ps

Critical path:

INPUT-3 → NAND-11 → NAND-16 → NAND-23 → OUTPUT-23
```

The above report was generated automatically by the STA engine after parsing the benchmark circuit and Liberty timing library.

Representative timing reports:

- [`outputs/ckt_traversal_c17.txt`](outputs/ckt_traversal_c17.txt)
- [`outputs/ckt_traversal_c7552.txt`](outputs/ckt_traversal_c7552.txt)
- [`outputs/ckt_traversal_b15.txt`](outputs/ckt_traversal_b15.txt)

## Getting Started

Clone the repository:

```bash
git clone https://github.com/SudarshanDhandapani/python-static-timing-analysis.git
cd python-static-timing-analysis
```

Verify Python installation:

```bash
python3 --version
```

No external Python packages are required because the project uses only the Python Standard Library.

---

## Running the Project

Output files are written to `src/`, next to the script.

Quick start with the small synthetic example (values are illustrative only):

```bash
python3 src/main_sta.py --read_ckt examples/example.bench --read_nldm examples/example.lib
cat src/ckt_traversal.txt
```

Other commands:

```bash
python3 src/main_sta.py --read_ckt examples/c17.bench
```

```bash
python3 src/main_sta.py --read_nldm examples/sample_NLDM.lib --delays
```

```bash
python3 src/main_sta.py --read_nldm examples/sample_NLDM.lib --slews
```

```bash
python3 src/main_sta.py --read_ckt examples/c17.bench --read_nldm examples/sample_NLDM.lib
```
---

## Tests

```bash
python3 -m unittest discover -s tests
```

The tests use the synthetic library, with expected delays worked out by hand.

---

## Performance

On a generated 100,000-gate NAND netlist with the synthetic library, a full run took about 2 s on a 2-core Linux machine.

---

## Limitations

- Combinational circuits only (no flip-flops or clock constraints)
- No separate rise and fall timing arcs
- Netlists with undriven or doubly driven nets are rejected
- Lookups outside a table are clamped to its edge, not extrapolated
- Gates with more than two inputs scale the 2-input delay and slew by n/2
- The Liberty parser reads a simplified format, not full foundry libraries

---

## Future Extensions

- Sequential circuits with setup and hold checks
- Separate rise and fall arcs
- Multi-corner analysis
- Full foundry Liberty support

---

## Computational Complexity

| Operation | Complexity |
|-----------|------------|
| Graph Construction | O(V+E) |
| Topological Traversal | O(V+E) |
| Forward STA | O(V+E) |
| Backward STA | O(V+E) |
| Critical Path Extraction | O(V+E) |

---

## Acknowledgment

This project was developed as part of the **EE598/CEN598 VLSI Design Automation** coursework at **Arizona State University**.

The implementation was written in Python following the project specification provided in the course while implementing the parsing, graph traversal, timing analysis, interpolation, and reporting logic in code.

## References

- Synopsys Liberty Format Specification
- ISCAS85 Benchmark Circuits
- Static Timing Analysis methodology


