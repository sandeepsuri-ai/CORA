from app.tokenization import CharacterTokenCounter, TikTokenCounter, estimate_tokens


def test_character_counter_preserves_legacy_estimate() -> None:
    measurement = CharacterTokenCounter().measure("12345")

    assert measurement.tokens == 2
    assert measurement.source == "estimated"
    assert measurement.tokenizer_id == "character-estimate-v1"
    assert estimate_tokens(None) == 1


def test_tiktoken_counter_reports_measured_local_tokens() -> None:
    measurement = TikTokenCounter().measure("hello world", "gpt-4o")

    assert measurement.tokens == 2
    assert measurement.source == "measured_local"
    assert measurement.tokenizer_id == "tiktoken:gpt-4o"


def test_tiktoken_empty_input_is_zero_and_deterministic() -> None:
    counter = TikTokenCounter()

    first = counter.measure("")
    second = counter.measure("")

    assert first == second
    assert first.tokens == 0
    assert first.source == "measured_local"