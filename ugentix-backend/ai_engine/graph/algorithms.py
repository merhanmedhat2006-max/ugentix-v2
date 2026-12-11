"""Graph algorithms used by coverage, loop detection and prioritisation.

Deliberately dependency-free: breadth-first reachability, Tarjan strongly
connected components and a bounded simple-cycle search are all small enough to
keep in-repo, which means the graph package works on the repo's existing
requirements. `BehaviorGraph.to_networkx()` is available when a caller wants
networkx (plotting, community detection) but nothing here needs it.
"""
from __future__ import annotations

from collections import deque
from typing import Iterable


def adjacency(edges: Iterable[tuple[str, str]]) -> dict[str, list[str]]:
    """Group (source, target) pairs into a sorted adjacency map."""
    adj: dict[str, set[str]] = {}
    for source, target in edges:
        adj.setdefault(source, set()).add(target)
        adj.setdefault(target, set())
    return {k: sorted(v) for k, v in adj.items()}


def bfs(adj: dict[str, list[str]], start: str) -> dict[str, int]:
    """Hop distance from `start` to every reachable node (start itself = 0)."""
    if start not in adj:
        return {}
    depth = {start: 0}
    queue = deque([start])
    while queue:
        node = queue.popleft()
        for nxt in adj.get(node, ()):
            if nxt not in depth:
                depth[nxt] = depth[node] + 1
                queue.append(nxt)
    return depth


def reachable(adj: dict[str, list[str]], start: str) -> set[str]:
    return set(bfs(adj, start))


def reachable_from_any(adj: dict[str, list[str]], starts: Iterable[str]) -> dict[str, int]:
    """BFS from several entry points at once; the smallest hop count wins."""
    best: dict[str, int] = {}
    for start in starts:
        for node, depth in bfs(adj, start).items():
            if node not in best or depth < best[node]:
                best[node] = depth
    return best


def tarjan_scc(adj: dict[str, list[str]]) -> list[list[str]]:
    """Strongly connected components (iterative Tarjan, no recursion limit)."""
    index_of: dict[str, int] = {}
    low: dict[str, int] = {}
    on_stack: set[str] = set()
    stack: list[str] = []
    result: list[list[str]] = []
    counter = 0

    for root in sorted(adj):
        if root in index_of:
            continue
        work: list[tuple[str, int]] = [(root, 0)]
        while work:
            node, child_i = work.pop()
            if child_i == 0:
                index_of[node] = low[node] = counter
                counter += 1
                stack.append(node)
                on_stack.add(node)
            children = adj.get(node, [])
            recursed = False
            for i in range(child_i, len(children)):
                child = children[i]
                if child not in index_of:
                    work.append((node, i + 1))
                    work.append((child, 0))
                    recursed = True
                    break
                if child in on_stack:
                    low[node] = min(low[node], index_of[child])
            if recursed:
                continue
            if low[node] == index_of[node]:
                component = []
                while True:
                    popped = stack.pop()
                    on_stack.discard(popped)
                    component.append(popped)
                    if popped == node:
                        break
                result.append(sorted(component))
            if work:
                parent = work[-1][0]
                low[parent] = min(low[parent], low[node])
    return sorted(result, key=lambda c: (-len(c), c))


def find_cycles(adj: dict[str, list[str]], max_length: int = 6, limit: int = 100) -> list[list[str]]:
    """Simple cycles up to `max_length` hops, each reported once in canonical rotation.

    Bounded on purpose: an unbounded simple-cycle enumeration explodes on any
    real site, and a reviewer only needs the shortest loops.
    """
    found: dict[tuple[str, ...], list[str]] = {}
    nodes = sorted(adj)
    for start in nodes:
        stack: list[tuple[str, list[str]]] = [(start, [start])]
        while stack and len(found) < limit:
            node, path = stack.pop()
            for nxt in adj.get(node, ()):
                if nxt == start and len(path) > 1:
                    found.setdefault(_canonical(path), list(path))
                elif nxt not in path and len(path) < max_length and nxt >= start:
                    stack.append((nxt, path + [nxt]))
    cycles = sorted(found.values(), key=lambda c: (len(c), c))
    return cycles[:limit]


def _canonical(cycle: list[str]) -> tuple[str, ...]:
    smallest = min(range(len(cycle)), key=lambda i: cycle[i])
    rotated = cycle[smallest:] + cycle[:smallest]
    return tuple(rotated)


def shortest_path(adj: dict[str, list[str]], start: str, goal: str, max_hops: int = 12) -> list[str]:
    """Breadth-first path from start to goal; empty list when unreachable."""
    if start == goal:
        return [start]
    parent: dict[str, str] = {}
    queue = deque([(start, 0)])
    seen = {start}
    while queue:
        node, depth = queue.popleft()
        if depth >= max_hops:
            continue
        for nxt in adj.get(node, ()):
            if nxt in seen:
                continue
            seen.add(nxt)
            parent[nxt] = node
            if nxt == goal:
                path = [goal]
                while path[-1] != start:
                    path.append(parent[path[-1]])
                return list(reversed(path))
            queue.append((nxt, depth + 1))
    return []
