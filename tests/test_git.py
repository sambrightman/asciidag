# -*- coding: utf-8 -*-
"""Tests ported from Git's own tests of `git log --graph`, as of Git 2.98.

The expected output is copied from Git. Tests are named after Git's, and the
nodes have the parents that the commits have after running Git's setup (and
history simplification, if any). Tests of features that we do not have are
skipped, and pass the arguments that such a feature might use. Tests of diffs,
signatures and command-line parsing are omitted, since they are not about graphs.

With pytest, use `-m git` to select these tests or `-m asciidag` for the others.
"""

from __future__ import absolute_import, division, print_function, unicode_literals

import re
import unittest
from io import StringIO

import backfill  # noqa: F401 pylint: disable=unused-import
from asciidag import color
from asciidag.graph import Graph
from asciidag.node import Node

COLOR_NAMES = ['RED', 'GREEN', 'YELLOW', 'BLUE', 'MAGENTA', 'CYAN', 'RESET']


def parse_nodes(text):
    """Create nodes by name from lines of `name: parent, parent`, parents first."""
    nodes = {}
    for line in text.strip().splitlines():
        name, _, parents = line.partition(':')
        nodes[name] = Node(name, parents=[nodes[parent.strip()] for parent in parents.split(',') if parent.strip()])
    return nodes


def decode_color(text):
    """Replace color codes with names, like Git's test_decode_color."""
    for name in COLOR_NAMES:
        text = text.replace(getattr(color, 'COLOR_' + name), '<{0}>'.format(name))
    return text


class GitTestCase(unittest.TestCase):
    """Compares graphs with the expected output from Git."""

    maxDiff = None
    from_git = True  # see conftest.py

    def check_graph(self, nodes, tips, expected, colors=None, date_order=False, description='', items=None, **kwargs):
        """Check the graph of some comma-separated tips.

        We have no dates, so for Git tests which use --date-order the order of
        the nodes comes from the expected output.
        """
        nodes = parse_nodes(nodes)
        for node in nodes.values():
            node.item = (items or {}).get(node.item, node.item) + description
        output = StringIO()
        if colors is not None:
            kwargs['column_colors'] = [getattr(color, 'COLOR_' + name) for name in colors.split(', ') + ['RESET']]
        graph = Graph(fh=output, use_color=colors is not None, **kwargs)
        if date_order:
            plain = re.sub(r'<[A-Z]+>', '', expected)
            names = re.findall(r'^[ |/\\_]*\*[-.]*[ |/\\]*(.+)$', plain, flags=re.MULTILINE)
            graph._show_sorted_nodes([nodes[name] for name in names])  # pylint: disable=protected-access
        else:
            graph.show_nodes([nodes[tip] for tip in tips.split(', ')])
        actual = re.sub(r' *$', '', decode_color(output.getvalue()), flags=re.MULTILINE)
        self.assertEqual(expected.lstrip('\n'), actual)


LOG = """
initial:
second: initial
third: second
fourth: third
fifth: fourth
sixth: fifth
Second: sixth
side-1: third
side-2: side-1
Merge branch 'side': Second, side-2
tangle-a: second
Merge branch 'main' (early part) into tangle: tangle-a, fifth
Merge branch 'side' (early part) into tangle: Merge branch 'main' (early part) into tangle, side-1
Merge branch 'tangle': Merge branch 'side', Merge branch 'side' (early part) into tangle
reach: Merge branch 'tangle'
octopus-a: Merge branch 'tangle'
octopus-b: Merge branch 'tangle'
seventh: Merge branch 'tangle'
Merge tags 'octopus-a' and 'octopus-b': seventh, octopus-a, octopus-b
Merge tag 'reach': Merge tags 'octopus-a' and 'octopus-b', reach
"""

OCTOPUS = """
initial:
1: initial
2: initial
3: initial
4: initial
octopus-merge: 1, 2, 3, 4
after-merge: octopus-merge
left: 1
after-4: 4
after-initial: initial
"""

SKEWED = """
A:
B: A
C: A
D: A
E: B, C, D
F: D
G: E, F
H: B, G
0_A:
0_B: 0_A
0_C: 0_A
0_D: 0_C
0_E: 0_A
0_F: 0_A, 0_C, 0_E
0_G: 0_A, 0_E
0_H: 0_A, 0_B, 0_D, 0_F, 0_G
1_A:
1_B: 1_A
1_C: 1_B
1_D: 1_B
1_E: 1_C, 1_D
1_F: 1_A
1_G: 1_E, 1_F
1_H: 1_C, 1_G
2_A:
2_B: 2_A
2_C: 2_B
2_D: 2_A
2_E: 2_D
2_F: 2_D
2_G: 2_E, 2_F
2_H: 2_G, 2_B
2_J: 2_E, 2_H
2_K: 2_C, 2_J
3_A:
3_B: 3_A
3_C: 3_B
3_D: 3_B
3_E: 3_C, 3_D
3_F: 3_A, 3_E
3_G: 3_D
3_H: 3_F, 3_G
3_J: 3_A, 3_H
4_A:
4_B: 4_A
4_C: 4_B
4_D: 4_A
4_E: 4_B, 4_D
4_F: 4_A, 4_E
4_G: 4_F, 4_C
4_H: 4_A, 4_G
5_A:
5_B: 5_A
5_C: 5_A
5_D: 5_A
5_E: 5_B, 5_C, 5_D
5_F: 5_C
5_G: 5_B, 5_E, 5_F
5_H: 5_D, 5_G
6_A:
6_B: 6_A
6_C: 6_B
6_D: 6_A
6_E: 6_B
6_F: 6_C, 6_D
6_G: 6_A
6_H: 6_E, 6_G
6_I: 6_C, 6_D
7_A:
7_B: 7_A
7_C: 7_B
7_D: 7_A
7_E: 7_D
7_F: 7_B
7_G: 7_F
7_H: 7_D
7_I: 7_A
7_J: 7_F
7_M1: 7_C, 7_E
7_M2: 7_G, 7_H
7_M3: 7_I, 7_J
7_M4: 7_C, 7_E, 7_G
8_root:
8_A: 8_root
8_B: 8_root
8_C: 8_root
8_D: 8_root
8_M: 8_A, 8_B, 8_C
8_TOP: 8_A, 8_B, 8_M
8_M4: 8_A, 8_B, 8_C, 8_D
8_TOP4: 8_A, 8_B, 8_M4
"""

