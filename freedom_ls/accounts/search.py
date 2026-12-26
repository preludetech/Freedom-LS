from collections.abc import Callable

from django.db.models import Q

MIN_TERM_LENGTH = 2


def term_condition(
    term: str, *, include_email: bool, or_word: Callable[[str], Q] | None = None
) -> Q:
    """Every word of `term` must match a first name, last name or, when
    asked, the email, so "Jane Smith" finds Jane Smith. No words means
    no narrowing. `or_word` gives a further condition a word may match
    instead."""
    condition = Q()
    for word in term.split():
        word_condition = Q(first_name__icontains=word) | Q(last_name__icontains=word)
        if include_email:
            word_condition |= Q(email__icontains=word)
        if or_word is not None:
            word_condition |= or_word(word)
        condition &= word_condition
    return condition
