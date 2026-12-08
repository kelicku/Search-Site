"""Importing this package registers every discovery method and connector."""

from app.connectors import strategies  # noqa: F401  (registers methods)
from app.connectors import catalog  # noqa: F401  (registers connectors)
from app.connectors.base import REGISTRY, METHODS, get_connector_class  # noqa: F401
