# tools/__init__.py
"""Aggregate and expose all local tool modules for the AcmeCo agent.

The `agent.py` entrypoint imports ``ALL_TOOLS`` from here, passing the
list to :class:`strands.Agent`.  ``strands`` will process each element in
``ALL_TOOLS`` when building the tool registry; modules are scanned for
``@tool``‑decorated callables automatically.

If new tool modules are added under ``tools/internal`` or
``tools/external`` they should be imported here and added to the list.
"""

# local imports must be explicit so that ``tools`` becomes a true package
from .internal import order_tools
from .external import weather_tool, email_tool, search_tool, crm_tool

# the agent expects a simple list of objects that ``strands`` can
# process: modules, callables, file paths, etc. Modules are convenient
# since they group related tools together.
ALL_TOOLS = [
    order_tools,
    weather_tool,
    email_tool,
    search_tool,
    crm_tool,
]

__all__ = ["ALL_TOOLS"]