"""Execution-accuracy comparison tests."""
from veriquery.evaluation.compare import fingerprint, norm, relaxed_match, strict_match

GOLD = [("Rock", 826.65), ("Latin", 382.14)]


def test_float_noise_is_ignored():
    assert strict_match(GOLD, [("Rock", 826.6500000001), ("Latin", 382.14)], order_matters=True)


def test_null_never_equals_zero():
    assert norm(None) is None and norm(0) == 0
    assert not strict_match([(None,)], [(0,)], order_matters=False)


def test_row_order_only_matters_when_asked():
    rev = list(reversed(GOLD))
    assert strict_match(GOLD, rev, order_matters=False)
    assert not strict_match(GOLD, rev, order_matters=True)


def test_relaxed_allows_extra_and_reordered_columns():
    pred = [(1, 826.65, "Rock"), (2, 382.14, "Latin")]   # GenreId added, columns swapped
    assert not strict_match(GOLD, pred, order_matters=True)
    assert relaxed_match(GOLD, pred, order_matters=True)


def test_relaxed_still_rejects_wrong_values():
    assert not relaxed_match(GOLD, [("Rock", 826.65), ("Latin", 999.0)], order_matters=False)


def test_relaxed_rejects_wrong_row_count():
    assert not relaxed_match(GOLD, GOLD[:1], order_matters=False)


def test_relaxed_rejects_missing_column():
    assert not relaxed_match(GOLD, [("Rock",), ("Latin",)], order_matters=False)


def test_relaxed_respects_row_order_when_it_matters():
    pred = [(382.14, "Latin"), (826.65, "Rock")]
    assert relaxed_match(GOLD, pred, order_matters=False)
    assert not relaxed_match(GOLD, pred, order_matters=True)


def test_empty_results_match():
    assert relaxed_match([], [], order_matters=False)


def test_fingerprint_is_order_insensitive_unless_order_matters():
    a = fingerprint(["g", "r"], GOLD, order_matters=False)
    assert a == fingerprint(["g", "r"], list(reversed(GOLD)), order_matters=False)
    assert fingerprint(["g", "r"], GOLD, True) != fingerprint(["g", "r"], list(reversed(GOLD)), True)
