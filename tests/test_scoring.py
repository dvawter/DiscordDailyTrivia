from bot.models.question import answers_match, normalize_answer


def test_answer_normalization_ignores_case_unicode_width_and_extra_spaces():
    assert normalize_answer("  ＨＥＬＬＯ   World ") == "hello world"
    assert answers_match("  THE   ANSWER ", "the answer")


def test_answer_comparison_does_not_ignore_different_words():
    assert not answers_match("answer", "another answer")
