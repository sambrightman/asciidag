# -*- coding: utf-8 -*-
"""Ordering of nodes in a DAG."""

from __future__ import absolute_import, division, print_function, unicode_literals

from collections import defaultdict, deque


def walk_nodes(nodes, first_parent_only=False):
    """Iterate over nodes and their ancestors in breadth-first order, without duplicates."""
    seen = set()
    queue = deque(nodes)
    while queue:
        node = queue.popleft()
        if node in seen:
            continue
        seen.add(node)
        yield node
        queue.extend(list(node.parents)[:1] if first_parent_only else node.parents)


def sort_in_topological_order(nodes, interleave=False):  # noqa: C901
    """Iterate over nodes in topological order.

    This is Git's REV_SORT_IN_GRAPH_ORDER: lines of history are kept
    together, rather than being interleaved.

    Git has no equivalent of interleave, which uses a FIFO queue instead of
    a LIFO one.
    """
    in_degree = defaultdict(lambda: 0)

    # Mark them and clear the in-degree
    for node in nodes:
        in_degree[node] = 1

    # Update the in-degree
    for node in nodes:
        for parent in node.parents:
            if in_degree[parent] > 0:
                in_degree[parent] += 1

    # Find the tips
    #
    # Tips are nodes not reachable from any other node in the list
    #
    # The tips serve as a starting set for the work queue.
    tips = [node for node in nodes if in_degree[node] == 1]

    # The queue is LIFO but the initial tips need to be shown in the
    # order given.
    queue = deque(tips if interleave else reversed(tips))

    while queue:
        node = queue.popleft() if interleave else queue.pop()
        for parent in node.parents:
            if in_degree[parent] == 0:
                continue
            # Parents are only enqueued for emission when all their
            # children have been emitted thereby guaranteeing
            # topological order.
            in_degree[parent] -= 1
            if in_degree[parent] == 1:
                queue.append(parent)
        # All children of node have already been emitted. We can emit it
        # now.
        in_degree[node] = 0
        yield node

    # Git cannot have cycles, but we can be given them.
    if any(in_degree.values()):
        raise ValueError('nodes contain a cycle')
