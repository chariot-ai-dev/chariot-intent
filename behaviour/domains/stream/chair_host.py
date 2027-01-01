"""The stream member's host: the chair's world (world/mixed_host.py), told which package it serves."""
import os
import sys

sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", ".."))
from world.mixed_host import MixedHost  # noqa: E402


def make(case=None):
    return MixedHost(os.path.dirname(os.path.abspath(__file__)), case)
