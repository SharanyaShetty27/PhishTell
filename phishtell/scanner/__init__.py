"""Explainable link checks. Nothing in this package visits the links it is given."""

from .engine import scan_url
from .message import scan_message

__all__ = ["scan_message", "scan_url"]
