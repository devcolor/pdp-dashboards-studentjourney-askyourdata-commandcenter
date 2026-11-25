"""What every AI question box checks: no student identifiers, and no questions about one person.

The identifier pattern and its warning are sent with GET /askme-with-ai/status, so a page checks a
question the same way before sending it, and one naming a student is never sent at all.
"""

import re

from app.core.service_errors import BadRequest

# Conservative detection only, not a claim that every possible identifier can be recognized:
# bare numbers of 7+ digits (college ids are often 7) or "student 12345"; a year or a count with
# commas passes. Written to read the same in Python and JavaScript, case-insensitive.
IDENTIFIER_PATTERN = (
    r"\b[\w.+%-]+@[\w.-]+\.[a-z]{2,}\b|\b\d{3}-\d{2}-\d{4}\b|\b\d{7,}\b|"
    r"\b[0-9a-f]{8}-[0-9a-f]{4}-[0-9a-f]{4}-[0-9a-f]{4}-[0-9a-f]{12}\b|"
    r"\bstudent[\s_-]*(?:id|number|key|identifier)\b|\bstudent[\s#_-]*\d{5,}\b"
)
IDENTIFIER_WARNING = (
    "Ask about groups or college-wide measures, not student identifiers or email addresses."
)
_IDENTIFIER = re.compile(IDENTIFIER_PATTERN, re.IGNORECASE)


def check_question(question: str) -> None:
    if _IDENTIFIER.search(question):
        raise BadRequest(IDENTIFIER_WARNING)


# A name can't be told from a place ("Grand Rapids") by a pattern, so the AI that reads a question
# flags one about one person: it's declined, and the question isn't kept in the activity log.
ONE_PERSON_RULE = """If the question is about one person, a student named or described so that one
person could be picked out, set about_one_person true and leave everything else empty: questions
are answered for groups of students only."""
ONE_PERSON_REASON = (
    "Askme answers questions about groups of students, not one person. "
    "Try asking about a group, like students who were tutored."
)
QUESTION_NOT_KEPT = "[question not kept: it was about one person]"
