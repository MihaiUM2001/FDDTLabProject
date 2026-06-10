# FDDT Lab Project: PODEM ATPG

**Fault Diagnosis and Design for Testability (FDDT) Lab Project:** Path-Oriented Decision Making (PODEM)
Automatic Test Pattern Generation (ATPG)

## Repository Contents

- [1. Project Structure](#1-project-structure)
- [2. Environment SetUp](#2-environment-setup)
- [3. Running The Project](#3-running-the-project)
- [4. Project Documentation](#4-project-documentation)
  - [4.1. `circuit.py` File](#41-circuitpy-file)
  - [4.2. `simulator.py` File](#42-simulatorpy-file)
  - [4.3. `podem.py` File](#43-podempy-file)
  - [4.4. `FDDT_Main.ipynb` File](#44-fddt_mainipynb-file)
- [5. Future Additions](#5-future-additions)

## 1. Project Structure

The repository is organized around the main `FDDT` directory, which contains the following resources:

```bash
FDDT/
├── Benchmarks/       # Folder containing the benchmark ISCAS85 circuits
├── Results/          # Folder containing the benchmark results
├── circuit.py        # Circuit data structures and logic + Verilog parser
├── simulator.py      # 5-valued forward simulator with stuck-at fault injection
├── podem.py          # The PODEM algorithm + Fault class
├── FDDT_Main.ipynb   # Runs PODEM against the full fault list
└── .gitignore        # Git ignore rules
```

The benchmark ISCAS85 circuits were taken directly from the following repository:
https://github.com/santoshsmalagi/Benchmarks/tree/main

## 2. Environment SetUp

For this project, `Python` (version **3.12.12**), `Conda`, `Jupyter Notebook`, and `ipykernel` were the main tools used:

```bash
conda create -n FDDT_env python=3.12.12
pip install notebook==7.5.6
pip install ipykernel==7.2.0
python -m ipykernel install --user --name FDDT_kernel
```

All of the additional library utilized (and its respective versions) are:

```text
pandas   3.0.3
```

## 3. Running The Project

The main file used for running the project is `FDDT_Main.ipynb` (for more information regarding this file, read the [`FDDT_Main.ipynb` File](#44-fddt_mainipynb-file) section). In order to personally benchmark any circuit present in this repository, simply change the value of `circuit_name` in the fourth code cell with the name of your desired circuit from `Benchmarks`:

```python
circuit_name = "c17"
PODEM_main(circuit_name)
```

Here is a summary of the `c17.v` becnhmark results:

```text
Circuit 'c17': 5 PIs, 2 POs, 6 gates, 11 nets:
   Primary inputs:  ['N1', 'N2', 'N3', 'N6', 'N7']
   Primary outputs: ['N22', 'N23']

(...)

Summary: 22 / 22 faults detected (100.00% coverage)
Total backtracks across all faults: 0
```

All results can be viewed more in-depth in the `Results` folder.

## 4. Project Documentation

This section is meant to briefly describe the role and function of every project file (`circuit.py`, `simulator.py`, `podem.py`, `FDDT_Main.ipynb`) and their respective components.

### 4.1. `circuit.py` File
---

This file is tasked with defining what a circuit is, and with reading one from a Verilog benchmark file.

It accomplishes all of this by:

- describing the five logic values:
  - using just plain strings, no special class needed;
  - `good_value()`: the bit this value has in a good circuit;
  - `fault_value()`: the bit this value has in a faulty circuit;
  - `invert()`: logical NOT, defined for all five values;
  - `from_dual()`: turn a good bit and faulty bit pair back into one of our 5 values;
- listing all of the available types of gates;
- defining three classes:
  - `Wire`: a single wire in the circuit;
  - `Gate`: a gate type, some input wires, and one output wire;
  - `Circuit`: all wires, all gates, and which wires are I/O;
- using the function `parse_verilog()`, which is used to turn a `.v` file into a `Circuit` object.

### 4.2. `simulator.py` File
---

This file handles the actual simulation of the circuit. Given values on the primary inputs (optionally with a fault injected at one wire), it computes the value of every wire.
 
The trick here is that every value is secretly a pair. So to properly evaluate a gate in 5-valued logic, we just evaluate it twice in ordinary 0/1 logic, once on the good bits, once on the faulty bits, then combine the two results back into one value. As such, no 5-valued truth tables will be needed.

It accomplishes all of this by:

- defining evaluation methods for gates:
  - `eval_binary()`: logical NOT, defined for all five values;
  - `gate_function()`: turn a good bit and faulty bit pair back into one of our 5 values;
- defining the `Simulator` class, used for computing every wire's value (can also inject one stuck-at fault):
  - `set_fault()`: set the stuck-at fault;
  - `clear_fault()`: clear the stuck-at fault;
  - `reset()`: reset all of the values from inside the circuit;
  - `value_with_fault()`: if the wire is the fault site, it forces its faulty bit to the stuck value;
  - `topological_order()`: properly orders the gates so every gate comes after the gates feeding it;
  - `full_simulate()`: sets the inputs, then compute every wire front-to-back.

### 4.3. `podem.py` File
---

The PODEM algorithm works by searching for an input pattern that makes a given fault visible at an output.

Key idea is that PODEM only ever sets PIs. It never sets an internal wire directly. Instead, it simply sets an input, then simulates the whole circuit. The circuit is always in a valid state by default, there is never a bad internal value to undo.

It accomplishes all of this by:

- defining the `Fault` class, which represents a single wire stuck at 0 or 1;
- using the function `all_stuck_at_faults()`, which makes a stuck-at-0 and stuck-at-1 fault for every wire;
- listing the inverting gate types and the controlling input value for each gate type;
- defining the `PODEM` class, which searches for a test pattern one fault at a time:
  - `generate()`: tries to find a test pattern for a fault, returning a dictionary of PI name to value if found, or `None` if not;
  - `resimulate()`: re-runs the simulation for the current PI assignments;
  - `podem()`: the recursive search itself (succeed if the fault reached an output, fail on a dead end, otherwise pick a goal, backtrace to an input, try one value then the opposite, and backtrack if both fail);
  - `error_at_output()`: returns True if any output shows "D"/"D'" (the fault is visible there);
  - `d_frontier()`: the gates whose output is still "X" but that have a "D"/"D'" on an input;
  - `test_possible()`: a quick check for obvious dead ends (the fault is masked, or it is active but has nowhere to propagate);
  - `objective()`: chooses the next (wire, value) goal, either activating the fault or propagating it one gate forward;
  - `backtrace()`: walks backward from a goal wire to a primary input, returning the input wire and the value to set it to.

### 4.4. `FDDT_Main.ipynb` File
---

As mentioned before in the [Running The Project](#3-running-the-project) section, this is the main file used for running the project, and to test any circuit in the repository, jsut modify the value of `circuit_name` with the name of the circuit from `Benchmarks` you wish to test.

It accomplishes all of this with:
- the first code cell, used for handling all of the required imports;
- the second code cell, used for turning a dictionary into a string for display;
- the third code cell, used for defining the the main project function, named `PODEM_main()`;
- the fourth code cell, used for selecting the test circuit and calling the `PODEM_main()` function.

## 5. Future Additions

This is a list of possible ideas that could be implemented or added in the future:
- more detailed/precise failure report system;
- less naive D-frontier selection;
- improved simulation handling and time.