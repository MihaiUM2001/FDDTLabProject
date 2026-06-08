### Imports

from circuit import good_value, fault_value, from_dual, X

### Gate Evaluation (inputs: 0, 1, or None)

def eval_binary(gate_type, inputs):
    """
    Evaluate one gate, 'inputs' is a list (0, 1, or None).
    """

    if gate_type == "and" or gate_type == "nand": # 0 is controlling for AND
        if 0 in inputs:      result = 0
        elif None in inputs: return None
        else:                result = 1
        return (1 - result) if gate_type == "nand" else result

    if gate_type == "or" or gate_type == "nor": # 1 is controlling for OR
        if 1 in inputs:      result = 1
        elif None in inputs: return None
        else:                result = 0
        return (1 - result) if gate_type == "nor" else result

    if gate_type == "not" or gate_type == "buf":
        v = inputs[0]

        if v is None: return None
        return (1 - v) if gate_type == "not" else v

    if gate_type == "xor" or gate_type == "xnor":
        if None in inputs: return None
        result = 0
        for v in inputs:
            result = result ^ v
            
        return (1 - result) if gate_type == "xnor" else result

    raise ValueError(f"Simulator: Unknown gate type: {gate_type}")

def gate_function(gate_type, input_values):
    """
    Evaluate a gate in 5-valued logic using the pair trick.
    """

    good_bits  = [good_value(v)  for v in input_values]
    g = eval_binary(gate_type, good_bits)
    
    fault_bits = [fault_value(v) for v in input_values]
    f = eval_binary(gate_type, fault_bits)
    
    return from_dual(g, f)

### Simulator

class Simulator:
    """
    Computes every wire's value (can also inject one stuck-at fault).
    """

    def __init__(self, circuit):
        self.circuit = circuit
        self.fault_wire = None
        self.fault_stuck_value = None # 0 or 1
        self.gate_order = self.topological_order() # The circuit structure does not change during PODEM

    def set_fault(self, fault_wire, stuck_value):
        """
        Set the stuck-at fault.
        """

        self.fault_wire = fault_wire
        self.fault_stuck_value = stuck_value

    def clear_fault(self):
        """
        Clear the stuck-at fault.
        """

        self.fault_wire = None
        self.fault_stuck_value = None

    def reset(self):
        """
        Reset all values inside the circuit.
        """

        self.circuit.reset_values()

    def value_with_fault(self, wire, computed_value):
        """
        If the wire is the fault site, force its faulty bit to the stuck value.
        """

        if wire is self.fault_wire:
            g = good_value(computed_value)
            if g is not None:
                return from_dual(g, self.fault_stuck_value)
        return computed_value

    def topological_order(self):
        """
        Return the gates in topological order, so each gate comes after the gates feeding it.
        """

        ready = set(wire.name for wire in self.circuit.primary_inputs)
        order = []
        remaining = list(self.circuit.gates)
        while remaining:
            progress = False
            still_waiting = []
            for gate in remaining:
                if all(inp.name in ready for inp in gate.inputs):
                    order.append(gate)
                    ready.add(gate.output.name)
                    progress = True
                else:
                    still_waiting.append(gate)

            remaining = still_waiting

            if not progress:
                raise RuntimeError("Circuit has a loop (not combinational)")
        return order

    def full_simulate(self, pi_assignments):
        """
        Set the inputs, then compute every wire front-to-back.
        'pi_assignments' maps PI name to a value, and any PI not listed becomes 'X'.
        """

        self.reset()

        # Apply the primary-input values (injecting the fault if a PI is the site)
        for pi in self.circuit.primary_inputs:
            value = pi_assignments.get(pi.name, X)
            pi.value = self.value_with_fault(pi, value)

        # Evaluate every gate in topological order
        for gate in self.gate_order:
            computed = gate_function(gate.gate_type, [inp.value for inp in gate.inputs])
            gate.output.value = self.value_with_fault(gate.output, computed)
