"""Temporary framework-refactor seams removed after the R10 rollback window."""

from ragflow_agent.refactor.interfaces import (
    DEEP_MODULE_INTERFACES,
    DeepModule,
    DeepModuleInterface,
    deep_module_interface,
)
from ragflow_agent.refactor.routing import (
    ImplementationRoute,
    ImplementationRouter,
    ImplementationTarget,
    MigrationMode,
    RouteRule,
)

__all__ = [
    "DEEP_MODULE_INTERFACES",
    "DeepModule",
    "DeepModuleInterface",
    "ImplementationRoute",
    "ImplementationRouter",
    "ImplementationTarget",
    "MigrationMode",
    "RouteRule",
    "deep_module_interface",
]
