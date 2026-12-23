"""Các phép đo nhỏ cho đánh giá OCR và trích xuất."""

import re
import unicodedata


def normalize_value(value: object) -> str:
    """NFC và gom khoảng trắng."""
    text = unicodedata.normalize("NFC", "" if value is None else str(value))
    return re.sub(r"\s+", " ", text).strip()


def levenshtein(left: str, right: str) -> int:
    """Khoảng cách chỉnh sửa giữa hai chuỗi."""
    left = unicodedata.normalize("NFC", left)
    right = unicodedata.normalize("NFC", right)
    previous = list(range(len(right) + 1))
    for row, character in enumerate(left, 1):
        current = [row]
        for column, other in enumerate(right, 1):
            current.append(min(current[-1] + 1, previous[column] + 1,
                               previous[column - 1] + (character != other)))
        previous = current
    return previous[-1]


def _sequence_distance(left: list, right: list) -> int:
    previous = list(range(len(right) + 1))
    for row, item in enumerate(left, 1):
        current = [row]
        for column, other in enumerate(right, 1):
            current.append(min(current[-1] + 1, previous[column] + 1,
                               previous[column - 1] + (item != other)))
        previous = current
    return previous[-1]


def character_error_rate(expected: str, got: str) -> float:
    """CER, với mẫu rỗng có mẫu số là một."""
    expected = normalize_value(expected)
    got = normalize_value(got)
    return levenshtein(expected, got) / max(1, len(expected))


def word_error_rate(expected: str, got: str) -> float:
    """WER theo các từ sau khi gom khoảng trắng."""
    expected_words = normalize_value(expected).split()
    got_words = normalize_value(got).split()
    return _sequence_distance(expected_words, got_words) / max(1, len(expected_words))


def f1_score(precision: float, recall: float) -> float:
    """Tính F1 từ precision và recall."""
    if precision + recall == 0:
        return 0.0
    return 2 * precision * recall / (precision + recall)


def scores(true_values: list[str | None], predicted_values: list[str | None]) -> dict[str, float | int]:
    """Đếm TP, FP, FN bằng so sánh chính xác sau chuẩn hóa."""
    tp = fp = fn = 0
    size = max(len(true_values), len(predicted_values))
    for index in range(size):
        expected = true_values[index] if index < len(true_values) else None
        got = predicted_values[index] if index < len(predicted_values) else None
        expected_text = normalize_value(expected)
        got_text = normalize_value(got)
        if expected_text and got_text and expected_text == got_text:
            tp += 1
        elif expected_text and got_text:
            fp += 1
            fn += 1
        elif expected_text:
            fn += 1
        elif got_text:
            fp += 1
    precision = tp / (tp + fp) if tp + fp else 0.0
    recall = tp / (tp + fn) if tp + fn else 0.0
    return {"tp": tp, "fp": fp, "fn": fn, "precision": precision,
            "recall": recall, "f1": f1_score(precision, recall)}
