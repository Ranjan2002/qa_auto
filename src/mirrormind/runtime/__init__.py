"""MirrorMind Runtime — the operating system that coordinates all engines.

The Runtime performs no QA. It provides dependency injection, lifecycle and
session management, pipeline orchestration, scheduling, configuration, state
management, metrics, hooks and event coordination — keeping every engine
independent (no engine instantiates or imports another).
"""

from __future__ import annotations

from .config import (
    ExecutionMode,
    RuntimeConfig,
    load_runtime_config,
)
from .container import DIContainer
from .context import RuntimeContext
from .exceptions import (
    ConfigurationError,
    DependencyResolutionError,
    DuplicateServiceError,
    LifecycleError,
    MirrorMindRuntimeError,
    PipelineError,
    RuntimeStateError,
    SchedulerError,
    ServiceNotFoundError,
    SessionError,
    StageExecutionError,
)
from .hooks import HookCallback, HookManager, HookType
from .metrics import MetricsCollector
from .models import (
    DualSessionSnapshot,
    MetricsSnapshot,
    PipelineResult,
    PipelineStatus,
    SessionRole,
    SessionSnapshot,
    StageResult,
    StageScope,
    StageStatus,
    Task,
    TaskPriority,
    TargetApplication,
)
from .orchestrator import Orchestrator
from .pipeline import (
    BaseStage,
    BugStage,
    ComparisonStage,
    DifferenceStage,
    ExecutionStage,
    ExplorerStage,
    ObservationStage,
    Pipeline,
    ReportingStage,
    StrategyStage,
    ValidationStage,
)
from .registry import ServiceRegistry
from .runtime import MirrorMindRuntime
from .scheduler import (
    CoverageBasedStrategy,
    FIFOStrategy,
    PriorityStrategy,
    RiskBasedStrategy,
    Scheduler,
    SchedulingStrategy,
)
from .services import EventPublisher, ServiceKey, StageRunner, invoke_runner
from .session import DualSession, RuntimeSession
from .state_machine import RuntimeState, StateMachine

__all__ = [
    "BaseStage",
    "BugStage",
    "ComparisonStage",
    "ConfigurationError",
    "CoverageBasedStrategy",
    "DIContainer",
    "DependencyResolutionError",
    "DifferenceStage",
    "DualSession",
    "DualSessionSnapshot",
    "DuplicateServiceError",
    "EventPublisher",
    "ExecutionMode",
    "ExecutionStage",
    "ExplorerStage",
    "FIFOStrategy",
    "HookCallback",
    "HookManager",
    "HookType",
    "LifecycleError",
    "MetricsCollector",
    "MetricsSnapshot",
    "MirrorMindRuntime",
    "MirrorMindRuntimeError",
    "ObservationStage",
    "Orchestrator",
    "Pipeline",
    "PipelineError",
    "PipelineResult",
    "PipelineStatus",
    "PriorityStrategy",
    "ReportingStage",
    "RiskBasedStrategy",
    "RuntimeConfig",
    "RuntimeContext",
    "RuntimeState",
    "RuntimeStateError",
    "Scheduler",
    "SchedulerError",
    "SchedulingStrategy",
    "ServiceKey",
    "ServiceNotFoundError",
    "ServiceRegistry",
    "SessionError",
    "SessionRole",
    "SessionSnapshot",
    "StageExecutionError",
    "StageResult",
    "StageRunner",
    "StageScope",
    "StageStatus",
    "StateMachine",
    "StrategyStage",
    "Task",
    "TaskPriority",
    "TargetApplication",
    "ValidationStage",
    "invoke_runner",
    "load_runtime_config",
]
