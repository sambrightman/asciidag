# -*- coding: utf-8 -*-
"""Configuration for pytest. The tests can also be run without it, by unittest."""

from __future__ import absolute_import, division, print_function, unicode_literals

import pytest


def pytest_collection_modifyitems(items):
    """Mark the tests by whether they come from Git."""
    for item in items:
        if getattr(item.cls, 'from_git', False):
            item.add_marker(pytest.mark.git)
        else:
            item.add_marker(pytest.mark.asciidag)
