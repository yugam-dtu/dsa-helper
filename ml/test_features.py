from .audit import START, WEEK
from .features import examples
from .predict import load, predict


def test_future_outcome_and_same_second_rating_do_not_change_features():
    ratings = [[START - 1, 900, 1], [START, 1700, 2]]
    a = [[1, START, 1, "C", "WRONG_ANSWER", "PRACTICE"]]
    b = a + [[2, START + WEEK, 1, "C", "OK", "PRACTICE"]]
    first = next(iter(examples(a, ratings, START + WEEK)))
    other = next(iter(examples(b, ratings, START + WEEK)))
    assert first[1] == other[1] and first[1][0] == 900
    assert first[2] == 0 and other[2] == 1
    assert not list(examples(a, ratings, START + WEEK - 1))


def test_serve_training_parity_and_mature_history():
    now = START + WEEK + 2
    ratings = [[START - 1, 1200, 1]]
    rows = [
        [1, START, 1, "A", "OK", "PRACTICE"],
        [2, START + 2, 2, "C", "OK", "PRACTICE"],
    ]
    live = next(iter(examples(rows, ratings, now, [3])))[1]
    offline = list(
        examples(rows + [[3, now, 3, "C", "OK", "PRACTICE"]], ratings, now + WEEK)
    )[-1][1]
    assert live == offline and live[3] == 2 / 3 and live[6] == 0.5
    assert 0 < predict(live, load()) < 1
