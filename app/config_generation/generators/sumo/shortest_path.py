"""Dijkstra over SUMO edges, with the editor's own binary heap.

Equal distances leave the editor's heap in an order of its own (it is not
stable), and that order picks between equally long routes, so heapq would
produce different routes.
"""

import math

from app.config_generation.generators.sumo.network import SumoNetwork

_Node = tuple[float, str]  # (distance, edge id)


class _MinHeap:
    def __init__(self) -> None:
        self._values: list[_Node] = []

    def __len__(self) -> int:
        return len(self._values)

    def push(self, node: _Node) -> None:
        values = self._values
        values.append(node)
        index = len(values) - 1
        while index > 0:
            parent = (index - 1) // 2
            if values[parent][0] <= values[index][0]:
                break
            values[parent], values[index] = values[index], values[parent]
            index = parent

    def pop(self) -> _Node:
        values = self._values
        root = values[0]
        last = values.pop()
        if not values:
            return root
        values[0] = last
        index = 0
        while index * 2 + 1 < len(values):
            left = index * 2 + 1
            right = left + 1
            smallest = index
            if values[left][0] < values[smallest][0]:
                smallest = left
            if right < len(values) and values[right][0] < values[smallest][0]:
                smallest = right
            if smallest == index:
                break
            values[smallest], values[index] = values[index], values[smallest]
            index = smallest
        return root


def shortest_path(network: SumoNetwork, start: str, destination: str) -> list[str]:
    """Edge ids from start to destination inclusive; [] when unreachable."""
    if start == destination:
        return [start]
    distances = {start: 0.0}
    previous: dict[str, str] = {}
    queue = _MinHeap()
    queue.push((0.0, start))
    while queue:
        distance, edge_id = queue.pop()
        if distance != distances.get(edge_id):
            continue
        if edge_id == destination:
            break
        for successor in network.successors.get(edge_id, ()):
            candidate = distance + network.edge_lengths.get(successor, 1)
            if candidate >= distances.get(successor, math.inf):
                continue
            distances[successor] = candidate
            previous[successor] = edge_id
            queue.push((candidate, successor))
    return _walk_back(previous, start, destination) if destination in distances else []


def _walk_back(previous: dict[str, str], start: str, destination: str) -> list[str]:
    path = [destination]
    while path[-1] != start:
        predecessor = previous.get(path[-1])
        if not predecessor:
            return []
        path.append(predecessor)
    path.reverse()
    return path