INDENT = """
1_A:
2_A:
2_B: 2_A
3_A:
4_A:
4_B: 4_A
5_A:
5_B: 5_A
7_A:
7_B: 7_A
8_A:
9_A:
10_A:
11_A:
12_A:
13_A:
11_octopus: 11_A, 12_A, 13_A
16_A:
16_B: 16_A
17_A:
18_A:
19_A:
20_A:
18_octopus: 18_A, 19_A, 20_A
21_A:
22_A:
21_merge: 21_A, 22_A
35_A:
35_B: 35_A
36_A:
37_A:
35_octopus: 35_B, 36_A, 37_A
38_A:
38_B: 38_A
39_A:
40_A:
40_B: 40_A
38_octopus: 38_B, 39_A, 40_B
41_A:
41_B: 41_A
42_A:
42_B: 42_A
43_A:
43_B: 43_A
41_octopus: 41_B, 42_B, 43_B
23_B:
24_A:
A (visual root):
B (child of filtered):
D (last):
44_C:
45_C:
46_A:
28_A:
28_B: 28_A
28_C: 28_B
29_A:
29_B: 29_A
30_A:
30_B: 30_A
30_C: 30_B
31_A: 30_A
31_B: 31_A
32_A: 30_B
32_B: 32_A
30_D: 30_C, 31_B, 32_B
30_E: 30_D
32_C: 32_B
32_D: 32_C
30_F: 30_E, 32_D
30_G: 30_F
54_B:
54_C: 54_B
55_A:
56_keep_A:
56_keep_B: 56_keep_A
57_keep_A:
50_A:
51_A: 50_A
51_B: 51_A
50_B: 50_A, 51_B
52_A:
53_A: 52_A
53_B: 53_A
52_B: 52_A, 53_B
58_A:
58_B: 58_A
59_A:
60_A:
61_A:
62_A:
63_A:
64_A:
65_A:
66_A:
67_A:
70_A:
71_A: 70_A
72_A:
72_merge: 72_A, 70_A
"""

SIMPLIFY = """
A1:
A2: A1
A3: A2
B1: A1
B2: B1
C1: A2
C2: C1
A4: A3, B2, C2
A5: A4
C3: C2
C4: C3
A6: A5, C4
A7: A6
"""


class TestLog(GitTestCase):
    """Tests from t/t4202-log.sh."""

    def test_simple(self):
        """Test 'simple log --graph'."""
        self.check_graph(LOG, 'Second', r"""
* Second
* sixth
* fifth
* fourth
* third
* second
* initial
""")

    @unittest.skip('line_prefix is not supported')
    def test_line_prefix(self):
        """Test 'simple log --graph --line-prefix="123 "'."""
        self.check_graph(LOG, 'Second', r"""
123 * Second
123 * sixth
123 * fifth
123 * fourth
123 * third
123 * second
123 * initial
""", line_prefix='123 ')

    @unittest.skip('line_prefix is not supported')
    def test_merge_line_prefix(self):
        """Test 'log --graph --line-prefix="| | | " with merge'."""
        self.check_graph(LOG, "Merge branch 'side'", r"""
| | | *   Merge branch 'side'
| | | |\
| | | | * side-2
| | | | * side-1
| | | * | Second
| | | * | sixth
| | | * | fifth
| | | * | fourth
| | | |/
| | | * third
| | | * second
| | | * initial
""", line_prefix='| | | ')

    def test_merge(self):
        """Test 'log --graph with merge'."""
        self.check_graph(LOG, "Merge branch 'side'", r"""
*   Merge branch 'side'
|\
| * side-2
| * side-1
* | Second
* | sixth
* | fifth
* | fourth
|/
* third
* second
* initial
""")

    def test_merge_colors(self):
        """Test 'log --graph with merge with log.graphColors'."""
        self.check_graph(LOG, "Merge branch 'side'", r"""
*   Merge branch 'side'
<BLUE>|<RESET><CYAN>\<RESET>
<BLUE>|<RESET> * side-2
<BLUE>|<RESET> * side-1
* <CYAN>|<RESET> Second
* <CYAN>|<RESET> sixth
* <CYAN>|<RESET> fifth
* <CYAN>|<RESET> fourth
<CYAN>|<RESET><CYAN>/<RESET>
* third
* second
* initial
""", colors='BLUE, CYAN, RED')

    def test_tangled(self):
        """Test 'log --graph with merge, after setting up more tangled history'."""
        self.check_graph(LOG, "Merge tag 'reach'", r"""
*   Merge tag 'reach'
|\
| \
|  \
*-. \   Merge tags 'octopus-a' and 'octopus-b'
|\ \ \
* | | | seventh
| | * | octopus-b
| |/ /
|/| |
| * | octopus-a
|/ /
| * reach
|/
*   Merge branch 'tangle'
|\
| *   Merge branch 'side' (early part) into tangle
| |\
| * \   Merge branch 'main' (early part) into tangle
| |\ \
| * | | tangle-a
* | | |   Merge branch 'side'
|\ \ \ \
| * | | | side-2
| | |_|/
| |/| |
| * | | side-1
* | | | Second
* | | | sixth
| |_|/
|/| |
* | | fifth
* | | fourth
|/ /
* / third
|/
* second
* initial
""", date_order=True)

    def test_full_output(self):
        """Test 'log --graph with full output'."""
        items = {}
        for name, commit in [
                ("Merge branch 'side'", 'main\nMerge: A B'), ('side-2', 'tags/side-2'), ('side-1', 'tags/side-1'),
                ('Second', 'main~1'), ('sixth', 'main~2'), ('fifth', 'main~3'), ('fourth', 'main~4'),
                ('third', 'tags/side-1~1'), ('second', 'tags/side-1~2'), ('initial', 'tags/side-1~3')]:
            items[name] = 'commit {0}\nAuthor: A U Thor <author@example.com>\n\n    {1}\n'.format(commit, name)
        # The last commit is not followed by a separator.
        items['initial'] = items['initial'].rstrip('\n')
        self.check_graph(LOG, "Merge branch 'side'", r"""
*   commit main
|\  Merge: A B
| | Author: A U Thor <author@example.com>
| |
| |     Merge branch 'side'
| |
| * commit tags/side-2
| | Author: A U Thor <author@example.com>
| |
| |     side-2
| |
| * commit tags/side-1
| | Author: A U Thor <author@example.com>
| |
| |     side-1
| |
* | commit main~1
| | Author: A U Thor <author@example.com>
| |
| |     Second
| |
* | commit main~2
| | Author: A U Thor <author@example.com>
| |
| |     sixth
| |
* | commit main~3
| | Author: A U Thor <author@example.com>
| |
| |     fifth
| |
* | commit main~4
|/  Author: A U Thor <author@example.com>
|
|       fourth
|
* commit tags/side-1~1
| Author: A U Thor <author@example.com>
|
|     third
|
* commit tags/side-1~2
| Author: A U Thor <author@example.com>
|
|     second
|
* commit tags/side-1~3
  Author: A U Thor <author@example.com>

      initial
""", items=items)


