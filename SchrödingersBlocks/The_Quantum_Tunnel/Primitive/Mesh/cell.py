from The_Quantum_Tunnel.Primitive.Annals.metadata import Metadata
from The_Quantum_Tunnel.Primitive.Annals.history import History
from The_Quantum_Tunnel.Primitive.Annals.lineage import Lineage
from The_Quantum_Tunnel.Primitive.Annals.identity import Ancestry

from The_Quantum_Tunnel.Primitive.pair import Block, Wire

from The_Quantum_Tunnel.Primitive.Mesh.tree_render_0 import render_tree

# A Cell is a higher-level structure composed entirely of Blocks and Wires.

class Cell:
    
    id_mark = "C"
    id_number = 0
    
    def __init__(self):
        
        self.id = f"{Cell.id_mark}{Cell.id_number}"
        Cell.id_number += 1
        
        # Instantiate the Blocks that make up this Cell.
        
        self.block_000 = Block()
        self.block_001 = Block()
        self.block_002 = Block()
        self.block_003 = Block()
        self.block_004 = Block()
        self.block_005 = Block()

        # Connect Blocks by Wires.
        
        self.wire_0000 = Wire(self.block_000, self.block_001)
        self.wire_0001 = Wire(self.block_001, self.block_002)
        self.wire_0002 = Wire(self.block_002, self.block_003)
        self.wire_0003 = Wire(self.block_003, self.block_004)
        self.wire_0004 = Wire(self.block_004, self.block_005)

        # Connect Wires by Wires creating a higher-level joint connection between the Blocks 
        # that form a forking structure, skipping the root Wire_000.
        
        self.wire_005 = Wire(self.wire_0001, self.wire_0002)
        self.wire_006 = Wire(self.wire_0002, self.wire_0003)
        self.wire_007 = Wire(self.wire_0003, self.wire_0004)
        
        # Connect the forking structure by Wires creating a higher-level 
        # joint connection between the Blocks.
        
        self.wire_008 = Wire(self.wire_005, self.wire_006)
        self.wire_009 = Wire(self.wire_006, self.wire_007)
        
        # Connect the forking structures. creating a basic cell structure 
        # with a single input and a single output.
        
        self.wire_010 = Wire(self.wire_008, self.wire_009)
        
        # Close the recursive loop and connect the basic Cell to the Root wire.
        # This create a recursive, modular structure that can be used to create a higher-level Cell structure.
        
        self.wire_011 = Wire(self.wire_0000, self.wire_010)
        
    # Print the last Wire in the Cell structure for the tree rendering. 
    # This is the wire that connects the forking structures and the Root Wire completing recursion.
    def __str__(self):
        return f":{self.id}: = ({self.wire_011})"

if __name__ == "__main__":
    
    cell_000 = Cell()
    cell_001 = Cell()
    cell_002 = Cell()
    cell_003 = Cell()

    wire_000 = Wire(cell_000.wire_011, cell_001.wire_011)
    wire_001 = Wire(cell_002.wire_011, cell_003.wire_011)
    wire_003 = Wire(wire_000, wire_001)

    print()
    print("Legend")
    print("Blocks = :B0:0: = Value | Wires = -- (W0) -- = Connection  | Cells = C0")
    print("                                     [W0] = In-Graph Object|")
    print("Cells and Wires")
    print("Cell_000")
    print(cell_000)
    print("Cell_001")
    print(cell_001)
    print("Cell_002")
    print(cell_002)
    print("Cell_003")
    print(cell_003)
    print()
    print("Cell_000: Wire_011")
    render_tree(cell_000.wire_011)
    print()
    print("Cell_001: Wire_023")
    render_tree(cell_001.wire_011)
    print()
    print("Cell_Fork_000 = Cell_000 + Cell_001")
    render_tree(wire_000)
    print()
    print("Cell_Fork_001 = Cell_002 + Cell_003")
    render_tree(wire_001)
    print()
    print("Hyper_Cell_000 = Cell_Fork_000 + Cell_Fork_001")
    render_tree(wire_003)
    print()