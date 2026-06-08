### Imports

from circuit import good_value, invert, ZERO, ONE, X, D, D_BAR
from simulator import Simulator

### Fault (one wire stuck at 0 or 1)

class Fault:
    def __init__(self, wire, stuck_value):
        self.wire = wire
        self.stuck_value = stuck_value # 0 or 1

    def __repr__(self):
        return f"{self.wire.name}/SA{self.stuck_value}"

def all_stuck_at_faults(circuit):
    """
    Make a stuck-at-0 and stuck-at-1 fault for every wire.
    """

    faults = []
    for name in sorted(circuit.wires.keys()):
        wire = circuit.wires[name]
        faults.append(Fault(wire, 0))
        faults.append(Fault(wire, 1))
    return faults

### Gate Types

# Gates that flip their value
INVERTING_GATES = ("nand", "nor", "not")

# The controlling input value for each gate type
CONTROLLING_VALUE = {"and": 0, "nand": 0, "or": 1, "nor": 1}

### PODEM

class PODEM:
    def __init__(self, circuit, backtrack_limit=10000):
        self.circuit = circuit
        self.sim = Simulator(circuit)
        self.backtrack_limit = backtrack_limit
        self.backtracks = 0
        self.pi_assignments = {} # Maps PI name to the value we have chosen

    def generate(self, fault):
        """
        Try to find a test pattern for a fault.
        Returns a dict {PI name -> value} if found, or None if not.
        PIs we never needed to set are reported as 'X'.
        """

        self.sim.set_fault(fault.wire, fault.stuck_value)
        self.pi_assignments = {}
        self.backtracks = 0
        self.resimulate()

        if self.podem(fault):
            return {pi.name: self.pi_assignments.get(pi.name, X) for pi in self.circuit.primary_inputs}
        return None

    def resimulate(self):
        self.sim.full_simulate(self.pi_assignments)

    # Recursive Search

    def podem(self, fault):
        if self.backtracks >= self.backtrack_limit:
            return False

        # 1) Success: fault reached an output
        if self.error_at_output():
            return True

        # 2) Failure: dead end
        if not self.test_possible(fault):
            return False

        # 3) Pick a (wire, value) goal
        goal = self.objective(fault)
        if goal is None:
            return False
        goal_wire, goal_value = goal

        # 4) Backtrace from the goal to a primary input
        pi, pi_value = self.backtrace(goal_wire, goal_value)
        if pi is None:
            return False

        # 5) Try that input value, simulate, recurse
        self.pi_assignments[pi.name] = pi_value
        self.resimulate()
        if self.podem(fault):
            return True

        # 6.1) First value failed => try the opposite
        self.backtracks += 1
        self.pi_assignments[pi.name] = invert(pi_value)
        self.resimulate()
        if self.podem(fault):
            return True

        # 6.2) Both failed => unset this input and report failure
        del self.pi_assignments[pi.name]
        self.resimulate()
        return False

    # Helper functions

    def error_at_output(self):
        """
        True if any output shows "D"/"D'"" (the fault is visible there).
        """

        for po in self.circuit.primary_outputs:
            if po.value == D or po.value == D_BAR:
                return True
        return False

    def d_frontier(self):
        """
        Gates whose output is still X but that have a "D"/"D'"" on an input.
        The fault effect is ready to be propagated through these gates.
        """
        
        frontier = []
        for gate in self.circuit.gates:
            if gate.output.value != X:
                continue
            if any(inp.value == D or inp.value == D_BAR for inp in gate.inputs):
                frontier.append(gate)
        return frontier

    def test_possible(self, fault):
        """
        Quick check for obvious dead ends.
        """

        v = fault.wire.value

        # The wire already sits at the stuck value in the good circuit, so there is no difference to detect
        if v != X and v != D and v != D_BAR:
            if good_value(v) == fault.stuck_value:
                return False

        # Fault is active (a D exists) but there is nowhere for it to go
        if (v == D or v == D_BAR) and not self.d_frontier():
            return False

        return True

    def objective(self, fault):
        """
        Choose the next (wire, value) goal to aim for.
        """

        # The goal: activate the fault (if it is not active yet), drive the fault wire to the opposite of its stuck value
        if fault.wire.value == X:
            target = ONE if fault.stuck_value == 0 else ZERO
            return (fault.wire, target)

        # Otherwise, the goal: propagate the fault one gate forward
        frontier = self.d_frontier()
        if not frontier:
            return None

        gate = frontier[0]

        # AND/NAND/OR/NOR: set one of this gate's "X" inputs to the NON-controlling value, so the "D"/"D'" passes through instead of being blocked
        if gate.gate_type in CONTROLLING_VALUE:
            controlling = CONTROLLING_VALUE.get(gate.gate_type, 0)
            non_controlling = 1 - controlling
            for inp in gate.inputs:
                if inp.value == X:
                    target = ONE if non_controlling == 1 else ZERO
                    return (inp, target)
            return None

        # XOR/XNOR: for an unknown side input, just choose a known binary value
        if gate.gate_type == "xor" or gate.gate_type == "xnor":
            for inp in gate.inputs:
                if inp.value == X:
                    return (inp, ZERO)
            return None

        # NOT/BUF: automatically during simulation
        return None

    def backtrace(self, goal_wire, goal_value):
        """
        Walk backward from a goal wire to a primary input.
        Returns (the input wire, the value to set it to).
        """

        current = goal_wire
        value = goal_value

        for _ in range(len(self.circuit.wires) + 1): # Safety limit
            if current.is_pi:
                return (current, value)

            gate = current.driver
            if gate is None:
                return (None, None)

            # Choose an input that is still X to descend into
            x_inputs = [inp for inp in gate.inputs if inp.value == X]
            if not x_inputs:
                return (None, None)
            # Blindly picks the first unknown input (x_inputs[0])
            chosen = x_inputs[0]

            if gate.gate_type == "xor" or gate.gate_type == "xnor":
                # XOR output depends on the parity of its inputs, so the value we need on chosen depends on the other inputs' values.
                target_bit = good_value(value)
                if target_bit is None:
                    value = ONE # Goal is "D"/"D'"/"X": pick a default
                    current = chosen
                    continue
                if gate.gate_type == "xnor":
                    target_bit = target_bit ^ 1 # XNOR = XOR then invert
                known_parity = 0
                for inp in gate.inputs:
                    if inp is chosen:
                        continue
                    b = good_value(inp.value)
                    if b is not None:
                        known_parity = known_parity ^ b
                needed = target_bit ^ known_parity
                value = ONE if needed == 1 else ZERO
                current = chosen
                continue

            # Flip the value once if the gate is inverting
            if gate.gate_type in INVERTING_GATES:
                value = invert(value)
            current = chosen

        return (None, None)
