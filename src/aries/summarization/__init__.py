"""Sumarização extrativa experimental; sem geração ou confirmação científica."""

from .baseline import ExtractiveBaseline
from .contracts import Summarizer, SummaryResult

__all__ = ["ExtractiveBaseline", "Summarizer", "SummaryResult"]
