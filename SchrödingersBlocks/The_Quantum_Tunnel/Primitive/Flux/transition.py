from The_Quantum_Tunnel.Primitive.Flux.change import Change
from The_Quantum_Tunnel.Primitive.Flux.delta import DeltaRuntime

class Transition:
    def __init__(self, initial_state):
        self.state = initial_state

    def step(self):
        # Define the logic for transitioning to the next state
        self.state += 1  # Example transition logic
        return self.state

    def run(self, phases):
        results = []
        for _ in range(phases):
            results.append(self.step())
        return results
    
if __name__=="__main__":
    transition = Transition(initial_state=0)
    results = transition.run(phases = 5)
    print("Transition:", results)