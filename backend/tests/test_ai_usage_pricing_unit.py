from app.modules.ai.usage.pricing import estimate_cost, parse_price_table


def test_parse_and_estimate_with_price() -> None:
    table = parse_price_table(
        '{"gpt":{"input_per_1m":1.0,"output_per_1m":2.0,"currency":"CNY"}}'
    )
    cost, currency, ok = estimate_cost(
        model="gpt", prompt_tokens=1_000_000, completion_tokens=500_000, price_table=table
    )
    assert ok is True
    assert currency == "CNY"
    assert cost == 2.0


def test_estimate_without_price() -> None:
    cost, currency, ok = estimate_cost(
        model="unknown", prompt_tokens=100, completion_tokens=50, price_table={}
    )
    assert ok is False
    assert cost is None
    assert currency is None


def test_wildcard_price() -> None:
    table = parse_price_table('{"*":{"input_per_1m":2,"output_per_1m":8}}')
    cost, _, ok = estimate_cost(
        model="any-model", prompt_tokens=500_000, completion_tokens=250_000, price_table=table
    )
    assert ok
    assert cost == 1.0 + 2.0
