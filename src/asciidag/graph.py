# -*- coding: utf-8 -*-
"""ASCII representation of directed acyclic graphs (DAGs).

This is almost a straight port of Git's graph.c, as of Git 2.98.
"""

from __future__ import absolute_import, division, print_function, unicode_literals

import sys
from enum import Enum
from itertools import islice

from .color import COLUMN_COLORS_ANSI
from .sequence import walk_nodes, sort_in_topological_order

__all__ = ('Graph',)


class Column(object):  # pylint: disable=bad-option-value,useless-object-inheritance
    """A single column of output.

    Attributes:
        commit -- The parent commit of this column.
        color  -- The color to (optionally) print this column in.
                  This is an index into column_colors.
        is_merge_parent -- Marks if a commit is a non-first parent of a merge.
                  These columns are already visually connected to the merge
                  commit and do not need indentation.

                  The first parent is the one that inherits the column and it
                  can need indentation if turns out to be a visual root and
                  there's still commits to render.

    """

    def __init__(self, commit, color):
        self.commit = commit
        self.color = color
        self.is_merge_parent = False


class GraphState(Enum):
    """The current state of the state machine."""

    PADDING = 0
    SKIP = 1
    PRE_COMMIT = 2
    PRE_ROOT = 3
    COMMIT = 4
    POST_MERGE = 5
    COLLAPSING = 6


class GraphLine(object):  # pylint: disable=bad-option-value,useless-object-inheritance
    """A line of output, which keeps track of its display width."""

    def __init__(self, column_colors):
        self.buf = ''
        self.width = 0
        self.column_colors = column_colors
        # Ignore the reset at the end when giving the size
        self.column_colors_max = len(column_colors) - 1

    def addstr(self, string):
        """Add a string to the line."""
        self.buf += string
        self.width += len(string)

    def addcolor(self, color):
        """Add a color to the line, which has no width."""
        self.buf += self.column_colors[color]

    def write_column(self, col, col_char):
        """Add a character to the line in the color of the given column."""
        if col.color is not None:
            self.addcolor(col.color)
        self.addstr(col_char)
        if col.color is not None:
            self.addcolor(self.column_colors_max)


class LookaheadFlags(object):  # pylint: disable=bad-option-value,useless-object-inheritance
    """What is known about the commit after the current one.

    Attributes:
        is_next_visible     -- Set when there will be a commit after the
                               current one that will be rendered.
        is_next_visual_root -- Set when the next visible commit is candidate
                               to be a visual root.
        next_has_column     -- Set when the next visible commit will be
                               rendered under the current commit.

    """

    def __init__(self):
        self.is_next_visible = False
        self.is_next_visual_root = False
        self.next_has_column = False


MERGE_CHARS = ['/', '|', '\\']


