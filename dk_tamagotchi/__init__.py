"""DK-Tamagotchi-AI 패키지."""

from .engine import INTERVIEW_QUESTIONS, MILESTONES, STAGES, TamagotchiEngine, stage_for
from .model import MiniGPT, ModelConfig, build_model
from .tokenizer import JamoTokenizer

__all__ = [
    "TamagotchiEngine",
    "STAGES",
    "MILESTONES",
    "INTERVIEW_QUESTIONS",
    "stage_for",
    "JamoTokenizer",
    "MiniGPT",
    "ModelConfig",
    "build_model",
]

__version__ = "0.1.0"
