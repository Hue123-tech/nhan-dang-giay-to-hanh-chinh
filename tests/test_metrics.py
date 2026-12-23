from app.metrics import character_error_rate, levenshtein, scores, word_error_rate


def test_levenshtein_hand_computed():
    assert levenshtein("kitten", "sitting") == 3


def test_error_rates_normalize_nfc_and_whitespace():
    assert character_error_rate("a  cafe\u0301", "a café") == 0
    assert word_error_rate("một hai ba", "một bốn ba") == 1 / 3


def test_scores_wrong_missing_and_extra_values():
    result = scores(["đúng", "sai", "thiếu", None], ["đúng", "khác", None, "thừa"])
    assert result["tp"] == 1
    assert result["fp"] == 2
    assert result["fn"] == 2
    assert result["precision"] == 1 / 3
    assert result["recall"] == 1 / 3