class TestLogGraphOctopus(GitTestCase):
    """Tests from t/t4214-log-graph-octopus.sh."""

    def test_tricky_octopus_merge_no_color(self):
        """Test 'log --graph with tricky octopus merge, no color'."""
        self.check_graph(OCTOPUS, '', r"""
* left
| *-.   octopus-merge
|/|\ \
| | | * 4
| | * | 3
| | |/
| * / 2
| |/
* / 1
|/
* initial
""", date_order=True)

    def test_tricky_octopus_merge_with_colors(self):
        """Test 'log --graph with tricky octopus merge with colors'."""
        self.check_graph(OCTOPUS, '', r"""
* left
<RED>|<RESET> *<MAGENTA>-<RESET><MAGENTA>.<RESET>   octopus-merge
<RED>|<RESET><RED>/<RESET><YELLOW>|<RESET><BLUE>\<RESET> <MAGENTA>\<RESET>
<RED>|<RESET> <YELLOW>|<RESET> <BLUE>|<RESET> * 4
<RED>|<RESET> <YELLOW>|<RESET> * <MAGENTA>|<RESET> 3
<RED>|<RESET> <YELLOW>|<RESET> <MAGENTA>|<RESET><MAGENTA>/<RESET>
<RED>|<RESET> * <MAGENTA>/<RESET> 2
<RED>|<RESET> <MAGENTA>|<RESET><MAGENTA>/<RESET>
* <MAGENTA>/<RESET> 1
<MAGENTA>|<RESET><MAGENTA>/<RESET>
* initial
""", colors='RED, GREEN, YELLOW, BLUE, MAGENTA, CYAN', date_order=True)

    def test_normal_octopus_merge_no_color(self):
        """Test 'log --graph with normal octopus merge, no color'."""
        self.check_graph(OCTOPUS, '', r"""
*---.   octopus-merge
|\ \ \
| | | * 4
| | * | 3
| | |/
| * / 2
| |/
* / 1
|/
* initial
""", date_order=True)

    def test_normal_octopus_merge_with_colors(self):
        """Test 'log --graph with normal octopus merge with colors'."""
        self.check_graph(OCTOPUS, '', r"""
*<YELLOW>-<RESET><YELLOW>-<RESET><BLUE>-<RESET><BLUE>.<RESET>   octopus-merge
<RED>|<RESET><GREEN>\<RESET> <YELLOW>\<RESET> <BLUE>\<RESET>
<RED>|<RESET> <GREEN>|<RESET> <YELLOW>|<RESET> * 4
<RED>|<RESET> <GREEN>|<RESET> * <BLUE>|<RESET> 3
<RED>|<RESET> <GREEN>|<RESET> <BLUE>|<RESET><BLUE>/<RESET>
<RED>|<RESET> * <BLUE>/<RESET> 2
<RED>|<RESET> <BLUE>|<RESET><BLUE>/<RESET>
* <BLUE>/<RESET> 1
<BLUE>|<RESET><BLUE>/<RESET>
* initial
""", colors='RED, GREEN, YELLOW, BLUE, MAGENTA, CYAN', date_order=True)

    def test_normal_octopus_merge_and_child_no_color(self):
        """Test 'log --graph with normal octopus merge and child, no color'."""
        self.check_graph(OCTOPUS, '', r"""
* after-merge
*---.   octopus-merge
|\ \ \
| | | * 4
| | * | 3
| | |/
| * / 2
| |/
* / 1
|/
* initial
""", date_order=True)

    def test_normal_octopus_and_child_merge_with_colors(self):
        """Test 'log --graph with normal octopus and child merge with colors'."""
        self.check_graph(OCTOPUS, '', r"""
* after-merge
*<BLUE>-<RESET><BLUE>-<RESET><MAGENTA>-<RESET><MAGENTA>.<RESET>   octopus-merge
<GREEN>|<RESET><YELLOW>\<RESET> <BLUE>\<RESET> <MAGENTA>\<RESET>
<GREEN>|<RESET> <YELLOW>|<RESET> <BLUE>|<RESET> * 4
<GREEN>|<RESET> <YELLOW>|<RESET> * <MAGENTA>|<RESET> 3
<GREEN>|<RESET> <YELLOW>|<RESET> <MAGENTA>|<RESET><MAGENTA>/<RESET>
<GREEN>|<RESET> * <MAGENTA>/<RESET> 2
<GREEN>|<RESET> <MAGENTA>|<RESET><MAGENTA>/<RESET>
* <MAGENTA>/<RESET> 1
<MAGENTA>|<RESET><MAGENTA>/<RESET>
* initial
""", colors='RED, GREEN, YELLOW, BLUE, MAGENTA, CYAN', date_order=True)

    def test_tricky_octopus_merge_and_its_child_no_color(self):
        """Test 'log --graph with tricky octopus merge and its child, no color'."""
        self.check_graph(OCTOPUS, '', r"""
* left
| * after-merge
| *-.   octopus-merge
|/|\ \
| | | * 4
| | * | 3
| | |/
| * / 2
| |/
* / 1
|/
* initial
""", date_order=True)

    def test_tricky_octopus_merge_and_its_child_with_colors(self):
        """Test 'log --graph with tricky octopus merge and its child with colors'."""
        self.check_graph(OCTOPUS, '', r"""
* left
<RED>|<RESET> * after-merge
<RED>|<RESET> *<CYAN>-<RESET><CYAN>.<RESET>   octopus-merge
<RED>|<RESET><RED>/<RESET><BLUE>|<RESET><MAGENTA>\<RESET> <CYAN>\<RESET>
<RED>|<RESET> <BLUE>|<RESET> <MAGENTA>|<RESET> * 4
<RED>|<RESET> <BLUE>|<RESET> * <CYAN>|<RESET> 3
<RED>|<RESET> <BLUE>|<RESET> <CYAN>|<RESET><CYAN>/<RESET>
<RED>|<RESET> * <CYAN>/<RESET> 2
<RED>|<RESET> <CYAN>|<RESET><CYAN>/<RESET>
* <CYAN>/<RESET> 1
<CYAN>|<RESET><CYAN>/<RESET>
* initial
""", colors='RED, GREEN, YELLOW, BLUE, MAGENTA, CYAN', date_order=True)

    def test_crossover_in_octopus_merge_no_color(self):
        """Test 'log --graph with crossover in octopus merge, no color'."""
        self.check_graph(OCTOPUS, '', r"""
* after-4
| *---.   octopus-merge
| |\ \ \
| |_|_|/
|/| | |
* | | | 4
| | | * 3
| |_|/
|/| |
| | * 2
| |/
|/|
| * 1
|/
* initial
""", date_order=True)

    def test_crossover_in_octopus_merge_with_colors(self):
        """Test 'log --graph with crossover in octopus merge with colors'."""
        self.check_graph(OCTOPUS, '', r"""
* after-4
<RED>|<RESET> *<BLUE>-<RESET><BLUE>-<RESET><RED>-<RESET><RED>.<RESET>   octopus-merge
<RED>|<RESET> <GREEN>|<RESET><YELLOW>\<RESET> <BLUE>\<RESET> <RED>\<RESET>
<RED>|<RESET> <GREEN>|<RESET><RED>_<RESET><YELLOW>|<RESET><RED>_<RESET><BLUE>|<RESET><RED>/<RESET>
<RED>|<RESET><RED>/<RESET><GREEN>|<RESET> <YELLOW>|<RESET> <BLUE>|<RESET>
* <GREEN>|<RESET> <YELLOW>|<RESET> <BLUE>|<RESET> 4
<MAGENTA>|<RESET> <GREEN>|<RESET> <YELLOW>|<RESET> * 3
<MAGENTA>|<RESET> <GREEN>|<RESET><MAGENTA>_<RESET><YELLOW>|<RESET><MAGENTA>/<RESET>
<MAGENTA>|<RESET><MAGENTA>/<RESET><GREEN>|<RESET> <YELLOW>|<RESET>
<MAGENTA>|<RESET> <GREEN>|<RESET> * 2
<MAGENTA>|<RESET> <GREEN>|<RESET><MAGENTA>/<RESET>
<MAGENTA>|<RESET><MAGENTA>/<RESET><GREEN>|<RESET>
<MAGENTA>|<RESET> * 1
<MAGENTA>|<RESET><MAGENTA>/<RESET>
* initial
""", colors='RED, GREEN, YELLOW, BLUE, MAGENTA, CYAN', date_order=True)

    def test_crossover_in_octopus_merge_and_its_child_no_color(self):
        """Test 'log --graph with crossover in octopus merge and its child, no color'."""
        self.check_graph(OCTOPUS, '', r"""
* after-4
| * after-merge
| *---.   octopus-merge
| |\ \ \
| |_|_|/
|/| | |
* | | | 4
| | | * 3
| |_|/
|/| |
| | * 2
| |/
|/|
| * 1
|/
* initial
""", date_order=True)

    def test_crossover_in_octopus_merge_and_its_child_with_colors(self):
        """Test 'log --graph with crossover in octopus merge and its child with colors'."""
        self.check_graph(OCTOPUS, '', r"""
* after-4
<RED>|<RESET> * after-merge
<RED>|<RESET> *<MAGENTA>-<RESET><MAGENTA>-<RESET><RED>-<RESET><RED>.<RESET>   octopus-merge
<RED>|<RESET> <YELLOW>|<RESET><BLUE>\<RESET> <MAGENTA>\<RESET> <RED>\<RESET>
<RED>|<RESET> <YELLOW>|<RESET><RED>_<RESET><BLUE>|<RESET><RED>_<RESET><MAGENTA>|<RESET><RED>/<RESET>
<RED>|<RESET><RED>/<RESET><YELLOW>|<RESET> <BLUE>|<RESET> <MAGENTA>|<RESET>
* <YELLOW>|<RESET> <BLUE>|<RESET> <MAGENTA>|<RESET> 4
<CYAN>|<RESET> <YELLOW>|<RESET> <BLUE>|<RESET> * 3
<CYAN>|<RESET> <YELLOW>|<RESET><CYAN>_<RESET><BLUE>|<RESET><CYAN>/<RESET>
<CYAN>|<RESET><CYAN>/<RESET><YELLOW>|<RESET> <BLUE>|<RESET>
<CYAN>|<RESET> <YELLOW>|<RESET> * 2
<CYAN>|<RESET> <YELLOW>|<RESET><CYAN>/<RESET>
<CYAN>|<RESET><CYAN>/<RESET><YELLOW>|<RESET>
<CYAN>|<RESET> * 1
<CYAN>|<RESET><CYAN>/<RESET>
* initial
""", colors='RED, GREEN, YELLOW, BLUE, MAGENTA, CYAN', date_order=True)

    def test_unrelated_commit_and_octopus_tip_no_color(self):
        """Test 'log --graph with unrelated commit and octopus tip, no color'."""
        self.check_graph(OCTOPUS, '', r"""
* after-initial
| *---.   octopus-merge
| |\ \ \
| | | | * 4
| |_|_|/
|/| | |
| | | * 3
| |_|/
|/| |
| | * 2
| |/
|/|
| * 1
|/
* initial
""", date_order=True)

    def test_unrelated_commit_and_octopus_tip_with_colors(self):
        """Test 'log --graph with unrelated commit and octopus tip with colors'."""
        self.check_graph(OCTOPUS, '', r"""
* after-initial
<RED>|<RESET> *<BLUE>-<RESET><BLUE>-<RESET><MAGENTA>-<RESET><MAGENTA>.<RESET>   octopus-merge
<RED>|<RESET> <GREEN>|<RESET><YELLOW>\<RESET> <BLUE>\<RESET> <MAGENTA>\<RESET>
<RED>|<RESET> <GREEN>|<RESET> <YELLOW>|<RESET> <BLUE>|<RESET> * 4
<RED>|<RESET> <GREEN>|<RESET><RED>_<RESET><YELLOW>|<RESET><RED>_<RESET><BLUE>|<RESET><RED>/<RESET>
<RED>|<RESET><RED>/<RESET><GREEN>|<RESET> <YELLOW>|<RESET> <BLUE>|<RESET>
<RED>|<RESET> <GREEN>|<RESET> <YELLOW>|<RESET> * 3
<RED>|<RESET> <GREEN>|<RESET><RED>_<RESET><YELLOW>|<RESET><RED>/<RESET>
<RED>|<RESET><RED>/<RESET><GREEN>|<RESET> <YELLOW>|<RESET>
<RED>|<RESET> <GREEN>|<RESET> * 2
<RED>|<RESET> <GREEN>|<RESET><RED>/<RESET>
<RED>|<RESET><RED>/<RESET><GREEN>|<RESET>
<RED>|<RESET> * 1
<RED>|<RESET><RED>/<RESET>
* initial
""", colors='RED, GREEN, YELLOW, BLUE, MAGENTA, CYAN', date_order=True)

    def test_unrelated_commit_and_octopus_child_no_color(self):
        """Test 'log --graph with unrelated commit and octopus child, no color'."""
        self.check_graph(OCTOPUS, '', r"""
* after-initial
| * after-merge
| *---.   octopus-merge
| |\ \ \
| | | | * 4
| |_|_|/
|/| | |
| | | * 3
| |_|/
|/| |
| | * 2
| |/
|/|
| * 1
|/
* initial
""", date_order=True)

    def test_unrelated_commit_and_octopus_child_with_colors(self):
        """Test 'log --graph with unrelated commit and octopus child with colors'."""
        self.check_graph(OCTOPUS, '', r"""
* after-initial
<RED>|<RESET> * after-merge
<RED>|<RESET> *<MAGENTA>-<RESET><MAGENTA>-<RESET><CYAN>-<RESET><CYAN>.<RESET>   octopus-merge
<RED>|<RESET> <YELLOW>|<RESET><BLUE>\<RESET> <MAGENTA>\<RESET> <CYAN>\<RESET>
<RED>|<RESET> <YELLOW>|<RESET> <BLUE>|<RESET> <MAGENTA>|<RESET> * 4
<RED>|<RESET> <YELLOW>|<RESET><RED>_<RESET><BLUE>|<RESET><RED>_<RESET><MAGENTA>|<RESET><RED>/<RESET>
<RED>|<RESET><RED>/<RESET><YELLOW>|<RESET> <BLUE>|<RESET> <MAGENTA>|<RESET>
<RED>|<RESET> <YELLOW>|<RESET> <BLUE>|<RESET> * 3
<RED>|<RESET> <YELLOW>|<RESET><RED>_<RESET><BLUE>|<RESET><RED>/<RESET>
<RED>|<RESET><RED>/<RESET><YELLOW>|<RESET> <BLUE>|<RESET>
<RED>|<RESET> <YELLOW>|<RESET> * 2
<RED>|<RESET> <YELLOW>|<RESET><RED>/<RESET>
<RED>|<RESET><RED>/<RESET><YELLOW>|<RESET>
<RED>|<RESET> * 1
<RED>|<RESET><RED>/<RESET>
* initial
""", colors='RED, GREEN, YELLOW, BLUE, MAGENTA, CYAN', date_order=True)


