from app.modules.rag.evaluation.judge import average_scores, parse_judge_response


def test_parse_judge_valid_json() -> None:
    raw = '{"faithfulness": 0.8, "relevancy": 0.5, "correctness": 1}'
    scores = parse_judge_response(raw)
    assert scores["faithfulness"] == 0.8
    assert scores["relevancy"] == 0.5
    assert scores["correctness"] == 1.0


def test_parse_judge_embedded_json_and_clamp() -> None:
    raw = '评语如下：{"faithfulness": 1.5, "answer_relevancy": -1, "correctness": 0.2}完'
    scores = parse_judge_response(raw)
    assert scores["faithfulness"] == 1.0
    assert scores["relevancy"] == 0.0
    assert scores["correctness"] == 0.2


def test_parse_judge_invalid() -> None:
    scores = parse_judge_response("not-json")
    assert scores == {"faithfulness": None, "relevancy": None, "correctness": None}


def test_parse_judge_missing_dims() -> None:
    scores = parse_judge_response('{"faithfulness": 0.3}')
    assert scores["faithfulness"] == 0.3
    assert scores["relevancy"] is None
    assert scores["correctness"] is None


def test_average_scores_skip_none() -> None:
    items = [
        {"faithfulness": 1.0, "relevancy": None},
        {"faithfulness": None, "relevancy": 0.5},
        {"faithfulness": 0.5, "relevancy": 0.5},
    ]
    assert average_scores(items, "faithfulness") == 0.75
    assert average_scores(items, "relevancy") == 0.5
    assert average_scores(items, "correctness") is None
