"""Dijkstra over SUMO edges."""

import heapq
import math

from app.config_generation.generators.sumo.network import SumoNetwork


def shortest_path(network: SumoNetwork, start: str, destination: str) -> list[str]:
    """Edge ids from start to destination inclusive; [] when unreachable."""
    if start == destination:
        return [start]
    distances = {start: 0.0}
    previous: dict[str, str] = {}
    queue = [(0.0, start)]
    while queue:
        distance, edge_id = heapq.heappop(queue)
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
            heapq.heappush(queue, (candidate, successor))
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