class TestLogSkewedMerges(GitTestCase):
    """Tests from t/t4215-log-skewed-merges.sh."""

    def test_merge_fusing_with_its_left_and_right_neighbors(self):
        """Test 'log --graph with merge fusing with its left and right neighbors'."""
        self.check_graph(SKEWED, 'H', r"""
*   H
|\
| *   G
| |\
| | * F
| * | E
|/|\|
| | * D
| * | C
| |/
* / B
|/
* A
""")

    def test_left_skewed_merge(self):
        """Test 'log --graph with left-skewed merge'."""
        self.check_graph(SKEWED, '0_H', r"""
*-----.   0_H
|\ \ \ \
| | | | * 0_G
| |_|_|/|
|/| | | |
| | | * | 0_F
| |_|/|\|
|/| | | |
| | | | * 0_E
| |_|_|/
|/| | |
| | * | 0_D
| | |/
| | * 0_C
| |/
|/|
| * 0_B
|/
* 0_A
""")

    def test_nested_left_skewed_merge(self):
        """Test 'log --graph with nested left-skewed merge'."""
        self.check_graph(SKEWED, '1_H', r"""
*   1_H
|\
| *   1_G
| |\
| | * 1_F
| * | 1_E
|/| |
| * | 1_D
* | | 1_C
|/ /
* / 1_B
|/
* 1_A
""")

    def test_nested_left_skewed_merge_following_normal_merge(self):
        """Test 'log --graph with nested left-skewed merge following normal merge'."""
        self.check_graph(SKEWED, '2_K', r"""
*   2_K
|\
| *   2_J
| |\
| | *   2_H
| | |\
| | * | 2_G
| |/| |
| | * | 2_F
| * | | 2_E
| |/ /
| * | 2_D
* | | 2_C
| |/
|/|
* | 2_B
|/
* 2_A
""")

    def test_nested_right_skewed_merge_following_left_skewed_merge(self):
        """Test 'log --graph with nested right-skewed merge following left-skewed merge'."""
        self.check_graph(SKEWED, '3_J', r"""
*   3_J
|\
| *   3_H
| |\
| | * 3_G
| * | 3_F
|/| |
| * | 3_E
| |\|
| | * 3_D
| * | 3_C
| |/
| * 3_B
|/
* 3_A
""")

    def test_right_skewed_merge_following_a_left_skewed_one(self):
        """Test 'log --graph with right-skewed merge following a left-skewed one'."""
        self.check_graph(SKEWED, '', r"""
*   4_H
|\
| *   4_G
| |\
| * | 4_F
|/| |
| * |   4_E
| |\ \
| | * | 4_D
| |/ /
|/| |
| | * 4_C
| |/
| * 4_B
|/
* 4_A
""", date_order=True)

    def test_octopus_merge_with_column_joining_its_penultimate_parent(self):
        """Test 'log --graph with octopus merge with column joining its penultimate parent'."""
        self.check_graph(SKEWED, '5_H', r"""
*   5_H
|\
| *-.   5_G
| |\ \
| | | * 5_F
| | * |   5_E
| |/|\ \
| |_|/ /
|/| | /
| | |/
* | | 5_D
| | * 5_C
| |/
|/|
| * 5_B
|/
* 5_A
""")

    def test_multiple_tips(self):
        """Test 'log --graph with multiple tips'."""
        self.check_graph(SKEWED, '6_I, 6_H, 6_F', r"""
*   6_I
|\
| | *   6_H
| | |\
| | | * 6_G
| | * | 6_E
| | | | * 6_F
| |_|_|/|
|/| | |/
| | |/|
| |/| |
| * | | 6_D
| | |/
| |/|
* | | 6_C
| |/
|/|
* | 6_B
|/
* 6_A
""")

    def test_multiple_tips_and_colors(self):
        """Test 'log --graph with multiple tips and colors'."""
        self.check_graph(SKEWED, '', r"""
*   6_I
<RED>|<RESET><GREEN>\<RESET>
<RED>|<RESET> <GREEN>|<RESET> *   6_H
<RED>|<RESET> <GREEN>|<RESET> <YELLOW>|<RESET><BLUE>\<RESET>
<RED>|<RESET> <GREEN>|<RESET> <YELLOW>|<RESET> * 6_G
<RED>|<RESET> <GREEN>|<RESET> <YELLOW>|<RESET> <BLUE>|<RESET> * 6_F
<RED>|<RESET> <GREEN>|<RESET><RED>_<RESET><YELLOW>|<RESET><RED>_<RESET><BLUE>|<RESET><RED>/<RESET><GREEN>|<RESET>
<RED>|<RESET><RED>/<RESET><GREEN>|<RESET> <YELLOW>|<RESET> <BLUE>|<RESET><GREEN>/<RESET>
<RED>|<RESET> <GREEN>|<RESET> <YELLOW>|<RESET><GREEN>/<RESET><BLUE>|<RESET>
<RED>|<RESET> <GREEN>|<RESET><GREEN>/<RESET><YELLOW>|<RESET> <BLUE>|<RESET>
<RED>|<RESET> <GREEN>|<RESET> * <BLUE>|<RESET> 6_E
<RED>|<RESET> * <CYAN>|<RESET> <BLUE>|<RESET> 6_D
<RED>|<RESET> <BLUE>|<RESET> <CYAN>|<RESET><BLUE>/<RESET>
<RED>|<RESET> <BLUE>|<RESET><BLUE>/<RESET><CYAN>|<RESET>
* <BLUE>|<RESET> <CYAN>|<RESET> 6_C
<CYAN>|<RESET> <BLUE>|<RESET><CYAN>/<RESET>
<CYAN>|<RESET><CYAN>/<RESET><BLUE>|<RESET>
* <BLUE>|<RESET> 6_B
<BLUE>|<RESET><BLUE>/<RESET>
* 6_A
""", colors='RED, GREEN, YELLOW, BLUE, MAGENTA, CYAN', date_order=True)

    def test_multiple_tips_2(self):
        """Test 'log --graph with multiple tips'."""
        self.check_graph(SKEWED, '7_M1, 7_M2, 7_M3, 7_M4', r"""
*   7_M1
|\
| | *   7_M2
| | |\
| | | * 7_H
| | | | *   7_M3
| | | | |\
| | | | | * 7_J
| | | | * | 7_I
| | | | | | *   7_M4
| |_|_|_|_|/|\
|/| | | | |/ /
| | |_|_|/| /
| |/| | | |/
| | | |_|/|
| | |/| | |
| | * | | | 7_G
| | | |_|/
| | |/| |
| | * | | 7_F
| * | | | 7_E
| | |/ /
| |/| |
| * | | 7_D
| | |/
| |/|
* | | 7_C
| |/
|/|
* | 7_B
|/
* 7_A
""")

    def test_lane_limit_2_limited_to_two_lanes(self):
        """Test 'log --graph --graph-lane-limit=2 limited to two lanes'."""
        self.check_graph(SKEWED, '7_M4', r"""
*-.   7_M4
|\ \
| | * 7_G
| | * 7_F
| * ~ 7_E
| * ~ 7_D
* | ~ 7_C
| |/
|/|
* | 7_B
|/
* 7_A
""", graph_max_lanes=2)

    def test_lane_limit_1_truncate_mid_octopus_merge(self):
        """Test 'log --graph --graph-lane-limit=1 truncate mid octopus merge'."""
        self.check_graph(SKEWED, '7_M4', r"""
*-~  7_M4
|\~
| ~ 7_G
| ~ 7_F
| * 7_E
| * 7_D
* ~ 7_C
| ~
|/~
* ~ 7_B
|/
* 7_A
""", graph_max_lanes=1)

    def test_lane_limit_3_limited_to_three_lanes(self):
        """Test 'log --graph --graph-lane-limit=3 limited to three lanes'."""
        self.check_graph(SKEWED, '7_M1, 7_M2, 7_M3, 7_M4', r"""
*   7_M1
|\
| | *   7_M2
| | |\
| | | * 7_H
| | | ~ 7_M3
| | | ~ 7_J
| | | ~ 7_I
| | | ~ 7_M4
| |_|_~
|/| | ~
| | |_~
| |/| ~
| | | ~
| | |/~
| | * ~ 7_G
| | | ~
| | |/~
| | * ~ 7_F
| * | ~ 7_E
| | |/~
| |/| ~
| * | ~ 7_D
| | |/
| |/|
* | | 7_C
| |/
|/|
* | 7_B
|/
* 7_A
""", graph_max_lanes=3)

    def test_lane_limit_6_check_if_it_only_shows_first_of_3_parent_merge(self):
        """Test 'log --graph --graph-lane-limit=6 check if it only shows first of 3 parent merge'."""
        self.check_graph(SKEWED, '7_M1, 7_M2, 7_M3, 7_M4', r"""
*   7_M1
|\
| | *   7_M2
| | |\
| | | * 7_H
| | | | *   7_M3
| | | | |\
| | | | | * 7_J
| | | | * | 7_I
| | | | | | * 7_M4
| |_|_|_|_|/~
|/| | | | |/~
| | |_|_|/| ~
| |/| | | |/
| | | |_|/|
| | |/| | |
| | * | | | 7_G
| | | |_|/
| | |/| |
| | * | | 7_F
| * | | | 7_E
| | |/ /
| |/| |
| * | | 7_D
| | |/
| |/|
* | | 7_C
| |/
|/|
* | 7_B
|/
* 7_A
""", graph_max_lanes=6)

    def test_lane_limit_7_check_if_it_shows_all_3_parent_merge(self):
        """Test 'log --graph --graph-lane-limit=7 check if it shows all 3 parent merge'."""
        self.check_graph(SKEWED, '7_M1, 7_M2, 7_M3, 7_M4', r"""
*   7_M1
|\
| | *   7_M2
| | |\
| | | * 7_H
| | | | *   7_M3
| | | | |\
| | | | | * 7_J
| | | | * | 7_I
| | | | | | *   7_M4
| |_|_|_|_|/|\
|/| | | | |/ /
| | |_|_|/| /
| |/| | | |/
| | | |_|/|
| | |/| | |
| | * | | | 7_G
| | | |_|/
| | |/| |
| | * | | 7_F
| * | | | 7_E
| | |/ /
| |/| |
| * | | 7_D
| | |/
| |/|
* | | 7_C
| |/
|/|
* | 7_B
|/
* 7_A
""", graph_max_lanes=7)

    def test_left_skewed_merge_into_its_left_neighbor(self):
        """Test 'log --graph with left-skewed merge into its left neighbor'."""
        self.check_graph(SKEWED, '8_TOP', r"""
*-.   8_TOP
|\ \
| | *   8_M
| |/|\
|/|/ /
| | * 8_C
| * | 8_B
| |/
* / 8_A
|/
* 8_root
""")

    def test_left_skewed_4_parent_octopus_into_left_neighbor(self):
        """Test 'log --graph with left-skewed 4-parent octopus into left neighbor'."""
        self.check_graph(SKEWED, '8_TOP4', r"""
*-.   8_TOP4
|\ \
| | *-.   8_M4
| |/|\ \
|/|/ / /
| | | * 8_D
| | * | 8_C
| | |/
| * / 8_B
| |/
* / 8_A
|/
* 8_root
""")


