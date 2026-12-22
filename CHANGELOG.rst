=========
Changelog
=========

0.3.0
=====

:Date: 2026-12-22

* Update to the graph drawing code of Git 2.98: merges are drawn more compactly,
  and nodes without parents are indented if unrelated nodes follow. Use
  ``no_graph_indent`` to disable the latter.
* Add ``graph_max_lanes`` to limit the width of the graph.
* Fix ``KeyError`` when drawing merges with three or more parents (#6, #10).
* Order nodes like Git does, so that parallel branches are not interleaved.
  Use ``interleave`` for the previous order.
* Do not use the color reset code as a color. Custom ``column_colors`` must
  end with a reset code, as before, but it is no longer used as a color.
* Prefix every line of multi-line items with the graph.
* Convert items which are not strings, instead of raising an exception.
* ``first_parent_only`` no longer shows nodes only reachable via other parents.
* Fix exponential time and recursion errors on large graphs, and raise
  ``ValueError`` for cycles.
* Remove ``sequence.once()``; ``sequence.walk_nodes()`` has no duplicates.
* Supported Python versions are 2.7 and 3.3+. Python 2.6 and 3.0-3.2 are
  best-effort: they work with this release, but are not tested automatically.
* Tests only need the standard library. Development tools need Python 3.10+.


0.2.0
=====

:Date: 2020-10-05

* First official release.
* Fix LICENSE.
* Fix CI builds (some tests still xfail although output is similar to expected).
* Tidy up packaging, metadata and infrastructure.

0.1.0 [DELETED]
===============

:Date: 2020-09-15

* Released from a non-maintainer fork (thanks to `@kyprifog <https://github.com/kyprifog>`_ for inspiring some cleanup).
* Incorrect LICENSE.
* Release has been deleted.
