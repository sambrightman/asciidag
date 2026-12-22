# -*- coding: utf-8 -*-
"""Tests of the graph module which do not come from Git."""

from __future__ import absolute_import, division, print_function, unicode_literals

import unittest
from io import StringIO

import backfill  # noqa: F401 pylint: disable=unused-import
from asciidag.graph import Graph
from asciidag.node import Node


def draw(tips, **kwargs):
    """Return the graph of the nodes, without color or trailing spaces."""
    output = StringIO()
    Graph(fh=output, use_color=False, **kwargs).show_nodes(tips)
    return '\n'.join(line.rstrip(' ') for line in output.getvalue().split('\n'))


class TestGraph(unittest.TestCase):
    """Tests the graph module."""

    maxDiff = None

    def test_octopus_with_reordered_parents(self):
        """Test the nodes from issue #6."""
        node_a, node_b, node_c = Node('A'), Node('B'), Node('C')
        node_d = Node('D', parents=[node_a, node_b, node_c])
        tip = Node('E', parents=[
            Node('F', parents=[node_c, node_d]),
            Node('G', parents=[Node('H', parents=[node_d]), node_d]),
        ])
        self.assertEqual(r"""*   E
|\
| *   G
| |\
| * | H
| |/
* | F
|\|
| *-.   D
| |\ \
| |_|/
|/| |
* | | C
 / /
| * B
* A
""", draw([tip]))

    def test_large_octopus(self):
        """Test the nodes from issue #10."""
        roots = [Node('N{0}'.format(i)) for i in range(1, 27)]
        n27 = Node('N27', parents=roots)
        n30 = Node('N30', parents=[Node('N28', parents=[n27]), Node('N29', parents=[n27])])
        merges = []
        for i in (31, 34, 37):
            first = Node('N{0}'.format(i), parents=[n30])
            second = Node('N{0}'.format(i + 1), parents=[first])
            merges.append(Node('N{0}'.format(i + 2), parents=[second, first]))
        n40 = Node('N40', parents=roots + merges)
        lines = draw([Node('N41', parents=[n40, n27])]).splitlines()
        shown = [line.split()[-1] for line in lines if '*' in line]
        self.assertEqual(sorted('N{0}'.format(i) for i in range(1, 42)), sorted(shown))

    def test_multiline_items(self):
        """Test that lines after the first are prefixed with the graph."""
        root = Node('root\nbody')
        tip = Node('tip\n', parents=[Node('left\n\nbody', parents=[root]), Node('right', parents=[root])])
        self.assertEqual(r"""*   tip
|\
| |
| * right
* | left
|/
|   body
* root
  body
""", draw([tip]))

    def test_non_string_items(self):
        """Test that items are converted to strings."""
        tip = Node(1, parents=[Node(None), Node(('a', 2.5)), Node('b')])
        self.assertEqual(r"""*-.   1
|\ \
| | * b
| * {0}
* None
""".format(('a', 2.5)), draw([tip]))

    def test_interleave(self):
        """Test that parallel branches can be interleaved, unlike in Git."""
        root = Node('root')
        tip = Node('tip', parents=[
            Node('a1', parents=[Node('a2', parents=[root])]),
            Node('b1', parents=[Node('b2', parents=[root])]),
        ])
        self.assertEqual(r"""*   tip
|\
| * b1
| * b2
* | a1
* | a2
|/
* root
""", draw([tip]))
        self.assertEqual(r"""*   tip
|\
* | a1
| * b1
* | a2
| * b2
|/
* root
""", draw([tip], interleave=True))

    def test_many_paths(self):
        """Test that nodes are only walked once, and without recursion."""
        tip = Node('root')
        for _ in range(2000):
            tip = Node('merge', parents=[Node('left', parents=[tip]), Node('right', parents=[tip])])
        self.assertEqual(2000, draw([tip]).count('merge'))

    def test_cycle(self):
        """Test that cycles are reported."""
        node = Node('node')
        node.parents = [Node('parent', parents=[node])]
        with self.assertRaises(ValueError):
            draw([Node('tip', parents=[node])])


if __name__ == '__main__':
    unittest.main()