class TestLogGraphIndentation(GitTestCase):
    """Tests from t/t4218-log-graph-indentation.sh."""

    def test_single_root_commit_is_not_indented(self):
        """Test 'single root commit is not indented'."""
        self.check_graph(INDENT, '1_A', r"""
* 1_A
""")

    def test_visual_root_indented_before_unrelated_branch(self):
        """Test 'visual root indented before unrelated branch'."""
        self.check_graph(INDENT, '3_A, 2_B', r"""
  * 3_A
* 2_B
* 2_A
""")

    def test_indented_visual_root_parent_gets_connected_to_its_child(self):
        """Test 'indented visual root parent gets connected to its child'."""
        self.check_graph(INDENT, '5_B, 4_B', r"""
* 5_B
 \
  * 5_A
* 4_B
* 4_A
""")

    def test_visual_roots_cascade_and_last_root_does_not(self):
        """Test 'visual roots cascade and last root does not'."""
        self.check_graph(INDENT, '10_A, 9_A, 8_A, 7_B', r"""
* 10_A
  * 9_A
    * 8_A
* 7_B
* 7_A
""")

    def test_last_root_does_not_cascade(self):
        """Test 'last root does not cascade'."""
        self.check_graph(INDENT, '10_A, 9_A, 8_A', r"""
* 10_A
  * 9_A
* 8_A
""")

    def test_merge_parents_are_roots_between_them_but_they_do_not_indent(self):
        """Test 'merge parents are roots between them but they do not indent'."""
        self.check_graph(INDENT, '11_octopus', r"""
*-.   11_octopus
|\ \
| | * 13_A
| * 12_A
* 11_A
""")

    def test_merge_then_unrelated_visual_root_and_unrelated_branch(self):
        """Test 'merge then unrelated visual root and unrelated branch'."""
        self.check_graph(INDENT, '18_octopus, 17_A, 16_B', r"""
*-.   18_octopus
|\ \
| | * 20_A
| * 19_A
* 18_A
  * 17_A
* 16_B
* 16_A
""")

    def test_merge_then_unrelated_root_indents_merge_parent(self):
        """Test 'merge then unrelated root indents merge parent'."""
        self.check_graph(INDENT, '18_octopus, 17_A', r"""
*-.   18_octopus
|\ \
| | * 20_A
| * 19_A
 \
  * 18_A
* 17_A
""")

    def test_merge_then_unrelated_branch_indents_merge_parent(self):
        """Test 'merge then unrelated branch indents merge parent'."""
        self.check_graph(INDENT, '18_octopus, 16_B', r"""
*-.   18_octopus
|\ \
| | * 20_A
| * 19_A
 \
  * 18_A
* 16_B
* 16_A
""")

    def test_two_parent_merge_of_orphans(self):
        """Test 'two-parent merge of orphans'."""
        self.check_graph(INDENT, '21_merge', r"""
*   21_merge
|\
| * 22_A
* 21_A
""")

    def test_first_parent_flag_with_the_filtered_parents(self):
        """Test '--first-parent flag with the filtered parents'."""
        self.check_graph(INDENT, '35_octopus, 37_A, 36_A', r"""
* 35_octopus
| * 37_A
|   * 36_A
* 35_B
* 35_A
""", first_parent_only=True)

    def test_first_parent_with_filtered_parents_but_one_has_a_child(self):
        """Test '--first-parent with filtered parents but one has a child'."""
        self.check_graph(INDENT, '38_octopus, 40_B, 39_A', r"""
* 38_octopus
| * 40_B
| * 40_A
|   * 39_A
* 38_B
* 38_A
""", first_parent_only=True)

    def test_first_parent_with_filtered_parents_but_both_have_children(self):
        """Test '--first-parent with filtered parents but both have children'."""
        self.check_graph(INDENT, '41_octopus, 43_B, 42_B', r"""
* 41_octopus
| * 43_B
|  \
|   * 43_A
| * 42_B
| * 42_A
* 41_B
* 41_A
""", first_parent_only=True)

    def test_commit_with_filtered_parent_becomes_a_visual_root(self):
        """Test 'commit with filtered parent becomes a visual root'."""
        self.check_graph(INDENT, '23_B, 24_A', r"""
  * 23_B
* 24_A
""")

    def test_filtered_parent_cascading_edge_case(self):
        """Test 'filtered parent cascading edge case'."""
        self.check_graph(INDENT, 'A (visual root), B (child of filtered), D (last)', r"""
* A (visual root)
  * B (child of filtered)
* D (last)
""")

    def test_multiple_filtered_parents_in_sequence(self):
        """Test 'multiple filtered parents in sequence'."""
        self.check_graph(INDENT, '44_C, 45_C, 46_A', r"""
* 44_C
  * 45_C
* 46_A
""")

    @unittest.skip('left_right is not supported')
    def test_visual_root_indentation_with_left_right(self):
        """Test 'visual root indentation with --left-right'."""
        self.check_graph(INDENT, '3_A, 2_B', r"""
  > 3_A
< 2_B
< 2_A
""", left_right=('2_B', '3_A'))

    @unittest.skip('left_right is not supported')
    def test_visual_root_indentation_with_left_right_having_unrelated_commits_on_the_same_side(self):
        """Test 'visual root indentation with --left-right having unrelated commits on the same side'."""
        self.check_graph(INDENT, '3_A, 2_B, 1_A', r"""
  > 3_A
< 2_B
 \
  < 2_A
> 1_A
""", left_right=('2_B', '3_A'))

    @unittest.skip('boundary is not supported')
    def test_unrelated_boundaries_are_not_ambiguous(self):
        """Test 'unrelated boundaries are not ambiguous'."""
        self.check_graph(INDENT, '29_B, 28_C', r"""
* 29_B
| * 28_C
| * 28_B
| o 28_A
o 29_A
""", boundary=['28_A', '29_A'])

    @unittest.skip('boundary is not supported')
    def test_boundary_commits_big_test(self):
        """Test 'boundary commits big test'."""
        self.check_graph(INDENT, '30_G', r"""
* 30_G
*   30_F
|\
| * 32_D
* | 30_E
| |
|  \
*-. \   30_D
|\ \ \
| * | | 31_B
| * | | 31_A
* | | | 30_C
o | | | 30_B
|/ / /
o / / 30_A
 / /
| o 32_C
|/
o 32_B
""", boundary=['32_C'])

    def test_max_count_treats_the_last_visible_commit_as_the_last_commit(self):
        """Test '--max-count treats the last visible commit as the last commit'."""
        self.check_graph(INDENT, '10_A, 9_A', r"""
  * 10_A
* 9_A
""")

    def test_max_count_1_shows_a_single_root_without_indentation(self):
        """Test '--max-count=1 shows a single root without indentation'."""
        self.check_graph(INDENT, '10_A', r"""
* 10_A
""")

    def test_max_count_oldest_indents_visual_roots(self):
        """Test '--max-count-oldest indents visual roots'."""
        self.check_graph(INDENT, '10_A, 9_A, 8_A', r"""
* 10_A
  * 9_A
* 8_A
""")

    def test_author_skipped_parent_makes_a_visual_root(self):
        """Test '--author skipped parent makes a visual root'."""
        self.check_graph(INDENT, '54_C, 55_A', r"""
* 54_C
 \
  * 54_B
* 55_A
""")

    def test_grep_skipped_parent_makes_a_visual_root(self):
        """Test '--grep skipped parent makes a visual root'."""
        self.check_graph(INDENT, '56_keep_B, 57_keep_A', r"""
* 56_keep_B
 \
  * 56_keep_A
* 57_keep_A
""")

    def test_log_graphindent_config_disables_indentation(self):
        """Test 'log.graphIndent config disables indentation'."""
        self.check_graph(INDENT, '67_A, 66_A, 65_A, 64_A, 63_A, 62_A, 61_A, 60_A, 59_A, 58_B', r"""
* 67_A
* 66_A
* 65_A
* 64_A
* 63_A
* 62_A
* 61_A
* 60_A
* 59_A
* 58_B
* 58_A
""", no_graph_indent=True)

    def test_graph_indent_forces_indentation_when_graph_indent_is_unset(self):
        """Test '--graph-indent forces indentation when graph.indent is unset'."""
        self.check_graph(INDENT, '67_A, 66_A, 65_A, 64_A, 63_A, 62_A, 61_A, 60_A, 59_A, 58_B', r"""
* 67_A
  * 66_A
    * 65_A
      * 64_A
* 63_A
  * 62_A
    * 61_A
      * 60_A
  * 59_A
* 58_B
* 58_A
""", no_graph_indent=False)

    def test_two_unrelated_merges(self):
        """Test 'two unrelated merges'."""
        self.check_graph(INDENT, '52_B, 50_B', r"""
*   52_B
|\
| * 53_B
| * 53_A
|/
 \
  * 52_A
*   50_B
|\
| * 51_B
| * 51_A
|/
* 50_A
""")

    def test_visual_root_with_columns_to_its_right_is_not_indented(self):
        """Test 'visual root with columns to its right is not indented'."""
        self.check_graph(INDENT, '72_merge, 71_A', r"""
*   72_merge
|\
* | 72_A
 /
| * 71_A
|/
* 70_A
""")

    def test_visual_root_cascading_gets_wrapped_after_4_columns(self):
        """Test 'visual root cascading gets wrapped after 4 columns'."""
        self.check_graph(INDENT, '67_A, 66_A, 65_A, 64_A, 63_A, 62_A, 61_A, 60_A, 59_A, 58_B', r"""
* 67_A
  * 66_A
    * 65_A
      * 64_A
* 63_A
  * 62_A
    * 61_A
      * 60_A
  * 59_A
* 58_B
* 58_A
""")

    def test_no_graph_indent_disables_indentation(self):
        """Test '--no-graph-indent disables indentation'."""
        self.check_graph(INDENT, '67_A, 66_A, 65_A, 64_A, 63_A, 62_A, 61_A, 60_A, 59_A, 58_B', r"""
* 67_A
* 66_A
* 65_A
* 64_A
* 63_A
* 62_A
* 61_A
* 60_A
* 59_A
* 58_B
* 58_A
""", no_graph_indent=True)

    def test_visual_root_indents_the_description_also(self):
        """Test 'visual root indents the description also'."""
        self.check_graph(INDENT, '3_A, 2_B', r"""
  * 3_A
    description
    second-line
* 2_B
| description
| second-line
* 2_A
  description
  second-line
""", description='\ndescription\nsecond-line')

    def test_indented_visual_root_parent_gets_connected_to_its_child_with_description(self):
        """Test 'indented visual root parent gets connected to its child with description'."""
        self.check_graph(INDENT, '5_B, 4_B', r"""
* 5_B
| description
| second-line
 \
  * 5_A
    description
    second-line
* 4_B
| description
| second-line
* 4_A
  description
  second-line
""", description='\ndescription\nsecond-line')


