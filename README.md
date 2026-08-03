# Python-Based Static Timing Analysis (STA) Engine
![Python](https://img.shields.io/badge/Python-3.7-blue)
![EDA](https://img.shields.io/badge/EDA-Static%20Timing%20Analysis-green)
![ASIC](https://img.shields.io/badge/ASIC-Timing-orange)

A Python implementation of a graph-based Static Timing Analysis (STA) engine that parses digital circuit netlists and Liberty timing libraries to perform arrival-time analysis, timing slack computation, and critical-path extraction.

This project parses digital circuit netlists and Liberty timing libraries, performs timing analysis using industry-standard Static Timing Analysis concepts, and computes circuit delay, timing slack, and the critical path through the design.

---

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

The implementation follows the timing analysis methodology used in digital ASIC implementation flows.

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
├── images/
│   └── sta_project_architecture.png
│
├── README.md
└── requirements.txt
```

## Features

### Netlist Parsing

- Parses combinational circuits in `.bench` format
- Identifies:
  - Primary Inputs
  - Primary Outputs
  - Gate Types
  - Fanin/Fanout Relationships
- Generates complete circuit connectivity information

---

### Liberty (.lib) Parsing

Supports parsing simplified NLDM Liberty files including:

- Cell definitions
- Input capacitance
- Delay lookup tables
- Output slew lookup tables
- Timing indices
- Load capacitance indices

---

### Static Timing Analysis

The STA engine performs:

### Forward Timing Analysis

- Arrival time propagation
- Output slew propagation
- Gate delay calculation
- Critical delay computation

---

### Backward Timing Analysis

- Required arrival time propagation
- Timing slack calculation
- Gate slack computation

---

### Critical Path Analysis

Automatically determines:

- Circuit delay
- Worst timing path
- Node-by-node critical path traversal
- Minimum slack path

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

## Project Workflow

```text
               .bench Netlist
                     │
                     ▼
            Netlist Parser
                     │
                     ▼
          Circuit Connectivity
                     │
                     │
.lib Liberty ─────► Liberty Parser
                     │
                     ▼
            NLDM Timing Models
                     │
                     ▼
      Load Capacitance Calculation
                     │
                     ▼
      Forward Timing Propagation
                     │
                     ▼
     Circuit Delay Computation
                     │
                     ▼
     Backward Timing Propagation
                     │
                     ▼
        Slack Computation
                     │
                     ▼
     Critical Path Extraction
                     │
                     ▼
      Timing Report Generation
```

---

## Technical Concepts Demonstrated

- Static Timing Analysis (STA)
- Timing Closure Fundamentals
- Arrival Time Analysis
- Required Arrival Time
- Timing Slack
- Critical Path Analysis
- NLDM Timing Models
- Liberty File Parsing
- Bilinear Interpolation
- Graph Algorithms
- Topological Sorting
- ASIC Timing Methodology
- Digital Backend Fundamentals

---

## Output Files

The tool generates:

### Phase 1

- `ckt_details.txt`
- `delay_LUT.txt`
- `slew_LUT.txt`

### Phase 2

- `ckt_traversal.txt`

The STA report includes:

- Circuit Delay
- Arrival Times
- Required Arrival Times
- Timing Slack
- Critical Path

---

## Example Results

Representative STA outputs are available in the `outputs/` directory.

Benchmarks evaluated:

| Benchmark | Generated Outputs |
|-----------|-------------------|
| c17 | Circuit details, delay/slew LUTs, timing report |
| c7552 | Circuit details, timing report |
| b15 | Circuit details, timing report |

## Key Outputs

| Output | Description |
|---------|-------------|
| ckt_details.txt | Circuit connectivity, fanin, and fanout information |
| delay_LUT.txt | Parsed NLDM delay lookup tables |
| slew_LUT.txt | Parsed NLDM slew lookup tables |
| ckt_traversal.txt | Circuit delay, timing slack, and critical path report |

## Project Structure

```
python-sta-engine
│
├── main_sta.py
├── requirements.txt
├── README.md
├── sample_bench/
├── sample_lib/
├── outputs/
└── docs/
```

---

## Running the Project

### Parse Circuit

```bash
python3.7 main_sta.py --read_ckt c17.bench
```

### Dump Delay LUT

```bash
python3.7 main_sta.py --read_nldm sample_NLDM.lib --delays
```

### Dump Slew LUT

```bash
python3.7 main_sta.py --read_nldm sample_NLDM.lib --slews
```

### Run Static Timing Analysis

```bash
python3.7 main_sta.py --read_ckt c17.bench --read_nldm sample_NLDM.lib
```

---

## Quick Start

Clone the repository:

```bash
git clone https://github.com/SudarshanDhandapani/python-static-timing-analysis.git

cd python-static-timing-analysis
```

Run STA:

```bash
python3 src/main_sta.py \
    --read_ckt examples/c17.bench \
    --read_nldm examples/sample_NLDM.lib
```

## Dependencies

This project uses only the Python Standard Library.

- argparse
- pathlib
- math
- random
- re
- collections
- typing

No external Python packages are required.

---

## Technologies Used

- Python 3.7
- Static Timing Analysis (STA)
- NLDM Liberty Format
- Digital Circuit Netlists (.bench)
- Graph-Based Timing Analysis
- Bilinear LUT Interpolation
- ASIC Timing Methodology

---

## Skills Demonstrated

- Python
- Static Timing Analysis
- ASIC Physical Design Fundamentals
- Timing Analysis
- Graph Algorithms
- Liberty Parsing
- EDA Algorithm Development
- Digital Design
- Data Structures
- Backend Design Flow
- Timing Report Generation

---

## Key Learning Outcomes

Through this project, I gained practical experience with:

- Static Timing Analysis (STA)
- Timing propagation algorithms
- Digital circuit graph traversal
- Liberty (.lib) timing models
- Bilinear interpolation
- ASIC timing methodology
- Python-based EDA tool development
## Future Improvements

Potential extensions include:

- Sequential circuit timing analysis
- Multi-corner multi-mode (MCMM) support
- Setup/Hold timing checks
- Clock tree modeling
- Incremental STA
- Parallel timing analysis
- GUI-based timing visualization
- Support for larger Liberty formats

---

## Acknowledgment

This project was developed as part of the **EE598/CEN598 VLSI Design Automation** coursework at **Arizona State University**.

The implementation was written in Python following the project specification provided in the course while implementing the parsing, graph traversal, timing analysis, interpolation, and reporting logic in code.


