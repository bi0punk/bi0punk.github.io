"""Editorial automation engine for the technical journal."""

from .pipeline import GenerationRequest, generate_post

__all__ = ["GenerationRequest", "generate_post"]
