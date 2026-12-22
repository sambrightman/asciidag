# -*- coding: utf-8 -*-
"""Backfill what the tests need from the standard library in Python 2.6 and 3.0.

Importing this module is enough. It does nothing in other versions.
"""

from __future__ import absolute_import, division, print_function, unicode_literals

import re
import sys
import unittest


class AssertRaisesContext(object):  # pylint: disable=bad-option-value,useless-object-inheritance
    """Context manager which expects an exception."""

    def __init__(self, expected):
        """Create a context which expects a type of exception."""
        self.expected = expected

    def __enter__(self):
        """Enter the context."""
        return self

    def __exit__(self, exc_type, exc_value, traceback):
        """Fail without an exception, and suppress the expected one."""
        if exc_type is None:
            raise AssertionError('{0} not raised'.format(self.expected.__name__))
        return issubclass(exc_type, self.expected)


def _skip(_reason):
    # The loader ignores attributes which are not callable.
    return lambda test: None


def _assert_raises(_self, expected):
    return AssertRaisesContext(expected)


def _sub(pattern, repl, string, count=0, flags=0):
    return re.compile(pattern, flags).sub(repl, string, count)


if sys.version_info < (2, 7) or (3, 0) <= sys.version_info < (3, 1):
    unittest.skip = _skip
    unittest.TestCase.assertRaises = _assert_raises
    re.sub = _sub
