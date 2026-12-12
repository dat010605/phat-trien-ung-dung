"""Core package"""

__all__ = [
    "GitHubClient",
    "SequentialPipeline",
    "AgentContext",
    "PipelineStep",
    "Orchestrator",
    "ReportGenerator",
]

def __getattr__(name: str):
    if name in ("SequentialPipeline", "AgentContext", "PipelineStep"):
        from .pipeline import SequentialPipeline, AgentContext, PipelineStep
        return {"SequentialPipeline": SequentialPipeline, "AgentContext": AgentContext, "PipelineStep": PipelineStep}[name]
    if name == "GitHubClient":
        from .github_client import GitHubClient
        return GitHubClient
    if name == "Orchestrator":
        from .orchestrator import Orchestrator
        return Orchestrator
    if name == "ReportGenerator":
        from .report_generator import ReportGenerator
        return ReportGenerator
    raise AttributeError(f"module {__name__!r} has no attribute {name!r}")
