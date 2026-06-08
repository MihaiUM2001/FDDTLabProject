### Imports

import re

### Five Logic Values

ZERO  = "0"  # Ordinary bit value
ONE   = "1"  # Ordinary bit value
X     = "X"  # Unknown/None
D     = "D"  # "1" in a good circuit, "0" in a faulty circuit
D_BAR = "D'" # "0" in a good circuit, "1" in a faulty circuit

def good_value(v):
    """
    The bit this value has in a good circuit.
    """

    if v == ZERO:  return 0
    if v == ONE:   return 1
    if v == D:     return 1
    if v == D_BAR: return 0
    return None # v is "X"

def fault_value(v):
    """
    The bit this value has in a faulty circuit.
    """

    if v == ZERO:  return 0
    if v == ONE:   return 1
    if v == D:     return 0
    if v == D_BAR: return 1
    return None # v is "X"

def invert(v):
    """
    Logical NOT, defined for all five values.
    """

    if v == ZERO:  return ONE
    if v == ONE:   return ZERO
    if v == D:     return D_BAR
    if v == D_BAR: return D
    return X # v is "X"

def from_dual(g, f):
    """
    Turn a (good_bit, faulty_bit) pair back into one of our 5 values.
    """

    if g == 0 and f == 0:      return ZERO
    if g == 1 and f == 1:      return ONE
    if g == 1 and f == 0:      return D
    if g == 0 and f == 1:      return D_BAR
    if g is None or f is None: return X

### Gate Types

GATE_TYPES = ("and", "nand", "or", "nor", "not", "buf", "xor", "xnor")

### Circuit Data Structures

class Wire:
    """
    Defines a single wire in the circuit.
    """

    def __init__(self, name):
        self.name   = name
        self.value  = X     # Current value during simulation
        self.driver = None  # The gate that produces this wire (None if this wire is a PI)
        self.fanout = []    # The gates that read this wire
        self.is_pi  = False # True if this is a PI
        self.is_po  = False # True if this is a PO

    def __repr__(self):
        return f"Wire({self.name}={self.value})"

class Gate:
    """
    Defines one logic gate (gate type, input wires, output wire).
    """

    def __init__(self, name, gate_type, inputs, output):
        self.name      = name
        self.gate_type = gate_type # Gate type ("and", "nand", "or", etc.)
        self.inputs    = inputs    # A list of Wire objects
        self.output    = output    # A single Wire object

    def __repr__(self):
        ins = ",".join(n.name for n in self.inputs)
        return f"{self.gate_type}({ins} -> {self.output.name})"

class Circuit:
    """
    Defines one logic gate (all wires, gates, PIs, POs).
    """

    def __init__(self, name="circuit"):
        self.name = name
        self.wires = {}           # Maps a name to its respective Wire object
        self.gates = []           # List of all Gate objects
        self.primary_inputs = []  # List of input Wires
        self.primary_outputs = [] # List of output Wires

    def get_or_create_wire(self, name):
        """
        Return the Wire object with this name, creating it the first time we see it.
        """

        if name not in self.wires:
            self.wires[name] = Wire(name)
        return self.wires[name]

    def add_gate(self, name, gate_type, input_names, output_name):
        """
        Build a Gate and wire it into the circuit.
        """

        inputs = [self.get_or_create_wire(n) for n in input_names]
        output = self.get_or_create_wire(output_name)
        gate = Gate(name, gate_type, inputs, output)

        output.driver = gate # Each wire is produced by a Gate
        for wire in inputs:  # Each input wire feeds a Gate
            wire.fanout.append(gate)
        self.gates.append(gate)
        
        return gate

    def reset_values(self):
        """
        Set every wire back to "X".
        """

        for wire in self.wires.values():
            wire.value = X

    def summary(self):
        # Circuit summary and details

        return (f"Circuit '{self.name}': "
                f"{len(self.primary_inputs)} PIs, "
                f"{len(self.primary_outputs)} POs, "
                f"{len(self.gates)} gates, "
                f"{len(self.wires)} wires")

### Verilog Parser

def parse_verilog(filepath):
    """
    Read a Verilog file and return a Circuit object.
    """
    
    with open(filepath) as f:
        text = f.read()

    # Remove comments: // to end of line, and /*...*/ blocks
    text = re.sub(r"//[^\n]*", "", text)
    text = re.sub(r"/\*.*?\*/", "", text, flags=re.DOTALL)

    # Find the 'module NAME (...); -> BODY -> endmodule' section
    module = re.search(r"module\s+(\w+)\s*\([^)]*\)\s*;(.*?)endmodule", text, re.DOTALL)
    if not module:
        raise ValueError(f"Circuit: No module found in {filepath}")

    circuit = Circuit(module.group(1)) # Module name
    body    = module.group(2)          # Body text

    input_names  = []
    output_names = []

    # Statements are separated by ";" and handled one at a time
    for stmt in body.split(";"):
        stmt = stmt.strip()
        if not stmt:
            continue
        stmt = re.sub(r"\s+", " ", stmt) # Collapse any whitespace into one space

        # Example: "input N1, N2, N3" -> ["N1", "N2", "N3"]
        if stmt.startswith("input "):
            input_names += [n.strip() for n in stmt[len("input "):].split(",")]

        elif stmt.startswith("output "):
            output_names += [n.strip() for n in stmt[len("output "):].split(",")]

        elif stmt.startswith("wire"):
            pass

        else:
            # Example: gate type, gate name (out, in1, in2, ...)
            g = re.match(r"(\w+)\s+(\w+)\s*\(([^)]*)\)", stmt)
            if g and g.group(1) in GATE_TYPES:
                gate_type = g.group(1)
                gate_name = g.group(2)
                wires = [n.strip() for n in g.group(3).split(",")]
                output_name = wires[0]   # First wire is the output
                input_wires  = wires[1:] # The rest are the inputs
                circuit.add_gate(gate_name, gate_type, input_wires, output_name)

    # Set PIs and POs
    for n in input_names:
        wire = circuit.get_or_create_wire(n)
        wire.is_pi = True
        circuit.primary_inputs.append(wire)
        
    for n in output_names:
        wire = circuit.get_or_create_wire(n)
        wire.is_po = True
        circuit.primary_outputs.append(wire)

    return circuit
