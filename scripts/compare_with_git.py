#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""Compare our output for random graphs with that of `git log --graph`.

Each graph is drawn with random options, and committed to a temporary
repository so that Git can draw it too. The output must be identical,
including colors and trailing spaces.

This needs Python 3 and the version of Git which graph.py was last updated to,
since other versions may draw graphs differently.
"""

import argparse
import io
import os
import random
import subprocess
import sys
import tempfile

from asciidag.graph import Graph
from asciidag.node import Node

MESSAGES = ['c{}', 'c{}\nbody', 'c{}\n\nbody\nmore']


def random_graph(rng):
    """Return a list of the parents of each commit, which are later in the list."""
    size = rng.choice([3, 5, 8, 12, 20, 35])
    root_chance = rng.choice([0.02, 0.1, 0.4])
    merge_chance = rng.choice([0.1, 0.4, 0.8])
    max_parents = rng.choice([2, 3, 6, 12])
    max_distance = rng.choice([3, 8, 40])
    graph = []
    for i in range(size):
        candidates = range(i + 1, min(size, i + 1 + max_distance))
        count = 1
        if rng.random() < root_chance:
            count = 0
        elif rng.random() < merge_chance:
            count = rng.randint(2, max_parents)
        graph.append(rng.sample(candidates, min(count, len(candidates))))
    return graph


def find_tips(graph):
    """Return the indices of commits which are not parents."""
    parents = set(parent for parents in graph for parent in parents)
    return [i for i in range(len(graph)) if i not in parents]


def draw(graph, messages, options):
    """Draw the graph with asciidag."""
    nodes = {}
    for i in reversed(range(len(graph))):
        nodes[i] = Node(messages[i], parents=[nodes[parent] for parent in graph[i]])
    output = io.StringIO()
    Graph(fh=output, **options).show_nodes([nodes[i] for i in find_tips(graph)])
    return output.getvalue()


def draw_with_git(run_git, graph, messages, options):
    """Draw the graph with Git."""
    stream = []
    for i in reversed(range(len(graph))):
        # Git shows the tips by date, so make earlier commits in the list newer.
        stream.append('reset refs/heads/tmp\n\ncommit refs/heads/tmp\nmark :{}\n'.format(i + 1))
        stream.append('committer A <a@example.com> {} +0000\n'.format(1500000000 - i * 60))
        stream.append('data {}\n{}\n'.format(len(messages[i]), messages[i]))
        stream.extend('{} :{}\n'.format('merge' if j else 'from', parent + 1) for j, parent in enumerate(graph[i]))
        stream.append('\n')
    stream.extend('get-mark :{}\n'.format(i + 1) for i in find_tips(graph))
    tips = run_git(['fast-import', '--quiet', '--force'], ''.join(stream)).split()
    args = ['log', '--graph', '--format=%B', '--color=' + ('always' if options['use_color'] else 'never')]
    if options['first_parent_only']:
        args.append('--first-parent')
    if options['no_graph_indent']:
        args.append('--no-graph-indent')
    if options['graph_max_lanes']:
        args.append('--graph-lane-limit={}'.format(options['graph_max_lanes']))
    return run_git(args + tips + ['--'])


def main():
    """Compare graphs until one differs."""
    parser = argparse.ArgumentParser(description=__doc__.partition('\n')[0])
    parser.add_argument('--git', default='git', help='Git executable to use')
    parser.add_argument('--count', type=int, default=1000, help='number of graphs')
    parser.add_argument('--seed', type=int, default=random.randrange(10 ** 6), help='to reproduce a failure')
    args = parser.parse_args()
    rng = random.Random(args.seed)

    with tempfile.TemporaryDirectory() as directory:
        env = dict(os.environ, GIT_DIR=directory, GIT_CONFIG_GLOBAL=os.devnull, GIT_CONFIG_NOSYSTEM='1')

        def run_git(arguments, stdin=''):
            return subprocess.run([args.git] + arguments, env=env, input=stdin.encode('utf-8'),
                                  stdout=subprocess.PIPE, check=True).stdout.decode('utf-8')

        run_git(['init', '--quiet', '--bare'])
        print('{} seed {}'.format(run_git(['--version']).strip(), args.seed))
        for _ in range(args.count):
            graph = random_graph(rng)
            messages = [rng.choice(MESSAGES).format(i) for i in range(len(graph))]
            options = {
                'use_color': rng.random() < 0.5,
                'first_parent_only': rng.random() < 0.2,
                'no_graph_indent': rng.random() < 0.2,
                'graph_max_lanes': rng.choice([0, 0, 0, 1, 2, 4]),
            }
            actual = draw(graph, messages, options)
            expected = draw_with_git(run_git, graph, messages, options)
            if actual != expected:
                sys.exit('Different output for {} with {}\nGit:\n{}\nasciidag:\n{}'.format(
                    graph, options, expected, actual))
    print('{} graphs are identical'.format(args.count))


if __name__ == '__main__':
    main()
