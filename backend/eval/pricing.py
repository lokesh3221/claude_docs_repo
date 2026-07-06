from __future__ import annotations

# Approximate on-demand pricing (USD per 1K tokens). Update when model pricing changes.
_MODEL_RATES: dict[str, tuple[float, float]] = {
    "anthropic.claude-sonnet-4-20250514-v1:0": (0.003, 0.015),
    "apac.anthropic.claude-sonnet-4-20250514-v1:0": (0.003, 0.015),
}

_DEFAULT_INPUT_PER_1K = 0.003
_DEFAULT_OUTPUT_PER_1K = 0.015


def calculate_cost(model_id: str, input_tokens: int, output_tokens: int) -> float:
    for key, (input_rate, output_rate) in _MODEL_RATES.items():
        if key in model_id:
            return round(
                (input_tokens / 1000 * input_rate) + (output_tokens / 1000 * output_rate),
                6,
            )
    return round(
        (input_tokens / 1000 * _DEFAULT_INPUT_PER_1K)
        + (output_tokens / 1000 * _DEFAULT_OUTPUT_PER_1K),
        6,
    )
