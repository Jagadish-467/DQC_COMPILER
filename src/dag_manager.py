import networkx as nx
from typing import List, Dict

class DAGManager:
    """
    Manages the dynamic state of the logical DAG during compilation.
    Provides O(|V|) extraction of the Front Layer and Extended Lookahead Layer.
    """
    def __init__(self, nx_graph: nx.DiGraph):
        # Create a deep copy to allow for speculative routing and rollbacks
        self.graph = nx_graph.copy()
        
    def get_front_layer(self) -> List[int]:
        """
        Extracts the active Front Layer (F).
        Returns a list of node IDs that have no unresolved dependencies (in-degree == 0).
        """
        return [node for node, in_degree in self.graph.in_degree() if in_degree == 0]
        
    def get_extended_lookahead(self, depth_limit: int = 5) -> Dict[int, int]:
        """
        Extracts the Extended Lookahead Layer (E).
        Performs a bounded BFS to find upcoming dependencies.
        Returns a dictionary mapping {node_id: relative_depth} for heuristic decay calculation.
        """
        front_layer = self.get_front_layer()
        lookahead_nodes = {}
        
        queue = [(node, 0) for node in front_layer]
        visited = set(front_layer)
        
        while queue:
            current_node, current_depth = queue.pop(0)
            
            if current_depth > 0:
                lookahead_nodes[current_node] = current_depth
                
            if current_depth < depth_limit:
                for successor in self.graph.successors(current_node):
                    if successor not in visited:
                        visited.add(successor)
                        queue.append((successor, current_depth + 1))
                        
        return lookahead_nodes
        
    def execute_front_layer_node(self, node_id: int):
        """
        Simulates the execution of a gate.
        Removes the node from F, instantly cascading and unlocking its dependent children.
        """
        if node_id not in self.graph:
            raise KeyError(f"Node {node_id} does not exist in the active DAG.")
        if self.graph.in_degree(node_id) != 0:
            raise ValueError(f"Cannot execute Node {node_id}: Unresolved causal dependencies exist.")
            
        self.graph.remove_node(node_id)
        
    def is_complete(self) -> bool:
        """Returns True if the entire circuit has been executed."""
        return self.graph.number_of_nodes() == 0
