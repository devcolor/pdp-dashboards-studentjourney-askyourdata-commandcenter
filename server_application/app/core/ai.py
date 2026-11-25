"""The AI models a college can allow: one list, read by Command Center › AI Settings and by what
calls the model, so a college can only allow a model the app can actually reach. Ids are the
provider's own model ids.
"""

from dataclasses import dataclass


@dataclass(frozen=True)
class AiModel:
    id: str
    label: str
    # What it's good for, as AI Settings explains it. Which features use it is worked out from the
    # server's settings (services/ai_settings.py: model_uses), so it isn't written here.
    note: str


AI_MODELS: list[AiModel] = [
    AiModel(
        "claude-opus-4-7",
        "Claude Opus 4.7",
        "The earlier Opus, kept for the features built with it",
    ),
    AiModel(
        "claude-haiku-4-5",
        "Claude Haiku 4.5",
        "The earlier Haiku, kept for the features built with it",
    ),
    AiModel(
        "claude-sonnet-5-5",
        "Claude Sonnet 5.5",
        "Everyday analysis: careful work at a moderate cost",
    ),
    AiModel(
        "claude-haiku-5-5",
        "Claude Haiku 5.5",
        "Quick, simple reading and short summaries, at the lowest cost",
    ),
    AiModel(
        "claude-opus-5-5",
        "Claude Opus 5.5",
        "Deep reasoning and research across many findings; costs the most",
    ),
]

AI_MODEL_IDS: list[str] = [model.id for model in AI_MODELS]
AI_MODEL_LABELS: dict[str, str] = {model.id: model.label for model in AI_MODELS}