NO_B = """
A1:
A2: A1
A3: A2
C1: A2
C2: C1
A4: A3, C2
A5: A4
C3: C2
C4: C3
A6: A5, C4
A7: A6
"""

FULL_HISTORY = """
A2:
A3: A2
A4: A3, A2
A5: A4
C4: A2
A6: A5, C4
A7: A6
"""

SIMPLIFY_MERGES = """
A2:
A3: A2
A5: A3
C4: A2
A6: A5, C4
A7: A6
"""

DEFAULT_HISTORY = """
A2:
A3: A2
A5: A3
A7: A5
C4: A2
"""

SPARSE = """
A1:
A2: A1
A3: A2
A4: A3
A5: A4
A6: A5
A7: A6
C1: A2
C2: C1
C3: C2
C4: C3
"""

NOT_C4 = """
A3:
B1:
B2: B1
A4: A3, B2
A5: A4
A6: A5
A7: A6
"""

NOT_C3 = """
A3:
B1:
B2: B1
A4: A3, B2
A5: A4
C4:
A6: A5, C4
A7: A6
"""


class TestRevListGraphSimplifyHistory(GitTestCase):
    """Tests from t/t6016-rev-list-graph-simplify-history.sh."""

    def test_graph_all(self):
        """Test '--graph --all'."""
        self.check_graph(SIMPLIFY, 'A7', r"""
* A7
*   A6
|\
| * C4
| * C3
* | A5
| |
|  \
*-. | A4
|\ \|
| | * C2
| | * C1
| * | B2
| * | B1
* | | A3
| |/
|/|
* | A2
|/
* A1
""")

    def test_graph_simplify_by_decoration(self):
        """Test '--graph --simplify-by-decoration'."""
        self.check_graph(SIMPLIFY, 'A7', r"""
* A7
*   A6
|\
| * C4
| * C3
* | A5
| |
|  \
*-. | A4
|\ \|
| | * C2
| | * C1
| * | B2
| * | B1
* | | A3
| |/
|/|
* | A2
|/
* A1
""")

    def test_graph_simplify_by_decoration_prune_branch_b(self):
        """Test '--graph --simplify-by-decoration prune branch B'."""
        self.check_graph(NO_B, 'A7', r"""
* A7
*   A6
|\
| * C4
| * C3
* | A5
* | A4
|\|
| * C2
| * C1
* | A3
|/
* A2
* A1
""")

    def test_graph_full_history_bar_txt(self):
        """Test '--graph --full-history -- bar.txt'."""
        self.check_graph(FULL_HISTORY, 'A7', r"""
* A7
*   A6
|\
| * C4
* | A5
* | A4
|\|
* | A3
|/
* A2
""")

    def test_graph_full_history_simplify_merges_bar_txt(self):
        """Test '--graph --full-history --simplify-merges -- bar.txt'."""
        self.check_graph(SIMPLIFY_MERGES, 'A7', r"""
* A7
*   A6
|\
| * C4
* | A5
* | A3
|/
* A2
""")

    def test_graph_bar_txt(self):
        """Test '--graph -- bar.txt'."""
        self.check_graph(DEFAULT_HISTORY, 'A7, C4', r"""
* A7
* A5
* A3
| * C4
|/
* A2
""")

    def test_graph_sparse_bar_txt(self):
        """Test '--graph --sparse -- bar.txt'."""
        self.check_graph(SPARSE, 'A7, C4', r"""
* A7
* A6
* A5
* A4
* A3
| * C4
| * C3
| * C2
| * C1
|/
* A2
* A1
""")

    def test_graph_not_c4(self):
        """Test '--graph ^C4'."""
        self.check_graph(NOT_C4, 'A7', r"""
* A7
* A6
* A5
*   A4
|\
| * B2
| * B1
* A3
""")

    def test_graph_not_c3(self):
        """Test '--graph ^C3'."""
        self.check_graph(NOT_C3, 'A7', r"""
* A7
*   A6
|\
| * C4
* A5
*   A4
|\
| * B2
| * B1
* A3
""")

    @unittest.skip('boundary is not supported')
    def test_graph_boundary_not_c3(self):
        """Test '--graph --boundary ^C3'."""
        self.check_graph(SIMPLIFY, 'A7', r"""
* A7
*   A6
|\
| * C4
* | A5
| |
|  \
*-. \   A4
|\ \ \
| * | | B2
| * | | B1
* | | | A3
o | | | A2
|/ / /
o / / A1
 / /
| o C3
|/
o C2
""", boundary=['C3'])


if __name__ == '__main__':
    unittest.main()
