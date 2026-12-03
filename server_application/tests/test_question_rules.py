import pytest

from app.core.service_errors import BadRequest
from app.services.question_rules import check_question


@pytest.mark.parametrize(
    "question",
    [
        "Show student ID 12345",
        "Analyze 123456789",
        "What if student 1234567 had passed?",
        "How is student #48213 doing?",
        "What about student_key ABCD?",
        "Email person@example.edu",
        "SSN 123-45-6789",
        "Check 550e8400-e29b-41d4-a716-446655440000",
    ],
)
def test_obvious_identifiers_are_rejected(question):
    with pytest.raises(BadRequest):
        check_question(question)


@pytest.mark.parametrize(
    "question",
    [
        "How does retention differ for students tutored in 2024?",
        "What if 120 more students passed gateway math out of 3,338?",
        "Did students 2020 to 2024 persist?",
    ],
)
def test_a_question_about_groups_is_kept(question):
    check_question(question)