# The commit currently being processed
#         struct commit *commit
#
# The number of interesting parents that this commit has.
# Note that this is not the same as the actual number of parents.
# This count excludes parents that won't be printed in the graph
# output, as determined by is_interesting().
#         int num_parents
#
# The width of the graph output for this commit.
# All rows for this commit are padded to this width, so that
# messages printed after the graph output are aligned.
#         int width
#
# The next expansion row to print
# when state is GraphState.PRE_COMMIT
#         int expansion_row
#
# The current output state.
# This tells us what kind of line next_line() should output.
#         enum graph_state state
#
# The output state for the previous line of output.
# This is primarily used to determine how the first merge line
# should appear, based on the last line of the previous commit.
#         enum graph_state prev_state
#
# The index of the column that refers to this commit.
# If none of the incoming columns refer to this commit,
# this will be equal to num_columns.
#         int commit_index
#
# The commit_index for the previously displayed commit.
# This is used to determine how the first line of a merge
# graph output should appear, based on the last line of the
# previous commit.
#         int prev_commit_index
#
# Which layout variant to use to display merge commits. If the
# commit's first parent is known to be in a column to the left of the
# merge, then this value is 0 and we use the layout on the left.
# Otherwise, the value is 1 and the layout on the right is used. This
# field tells us how many columns the first parent occupies.
#
#         0)                      1)
#
#         | | | *-.               | | *---.
#         | |_|/|\ \              | | |\ \ \
#         |/| | | | |             | | | | | *
#         int merge_layout
#
# The number of columns added to the graph by the current commit. For
# 2-way and octopus merges, this is usually one less than the
# number of parents:
#
#         | | |                   | |    \
#         | * |                   | *---. \
#         | |\ \                  | |\ \ \ \
#         | | | |                 | | | | | |
#
#         num_parents: 2          num_parents: 4
#         edges_added: 1          edges_added: 3
#
# For left-skewed merges, the first parent fuses with its neighbor and
# so one less column is added:
#
#         | | |                   | |  \
#         | * |                   | *-. \
#         |/| |                   |/|\ \ \
#         | | |                   | | | | |
#
#         num_parents: 2          num_parents: 4
#         edges_added: 0          edges_added: 2
#
# This number determines how edges to the right of the merge are
# displayed in commit and post-merge lines; if no columns have been
# added then a vertical line should be used where a right-tracking
# line would otherwise be used.
#
#         | * \                   | * |
#         | |\ \                  |/| |
#         | | * \                 | * |
#         int edges_added
#
# The number of columns added by the previous commit, which is used to
# smooth edges appearing to the right of a commit in a commit line
# following a post-merge line.
#         int prev_edges_added
#
# The maximum number of columns that can be stored in the columns
# and new_columns arrays. This is also half the number of entries
# that can be stored in the mapping and old_mapping arrays.
#         int column_capacity
#
# The number of columns (also called "branch lines" in some places)
#         int num_columns
#
# The number of columns in the new_columns array
#         int num_new_columns
#
# The number of entries in the mapping array
#         int mapping_size
#
# The column state before we output the current commit.
#         struct column *columns
#
# The new column state after we output the current commit.
# Only valid when state is GraphState.COLLAPSING.
#         struct column *new_columns
#
# An array that tracks the current state of each
# character in the output line during state GraphState.COLLAPSING.
# Each entry is -1 if this character is empty, or a non-negative
# integer if the character contains a branch line. The value of
# the integer indicates the target position for this branch line.
# (I.e., this array maps the current column positions to their
# desired positions.)
#
# The maximum capacity of this array is always
# sizeof(int) * 2 * column_capacity.
#         int *mapping
#
# A copy of the contents of the mapping array from the last commit,
# which we use to improve the display of columns that are tracking
# from right to left through a commit line. We also use this to
# avoid allocating a fresh array when we compute the next mapping.
#         int *old_mapping
#
# The current default column color being used. This is
# stored as an index into the array column_colors.
#         unsigned short default_column_color
#
# Lookahead buffer: up to 2 pre-fetched commits that will be shown.
#         struct commit *lookahead[2]
#
# If a commit is a visual root, we need to indent it to prevent
# unrelated commits from being vertically adjacent to it.
#         unsigned int is_visual_root:1
#
# Indentation increases for each visual root adjacent to another visual
# root, making visual root commits indentation cascade.
#         unsigned int visual_root_depth
#
# When a visual root is adjacent to other visual roots, the first one
# can avoid indentation and the rest cascades, increasing the indentation
# for each one.
#         unsigned int visual_root_cascade:1
#
# Set when the current commit was already present in columns
# before being processed.
#         unsigned int commit_in_columns:1
class Graph(object):  # pylint: disable=too-many-instance-attributes,bad-option-value,useless-object-inheritance
    """A state machine for processing DAG nodes into ASCII graphs."""

    def __init__(self,
                 fh=None,
                 first_parent_only=False,
                 use_color=True,
                 column_colors=None,
                 graph_max_lanes=0,
                 no_graph_indent=False,
                 interleave=False):
        """Create a state machine for parsing and displaying graph nodes.

        Args:
            fh (:obj:`file`): file handle to write the ASCII representation to.
            first_parent_only (:obj:`bool`): follow only the first parent of each node.
            use_color (:obj:`bool`): whether to use colored output.
            column_colors (:obj:`list` of :obj:`str`): list of ANSI control sequences to use for each lineage "column".
                The last entry is not used as a color, but to reset the color after each column.
            graph_max_lanes (:obj:`int`): maximum number of lanes to draw, the rest being truncated. No limit if <= 0.
            no_graph_indent (:obj:`bool`): do not indent nodes without parents to separate them from unrelated nodes.
            interleave (:obj:`bool`): alternate between parallel branches, instead of showing each together like Git.
        """
        self.commit = None
        self.buf = ''

        if fh is None:
            self.outfile = sys.stdout
        else:
            self.outfile = fh
        self.first_parent_only = first_parent_only
        self.graph_max_lanes = graph_max_lanes
        self.no_graph_indent = no_graph_indent
        self.interleave = interleave
        self.use_color = use_color
        if column_colors is None:
            self.column_colors = COLUMN_COLORS_ANSI
        else:
            self.column_colors = column_colors
        # Ignore the reset at the end when giving the size
        self.column_colors_max = len(self.column_colors) - 1

        self.num_parents = 0
        self.width = 0
        self.expansion_row = 0
        self.state = GraphState.PADDING
        self.prev_state = GraphState.PADDING
        self.commit_index = 0
        self.prev_commit_index = 0
        self.merge_layout = 0
        self.edges_added = 0
        self.prev_edges_added = 0
        self.num_columns = 0
        self.num_new_columns = 0
        self.mapping_size = 0
        # Start the column color at the maximum value, since we'll
        # always increment it for the first commit we output.
        # This way we start at 0 for the first commit.
        self.default_column_color = self.column_colors_max - 1

        self.columns = {}
        self.new_columns = {}
        self.mapping = {}
        self.old_mapping = {}

        self.lookahead = []
        self.is_visual_root = False
        self.visual_root_depth = 0
        self.visual_root_cascade = False
        self.commit_in_columns = False

    def show_nodes(self, tips):
        """Show an ASCII DAG for the nodes provided.

        Nodes are walked and returned without duplicates and then
        sorted topologically (a requirement of the algorithm). The
        original Git API is then used internally to display the graph
        line-by-line, outputting the Node's content at the relevant
        point.

        Args:
            tips (:obj:`list` of :obj:`Node`): tips of trees to display

        """
        nodes = list(walk_nodes(tips, self.first_parent_only))
        self._show_sorted_nodes(sort_in_topological_order(nodes, self.interleave))

    def _show_sorted_nodes(self, nodes):
        nodes = iter(nodes)
        self.lookahead = list(islice(nodes, 2))
        while self.lookahead:
            node = self.lookahead.pop(0)
            self.lookahead.extend(islice(nodes, 1))
            self._update(node)
            self._show_commit()
            item = node.item
            # In Python 2, these are the byte and Unicode string types
            if not isinstance(item, (str, type(''))):
                item = type('')(item)
            self._show_commit_msg(item)
            if item.endswith('\n'):
                self._show_padding()
            self.outfile.write('\n')

    def _needs_truncation(self, lane):
        # Ignore values <= 0, meaning no limit.
        return 0 < self.graph_max_lanes <= lane

    def _update_state(self, state):
        self.prev_state = self.state
        self.state = state

    def _interesting_parents(self):
        for parent in self.commit.parents:
            yield parent
            if self.first_parent_only:
                break

    def _get_current_column_color(self):
        if not self.use_color:
            return None
        return self.default_column_color

    def _increment_column_color(self):
        self.default_column_color = ((self.default_column_color + 1)
                                     % self.column_colors_max)

    def _find_commit_color(self, commit):
        for i in range(self.num_columns):
            if self.columns[i].commit == commit:
                return self.columns[i].color
        return self._get_current_column_color()

    def _find_new_column_by_commit(self, commit):
        for i in range(self.num_new_columns):
            if self.new_columns[i].commit == commit:
                return i
        return -1

    def _insert_into_new_columns(self, commit, idx):
        # Get the initial merge_layout before it's modified to know if this
        # is a merge.
        initial_merge_layout = self.merge_layout
        i = self._find_new_column_by_commit(commit)

        # If the commit is not already in the new_columns array, then add it
        # and record it as being in the final column.
        if i < 0:
            i = self.num_new_columns
            self.num_new_columns += 1
            self.new_columns[i] = Column(commit, self._find_commit_color(commit))

        if self.num_parents > 1 and idx > -1 and self.merge_layout == -1:
            # If this is the first parent of a merge, choose a layout for
            # the merge line based on whether the parent appears in a
            # column to the left of the merge
            dist = idx - i
            shift = 2 * dist - 3 if dist > 1 else 1

            self.merge_layout = 0 if dist > 0 else 1
            self.edges_added = self.num_parents + self.merge_layout - 2

            mapping_idx = self.width + (self.merge_layout - 1) * shift
            self.width += 2 * self.merge_layout
        elif idx < 0 < self.edges_added and i == self.mapping[self.width - 2]:
            # If some columns have been added by a merge, but this commit
            # was found in the last existing column, then adjust the
            # numbers so that the two edges immediately join, i.e.:
            #
            #         * |             * |
            #         |\ \     =>     |\|
            #         | |/            | *
            #         | *
            mapping_idx = self.width - 2
            self.edges_added = -1
        else:
            mapping_idx = self.width
            self.width += 2

        self.mapping[mapping_idx] = i

        # Mark non-first parents of a merge.
        if self.num_parents > 1 and initial_merge_layout >= 0 and idx > -1:
            self.new_columns[i].is_merge_parent = True

    def _update_columns(self):  # noqa: C901 pylint: disable=too-many-branches
        # Swap self.columns with self.new_columns
        # self.columns contains the state for the previous commit,
        # and new_columns now contains the state for our commit.
        #
        # We'll re-use the old columns array as storage to compute the new
        # columns list for the commit after this one.
        self.columns, self.new_columns = self.new_columns, self.columns
        self.num_columns = self.num_new_columns
        self.num_new_columns = 0

        # Now update new_columns and mapping with the information for the
        # commit after this one.
        #
        # First, make sure we have enough room. At most, there will
        # be self.num_columns + self.num_parents columns for the next
        # commit.
        max_new_columns = self.num_columns + self.num_parents

        # Clear out self.mapping
        self.mapping_size = 2 * max_new_columns
        for i in range(self.mapping_size):
            self.mapping[i] = -1

        self.width = 0
        self.prev_edges_added = self.edges_added
        self.edges_added = 0

        # Populate self.new_columns and self.mapping
        #
        # Some of the parents of this commit may already be in
        # self.columns. If so, self.new_columns should only contain a
        # single entry for each such commit. self.mapping should
        # contain information about where each current branch line is
        # supposed to end up after the collapsing is performed.
        seen_this = False
        is_commit_in_columns = True
        for i in range(self.num_columns + 1):
            if i == self.num_columns:
                if seen_this:
                    break
                is_commit_in_columns = False
                col_commit = self.commit
            else:
                col_commit = self.columns[i].commit

            if col_commit == self.commit:
                seen_this = True
                self.commit_index = i
                self.merge_layout = -1
                for parent in self._interesting_parents():
                    # If this is a merge, or the start of a new
                    # childless column, increment the current
                    # color.
                    if self.num_parents > 1 or not is_commit_in_columns:
                        self._increment_column_color()
                    self._insert_into_new_columns(parent, i)
                # We always need to increment self.width by at
                # least 2, even if it has no interesting parents.
                # The current commit always takes up at least 2
                # spaces.
                if self.num_parents == 0:
                    self.width += 2
            else:
                self._insert_into_new_columns(col_commit, -1)
                # This column is not the current commit, but we need to
                # propagate the flag until the commit is processed.
                j = self._find_new_column_by_commit(col_commit)
                if j >= 0 and self.columns[i].is_merge_parent:
                    self.new_columns[j].is_merge_parent = True

        self.commit_in_columns = is_commit_in_columns

        # If graph_max_lanes is set, cap the width
        if self.graph_max_lanes > 0:
            # width of "| " per lanes plus truncation mark "~ ".
            # Allow commits from merges to align to the merged lane.
            max_width = self.graph_max_lanes * 2 + 2
            self.width = min(self.width, max_width)

        # Shrink mapping_size to be the minimum necessary
        while (self.mapping_size > 1
               and self.mapping[self.mapping_size - 1] < 0):
            self.mapping_size -= 1

    def _num_dashed_parents(self):
        return self.num_parents + self.merge_layout - 3

    def _num_expansion_rows(self):
        # Normally, we need two expansion rows for each dashed parent line from
        # an octopus merge:
        #
        #         | *
        #         | |\
        #         | | \
        #         | |  \
        #         | *-. \
        #         | |\ \ \
        #
        # If the merge is skewed to the left, then its parents occupy one less
        # column, and we don't need as many expansion rows to route around it;
        # in some cases that means we don't need any expansion rows at all:
        #
        #         | *
        #         | |\
        #         | * \
        #         |/|\ \
        return self._num_dashed_parents() * 2

    def _needs_pre_commit_line(self):
        return (self.num_parents >= 3
                and self.commit_index < self.num_columns - 1
                and self.expansion_row < self._num_expansion_rows())

    @staticmethod
    def _is_visual_root_candidate(commit):
        # A commit can be a visual root when it has no parents. All parents
        # are interesting, even if first_parent_only is set.
        return not commit.parents

    def _is_visual_root(self, flags):
        # This must be only called for the current commit as self contains
        # the state for the current commit only.
        #
        # To check if a commit is a visual root, call
        # is_visual_root_candidate() but we won't know if it is really a
        # visual root until we get to the next commit state.
        #
        # The current commit is an actual visual root if it is a candidate and
        # the commit is not a non-first parent of a merge.
        #
        #   *
        #   |\
        #   | *    <- it is a visual root candidate but it shouldn't be indented
        #   *         because it is already connected by an edge.
        #   ^         if commit_in_columns && is_merge_parent means the commit
        #   |         was put by a merge and is connected.
        #   |
        #   `-------- if !is_next_visible means we're on the last commit, avoid
        #             indentation unless the one before is a visual root, then
        #             we need to differentiate from the one above.
        #
        # If next_has_columns means that the next commit has
        # already a column, so it will not be rendered below, the
        # current commit has to act as the last commit and omit
        # indentation.
        #
        # If there are columns to the right of the commit, they collapse
        # into its column once it is rendered, so nothing can be rendered
        # right below it and there is no need to indent it.
        #
        #   * | <- visual root with a column to its right
        #    /
        #   | *
        #
        # Indenting it would also push these columns to the right, but
        # the collapsing code does not know about that offset.
        return (self._is_visual_root_candidate(self.commit)
                and not (self.commit_in_columns
                         and self.columns[self.commit_index].is_merge_parent)
                and self.commit_index + 1 >= self.num_columns
                and flags.is_next_visible
                and (not flags.next_has_column or self.visual_root_depth > 0))

    def _peek_next_visible(self):
        # Peeks the next commits via the lookahead buffer and sets the
        # lookahead flags.
        flags = LookaheadFlags()

        if not self.lookahead:
            return flags

        flags.is_next_visible = True
        flags.next_has_column = self._find_new_column_by_commit(self.lookahead[0]) >= 0

        if not self._is_visual_root_candidate(self.lookahead[0]):
            return flags

        if len(self.lookahead) >= 2:
            flags.is_next_visual_root = True
        return flags

    def _needs_pre_root_line(self):
        return (self.commit_in_columns and self.is_visual_root
                and self.num_columns > 0 and not self.visual_root_cascade
                and not self.no_graph_indent)

    def _update_visual_root(self):
        flags = self._peek_next_visible()

        self.is_visual_root = self._is_visual_root(flags)

        if self.is_visual_root:
            # If next is a visual root we can omit the indent for the first
            # visual root and start cascading.
            if not self.visual_root_depth and flags.is_next_visual_root:
                self.visual_root_cascade = True

            # We wrap the cascading at a max of four columns at most, after
            # that we wrap it back to the initial column.
            #
            # This could cause ambiguity in case of the next commit not
            # being a visual root and be at the initial column after the
            # first wrap.
            #
            # In case of being a non-visual-root the next, stop the
            # cascading to get the commit indented.
            if (not flags.is_next_visual_root
                    and self.visual_root_depth
                    and not self.visual_root_depth % 4):
                self.visual_root_cascade = False

            self.visual_root_depth += 1
        else:
            self.visual_root_depth = 0
            self.visual_root_cascade = False

    def _update(self, commit):
        self.commit = commit
        self.num_parents = len(list(self._interesting_parents()))

        # Store the old commit_index in prev_commit_index.
        # update_columns() will update self.commit_index for this
        # commit.
        self.prev_commit_index = self.commit_index

        # Call update_columns() to update
        # columns, new_columns, and mapping.
        self._update_columns()

        self._update_visual_root()

        self.expansion_row = 0

        # Update self.state.
        # Note that we don't call update_state() here, since
        # we don't want to update self.prev_state. No line for
        # self.state was ever printed.
        #
        # If the previous commit didn't get to the GraphState.PADDING state,
        # it never finished its output. Goto GraphState.SKIP, to print out
        # a line to indicate that portion of the graph is missing.
        #
        # If there are 3 or more parents, we may need to print extra rows
        # before the commit, to expand the branch lines around it and make
        # room for it. We need to do this only if there is a branch row
        # (or more) to the right of this commit.
        #
        # If it is a visual root, we need to print an extra row to
        # connect the indentation.
        #
        # If there are less than 3 parents, we can immediately print the
        # commit line.
        if self.state != GraphState.PADDING:
            self.state = GraphState.SKIP
        elif self._needs_pre_root_line():
            self.state = GraphState.PRE_ROOT
        elif self._needs_pre_commit_line():
            self.state = GraphState.PRE_COMMIT
        else:
            self.state = GraphState.COMMIT

    def _is_mapping_correct(self):
        # The mapping is up to date if each entry is at its target,
        # or is 1 greater than its target.
        # (If it is 1 greater than the target, '/' will be printed, so it
        # will look correct on the next row.)
        for i in range(self.mapping_size):
            target = self.mapping[i]
            if target < 0:
                continue
            if target == i // 2:
                continue
            return False
        return True

    def _pad_horizontally(self, line):
        # Add additional spaces to the end of the string, so that all
        # lines for a particular commit have the same width.
        #
        # This way, fields printed to the right of the graph will remain
        # aligned for the entire commit.
        if line.width < self.width:
            line.addstr(' ' * (self.width - line.width))

    def _output_padding_line(self, line):
        # Output a padding row, that leaves all branch lines unchanged
        for i in range(self.num_new_columns):
            if self._needs_truncation(i):
                line.addstr('~ ')
                break
            line.write_column(self.new_columns[i], '|')
            line.addstr(' ')

    def _output_skip_line(self, line):
        # Output an ellipsis to indicate that a portion
        # of the graph is missing.
        line.addstr('...')

        if self._needs_pre_commit_line():
            self._update_state(GraphState.PRE_COMMIT)
        else:
            self._update_state(GraphState.COMMIT)

    def _output_pre_commit_line(self, line):
        # This function formats a row that increases the space around a commit
        # with multiple parents, to make room for it. It should only be
        # called when there are 3 or more parents.
        #
        # We need 2 extra rows for every parent over 2.
        assert self.num_parents >= 3, 'not enough parents to add expansion row'

        # self.expansion_row tracks the current expansion row we are on.
        # It should be in the range [0, num_expansion_rows - 1]
        assert (0 <= self.expansion_row < self._num_expansion_rows()), \
            'wrong number of expansion rows'

        # Output the row
        seen_this = False
        for i in range(self.num_columns):
            col = self.columns[i]
            if col.commit == self.commit:
                seen_this = True
                line.write_column(col, '|')
                line.addstr(' ' * self.expansion_row)
            elif seen_this and self._needs_truncation(i):
                line.addstr('~ ')
                break
            elif seen_this and (self.expansion_row == 0):
                # This is the first line of the pre-commit output.
                # If the previous commit was a merge commit and
                # ended in the GraphState.POST_MERGE state, all branch
                # lines after self.prev_commit_index were
                # printed as "\" on the previous line. Continue
                # to print them as "\" on this line. Otherwise,
                # print the branch lines as "|".
                if (self.prev_state == GraphState.POST_MERGE
                        and self.prev_commit_index < i):
                    line.write_column(col, '\\')
                else:
                    line.write_column(col, '|')
            elif seen_this and (self.expansion_row > 0):
                line.write_column(col, '\\')
            else:
                line.write_column(col, '|')
            line.addstr(' ')

        # Increment self.expansion_row,
        # and move to state GraphState.COMMIT if necessary
        self.expansion_row += 1
        if not self._needs_pre_commit_line():
            self._update_state(GraphState.COMMIT)

    # Draw the horizontal dashes of an octopus merge.
    def _draw_octopus_merge(self, line):
        # The parents of a merge commit can be arbitrarily reordered as they
        # are mapped onto display columns, for example this is a valid merge:
        #
        #        | | *---.
        #        | | |\ \ \
        #        | | |/ / /
        #        | |/| | /
        #        | |_|_|/
        #        |/| | |
        #        3 1 0 2
        #
        # The numbers denote which parent of the merge each visual column
        # corresponds to; we can't assume that the parents will initially
        # display in the order given by new_columns.
        #
        # To find the right color for each dash, we need to consult the
        # mapping array, starting from the column 2 places to the right of the
        # merge commit, and use that to find out which logical column each
        # edge will collapse to.
        #
        # Commits are rendered once all edges have collapsed to their correct
        # logical column, so commit_index gives us the right visual offset for
        # the merge commit.
        dashed_parents = self._num_dashed_parents()

        for i in range(dashed_parents):
            j = self.mapping[(self.commit_index + i + 2) * 2]
            col = self.new_columns[j]

            line.write_column(col, '-')

            # Commit is at commit_index, each iteration move one lane to
            # the right from the commit.
            if self._needs_truncation(self.commit_index + 1 + i):
                line.addstr('~ ')
                break

            line.write_column(col, '.' if i == dashed_parents - 1 else '-')

    def _output_commit_line(self, line):  # noqa: C901 pylint: disable=too-many-branches
        # Output the row containing this commit
        # Iterate up to and including self.num_columns,
        # since the current commit may not be in any of the existing
        # columns. (This happens when the current commit doesn't have any
        # children that we have already processed.)
        seen_this = False
        for i in range(self.num_columns + 1):
            if i == self.num_columns:
                if seen_this:
                    break
                col_commit = self.commit
            else:
                col = self.columns[i]
                col_commit = self.columns[i].commit

            if col_commit == self.commit:
                seen_this = True
                if self.is_visual_root and not self.no_graph_indent:
                    # Each visual column is 2 characters wide.
                    # Omit the indentation for the first visual
                    # root in cascade mode.
                    #
                    # Have a max of 4 columns when cascading, after
                    # that wrap it and repeat.
                    padding = ((self.visual_root_depth - self.visual_root_cascade) % 4) * 2
                    line.addstr(' ' * padding)
                    self.width += padding
                line.addstr('*')

                if self._needs_truncation(i):
                    line.addstr(' ')
                    break

                if self.num_parents > 2:
                    self._draw_octopus_merge(line)
            elif self._needs_truncation(i):
                line.addstr('~ ')
                seen_this = True
                break
            elif seen_this and self.edges_added > 1:
                line.write_column(col, '\\')
            elif seen_this and self.edges_added == 1:
                # This is either a right-skewed 2-way merge
                # commit, or a left-skewed 3-way merge.
                # There is no GraphState.PRE_COMMIT stage for such
                # merges, so this is the first line of output
                # for this commit. Check to see what the previous
                # line of output was.
                #
                # If it was GraphState.POST_MERGE, the branch line
                # coming into this commit may have been '\',
                # and not '|' or '/'. If so, output the branch
                # line as '\' on this line, instead of '|'. This
                # makes the output look nicer.
                if (self.prev_state == GraphState.POST_MERGE
                        and self.prev_edges_added > 0
                        and self.prev_commit_index < i):
                    line.write_column(col, '\\')
                else:
                    line.write_column(col, '|')
            elif (self.prev_state == GraphState.COLLAPSING  # pylint: disable=chained-comparison
                  and self.old_mapping.get(2 * i + 1) == i
                  and self.mapping[2 * i] < i):
                line.write_column(col, '/')
            else:
                line.write_column(col, '|')
            line.addstr(' ')

        # Update self.state
        #
        # If the commit is a merge and the first parent is in a visible lane,
        # then the GraphState.POST_MERGE is needed to draw the merge lane.
        #
        # If the commit is over the truncation limit, but the first parent is on
        # a visible lane, then we still need the merge lane but truncated.
        #
        # If both commit and first parent are over the truncation limit, then
        # there's no need to draw the merge lane because it would work as a
        # padding lane.
        if self.num_parents > 1 and (
                not self._needs_truncation(self.commit_index)
                or not self._needs_truncation(
                    self._find_new_column_by_commit(next(self._interesting_parents())))):
            self._update_state(GraphState.POST_MERGE)
        elif self._is_mapping_correct():
            self._update_state(GraphState.PADDING)
        else:
            self._update_state(GraphState.COLLAPSING)

    def _output_post_merge_line(self, line):  # noqa: C901 pylint: disable=too-many-branches,too-many-statements
        seen_this = False
        first_parent = next(self._interesting_parents())
        parent_col = None

        # Output the post-merge row
        for i in range(self.num_columns + 1):
            if i == self.num_columns:
                if seen_this:
                    break
                col = None
                col_commit = self.commit
            else:
                col = self.columns[i]
                col_commit = col.commit

            if col_commit == self.commit:
                # Since the current commit is a merge find
                # the columns for the parent commits in
                # new_columns and use those to format the
                # edges.
                idx = self.merge_layout
                truncated = False
                seen_this = True

                for j, parent in enumerate(self._interesting_parents()):
                    par_column = self._find_new_column_by_commit(parent)
                    assert par_column >= 0, 'parent column not found'

                    line.write_column(self.new_columns[par_column], MERGE_CHARS[idx])

                    # j counts parents, it needs to be halved to be
                    # comparable with i. Don't truncate if there are
                    # no more lanes to print (end of the lane)
                    if (self._needs_truncation(j // 2 + i)
                            and j // 2 + i <= self.num_columns):
                        if (j + i * 2) % 2 != 0:
                            line.addstr(' ')
                        line.addstr('~ ')
                        truncated = True
                        break

                    if idx == 2:
                        # Check if the next lane needs truncation
                        # to avoid having the padding doubled
                        if (self._needs_truncation((j + 1) // 2 + i)
                                and j < self.num_parents - 1):
                            line.addstr('~ ')
                            truncated = True
                            break
                        if self.edges_added > 0 or j < self.num_parents - 1:
                            line.addstr(' ')
                    else:
                        idx += 1
                if truncated:
                    break
                if self.edges_added == 0:
                    line.addstr(' ')
            elif self._needs_truncation(i):
                line.addstr('~ ')
                break
            elif seen_this:
                if self.edges_added > 0:
                    line.write_column(col, '\\')
                else:
                    line.write_column(col, '|')
                # If it's between two lanes and next would be truncated,
                # don't add space padding.
                if not self._needs_truncation(i + 1):
                    line.addstr(' ')
            else:
                line.write_column(col, '|')
                if self.merge_layout != 0 or i != self.commit_index - 1:
                    if parent_col:
                        line.write_column(parent_col, '_')
                    else:
                        line.addstr(' ')

            if col_commit == first_parent:
                parent_col = col

        # Update self.state
        if self._is_mapping_correct():
            self._update_state(GraphState.PADDING)
        else:
            self._update_state(GraphState.COLLAPSING)

    def _output_collapsing_line(self, line):  # noqa: C901 pylint: disable=too-many-branches,too-many-statements
        used_horizontal = False
        horizontal_edge = -1
        horizontal_edge_target = -1
        truncated = False

        # Swap the mapping and old_mapping arrays
        self.mapping, self.old_mapping = self.old_mapping, self.mapping

        # Clear out the mapping array
        for i in range(self.mapping_size):
            self.mapping[i] = -1

        for i in range(self.mapping_size):
            target = self.old_mapping[i]
            if target < 0:
                continue

            # Since update_columns() always inserts the leftmost
            # column first, each branch's target location should
            # always be either its current location or to the left of
            # its current location.
            #
            # We never have to move branches to the right. This makes
            # the graph much more legible, since whenever branches
            # cross, only one is moving directions.
            assert target * 2 <= i, \
                'position {0} targetting column {1}'.format(i, target * 2)

            if target * 2 == i:
                # This column is already in the correct place
                assert self.mapping[i] == -1
                self.mapping[i] = target
            elif self.mapping[i - 1] < 0:
                # Nothing is to the left. Move to the left by one.
                self.mapping[i - 1] = target
                # If there isn't already an edge moving horizontally
                # select this one.
                if horizontal_edge == -1:
                    horizontal_edge = i
                    horizontal_edge_target = target
                    # The variable target is the index of the graph
                    # column, and therefore target * 2 + 3 is the
                    # actual screen column of the first horizontal
                    # line.
                    for j in range((target * 2) + 3, i - 2, 2):
                        self.mapping[j] = target
            elif self.mapping[i - 1] == target:
                # There is a branch line to our left
                # already, and it is our target. We
                # combine with this line, since we share
                # the same parent commit.
                #
                # We don't have to add anything to the
                # output or mapping, since the
                # existing branch line has already taken
                # care of it.
                pass
            else:
                # There is a branch line to our left,
                # but it isn't our target. We need to
                # cross over it.
                #
                # The space just to the left of this
                # branch should always be empty.
                assert self.mapping[i - 1] > target
                assert self.mapping[i - 2] < 0
                self.mapping[i - 2] = target
                # Mark this branch as the horizontal edge to
                # prevent any other edges from moving
                # horizontally.
                if horizontal_edge == -1:
                    horizontal_edge_target = target
                    horizontal_edge = i - 1

                    for j in range((target * 2) + 3, i - 2, 2):
                        self.mapping[j] = target

        # Copy the current mapping array into old_mapping
        for i in range(self.mapping_size):
            self.old_mapping[i] = self.mapping[i]

        # The new mapping may be 1 smaller than the old mapping
        if self.mapping[self.mapping_size - 1] < 0:
            self.mapping_size -= 1

        # Output a line based on the new mapping info
        for i in range(self.mapping_size):
            target = self.mapping[i]

            if not truncated and self._needs_truncation(i // 2):
                line.addstr('~ ')
                truncated = True

            if target < 0:
                if not truncated:
                    line.addstr(' ')
            elif target * 2 == i:
                if not truncated:
                    line.write_column(self.new_columns[target], '|')
            elif target == horizontal_edge_target and i != horizontal_edge - 1:
                # Set the mappings for all but the
                # first segment to -1 so that they
                # won't continue into the next line.
                if i != (target * 2) + 3:
                    self.mapping[i] = -1
                used_horizontal = True
                if not truncated:
                    line.write_column(self.new_columns[target], '_')
            else:
                if used_horizontal and i < horizontal_edge:
                    self.mapping[i] = -1
                if not truncated:
                    line.write_column(self.new_columns[target], '/')

        # If self.mapping indicates that all of the branch lines
        # are already in the correct positions, we are done.
        # Otherwise, we need to collapse some branch lines together.
        if self._is_mapping_correct():
            self._update_state(GraphState.PADDING)

    def _output_pre_root_line(self, line):
        # This function adds a row before a visual root, to connect the
        # branch to the indented commit. It must only be called on a
        # visual root.
        assert self.is_visual_root, 'commit must be a visual root to call pre_root_line'

        for i in range(self.num_columns):
            col = self.columns[i]
            if col.commit == self.commit:
                line.addstr(' ')
                line.write_column(col, '\\')
            else:
                line.write_column(col, '|')
            line.addstr(' ')

        self._update_state(GraphState.COMMIT)

    def _next_line(self):
        prev_state = self.state
        line = GraphLine(self.column_colors)
        if self.state == GraphState.PADDING:
            self._output_padding_line(line)
        elif self.state == GraphState.SKIP:
            self._output_skip_line(line)
        elif self.state == GraphState.PRE_COMMIT:
            self._output_pre_commit_line(line)
        elif self.state == GraphState.PRE_ROOT:
            self._output_pre_root_line(line)
        elif self.state == GraphState.COMMIT:
            self._output_commit_line(line)
        elif self.state == GraphState.POST_MERGE:
            self._output_post_merge_line(line)
        elif self.state == GraphState.COLLAPSING:
            self._output_collapsing_line(line)

        self._pad_horizontally(line)
        self.buf += line.buf
        return prev_state == GraphState.COMMIT

    def _padding_line(self):
        """
        Output a padding line in the graph.

        This is similar to next_line(). However, it is guaranteed to
        never print the current commit line. Instead, if the commit line is
        next, it will simply output a line of vertical padding, extending the
        branch lines downwards, but leaving them otherwise unchanged.
        """
        if self.state != GraphState.COMMIT:
            self._next_line()
            return

        # Output the row containing this commit
        # Iterate up to and including self.num_columns,
        # since the current commit may not be in any of the existing
        # columns. (This happens when the current commit doesn't have any
        # children that we have already processed.)
        line = GraphLine(self.column_colors)
        for i in range(self.num_columns):
            col = self.columns[i]

            if self._needs_truncation(i):
                line.addstr('~ ')
                break

            line.write_column(col, '|')

            if col.commit == self.commit and self.num_parents > 2:
                line.addstr(' ' * ((self.num_parents - 2) * 2))
            else:
                line.addstr(' ')

        self._pad_horizontally(line)
        self.buf += line.buf

        # Update self.prev_state since we have output a padding line
        self.prev_state = GraphState.PADDING

    def _is_commit_finished(self):
        return self.state == GraphState.PADDING

    def _show_commit(self):
        shown_commit_line = False

        # When showing a diff of a merge against each of its parents, we
        # are called once for each parent without update having been
        # called. In this case, simply output a single padding line.
        if self._is_commit_finished():
            self._show_padding()
            shown_commit_line = True

        while not shown_commit_line and not self._is_commit_finished():
            shown_commit_line = self._next_line()
            self.outfile.write(self.buf)
            if not shown_commit_line:
                self.outfile.write('\n')
            self.buf = ''

    def _show_oneline(self):
        self._next_line()
        self.outfile.write(self.buf)
        self.buf = ''

    def _show_padding(self):
        self._padding_line()
        self.outfile.write(self.buf)
        self.buf = ''

    def _show_remainder(self):
        shown = False

        if self._is_commit_finished():
            return False

        while True:
            self._next_line()
            self.outfile.write(self.buf)
            self.buf = ''
            shown = True

            if not self._is_commit_finished():
                self.outfile.write('\n')
            else:
                break

        return shown

    def _show_strbuf(self, msg):
        """
        Print a string. All lines but the first will be prefixed with the graph output.

        If the string ends with a newline, the output will end after this
        newline. A new graph line will not be printed after the final newline.
        If the string is empty, no output will be printed.

        Since the first line will not include the graph output, the caller is
        responsible for printing this line's graph (perhaps via
        show_commit() or show_oneline()) before calling show_strbuf().
        """
        # Print the string line by line,
        # and display the graph info before each line but the first.
        start = 0
        while start >= 0:
            next_start = msg.find('\n', start)
            if next_start >= 0:
                next_start += 1
                self.outfile.write(msg[start:next_start])
                if next_start < len(msg):
                    self._show_oneline()
            else:
                self.outfile.write(msg[start:])
            start = next_start

    def _show_commit_msg(self, msg):
        # Show the commit message
        self._show_strbuf(msg)

        newline_terminated = msg.endswith('\n')

        # If there is more output needed for this commit, show it now
        if not self._is_commit_finished():
            # If msg doesn't have a terminating newline, print one now,
            # so we can start the remainder of the graph output on a
            # new line.
            if not newline_terminated:
                self.outfile.write('\n')

            self._show_remainder()

            # If msg ends with a newline, our output should too.
            if newline_terminated:
                self.outfile.write('\n')
