"""Every gold question must be reviewed by a team member other than its author.

The course requires gold answers to be "independently checked"; this test keeps
that true as the gold set grows. Review with: python scripts/review_gold.py G01-G15
"""
from test_gold import all_questions


def test_every_gold_question_has_been_reviewed_by_a_second_member():
    pending = [q["id"] for q in all_questions() if not q["reviewer"]]
    assert not pending, f"not reviewed yet: {pending}"
    same = [q["id"] for q in all_questions() if q["reviewer"] == q["author"]]
    assert not same, f"reviewed by their own author: {same}"
