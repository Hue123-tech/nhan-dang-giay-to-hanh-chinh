"""Đánh giá pipeline trên bộ ảnh mẫu."""

import argparse
import json
import sys
import time
from collections import defaultdict
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

from app.metrics import f1_score, levenshtein, normalize_value, scores, word_error_rate
from app.pipeline import process
from app.text import parse_date
from app.ocr import LocalOcrEngine


TYPE_NAMES = {
    "administrative": "Văn bản hành chính",
    "citizen_id": "Căn cước công dân",
    "birth_certificate": "Giấy khai sinh",
    "driver_license": "Giấy phép lái xe",
}


def value_for(name: str, value: object) -> str:
    """Chuẩn hóa ngày và giá trị trường."""
    text = normalize_value(value)
    if name.endswith("date") or name in {"issue_date", "valid_until"}:
        return parse_date(text) or text
    return text


def field_values(result) -> dict[str, str]:
    return {field.name: value_for(field.name, field.value) for field in result.extraction.fields if field.value}


def type_scores(rows: list[dict]) -> dict[str, dict]:
    types = sorted({row["expected_type"] for row in rows} | {row["got_type"] for row in rows})
    output = {}
    for kind in types:
        expected = [kind == row["expected_type"] for row in rows]
        got = [kind == row["got_type"] for row in rows]
        output[kind] = scores(["1" if item else None for item in expected], ["1" if item else None for item in got])
    return output


def evaluate(data_dir: Path, limit: int | None, engine) -> dict:
    truth = json.loads((data_dir / "ground_truth.json").read_text(encoding="utf-8"))
    truth = truth[:limit] if limit is not None else truth
    rows = []
    field_pairs = defaultdict(list)
    errors = []
    cer_distance = cer_length = wer_distance = wer_length = 0
    for index, item in enumerate(truth, 1):
        path = data_dir / item["file"]
        started = time.perf_counter()
        result = process(path.read_bytes(), path.name, engine)
        seconds = time.perf_counter() - started
        predicted = field_values(result)
        expected = {key: value_for(key, value) for key, value in item.get("fields", {}).items()}
        names = sorted(set(expected) | set(predicted))
        for name in names:
            wanted = expected.get(name)
            got = predicted.get(name)
            field_pairs[name].append((wanted, got))
            if wanted and got:
                cer_distance += levenshtein(normalize_value(wanted), normalize_value(got))
                cer_length += max(1, len(normalize_value(wanted)))
                expected_words = normalize_value(wanted).split()
                wer_distance += word_error_rate(wanted, got) * max(1, len(expected_words))
                wer_length += max(1, len(expected_words))
            if normalize_value(wanted) != normalize_value(got):
                errors.append({"file": item["file"], "field": name, "expected": wanted, "got": got})
        rows.append({"file": item["file"], "expected_type": item["type"], "got_type": result.extraction.doc_type.value,
                     "seconds": seconds, "fields": expected, "predicted": predicted})
        print(f"[{index}/{len(truth)}] {item['file']}", file=sys.stderr)
    field_metrics = {}
    for name, pairs in field_pairs.items():
        field_metrics[name] = scores([pair[0] for pair in pairs], [pair[1] for pair in pairs])
    correct_types = sum(row["expected_type"] == row["got_type"] for row in rows)
    return {"n": len(rows), "document_type_accuracy": correct_types / len(rows) if rows else 0.0,
            "cer_on_field_values": cer_distance / cer_length if cer_length else 0.0,
            "wer_on_field_values": wer_distance / wer_length if wer_length else 0.0,
            "seconds_per_document": sum(row["seconds"] for row in rows) / len(rows) if rows else 0.0,
            "document_type_metrics": type_scores(rows), "field_metrics": field_metrics,
            "wrong_fields": errors, "documents": rows}


def percent(value: float) -> str:
    return f"{value * 100:.1f}%".replace(".", ",")


def metric_row(name: str, metric: dict) -> str:
    return (f"| {name} | {metric['tp']}/{metric['tp'] + metric['fn']} | {percent(metric['precision'])} "
            f"| {percent(metric['recall'])} | {percent(metric['f1'])} |")


def add_counts(metrics: list[dict]) -> dict:
    """Cộng TP, FP, FN của nhiều trường rồi tính lại precision, recall, F1."""
    tp = sum(item["tp"] for item in metrics)
    fp = sum(item["fp"] for item in metrics)
    fn = sum(item["fn"] for item in metrics)
    precision = tp / (tp + fp) if tp + fp else 0.0
    recall = tp / (tp + fn) if tp + fn else 0.0
    return {"tp": tp, "fn": fn, "precision": precision, "recall": recall, "f1": f1_score(precision, recall)}


def fields_by_type(documents: list[dict]) -> dict[str, dict]:
    """Độ đúng của các trường, gộp theo loại giấy tờ."""
    groups = defaultdict(list)
    for row in documents:
        names = sorted(set(row["fields"]) | set(row["predicted"]))
        groups[row["expected_type"]].append(scores([row["fields"].get(name) for name in names],
                                                    [row["predicted"].get(name) for name in names]))
    return {kind: add_counts(metrics) for kind, metrics in groups.items()}


def markdown(report: dict, title: str) -> str:
    total = add_counts(list(report["field_metrics"].values()))
    header = ["| Đúng | Precision | Recall | F1 |", "|---|---:|---:|---:|---:|"]
    seconds = f"{report['seconds_per_document']:.1f}".replace(".", ",")
    lines = [f"# {title}", "", "Số liệu dưới đây đến từ ảnh tổng hợp và không đại diện cho ảnh scan thật.", "",
             f"## Tổng quan ({report['n']} giấy tờ)", "", "| Chỉ số | Giá trị |", "|---|---:|",
             f"| Nhận đúng loại giấy tờ | {percent(report['document_type_accuracy'])} |",
             f"| Trường đúng hoàn toàn | {total['tp']}/{total['tp'] + total['fn']} ({percent(total['recall'])}) |",
             f"| F1 trên tất cả các trường | {percent(total['f1'])} |",
             f"| CER trên giá trị trường | {percent(report['cer_on_field_values'])} |",
             f"| WER trên giá trị trường | {percent(report['wer_on_field_values'])} |",
             f"| Thời gian mỗi giấy tờ | {seconds} giây |"]
    lines += ["", "## Trích xuất theo loại giấy tờ", "", "| Loại " + header[0], header[1]]
    lines += [metric_row(TYPE_NAMES.get(kind, kind), metric) for kind, metric in fields_by_type(report["documents"]).items()]
    lines += ["", "## Trích xuất theo trường", "", "| Trường " + header[0], header[1]]
    lines += [metric_row(name, metric) for name, metric in report["field_metrics"].items()]
    lines += ["", "## Các trường sai", "", "| Tệp | Trường | Đúng ra là | Máy đọc |", "|---|---|---|---|"]
    lines += [f"| {error['file']} | {error['field']} | {error['expected'] or ''} | {error['got'] or ''} |"
              for error in report["wrong_fields"]]
    return "\n".join(lines) + "\n"


def main() -> None:
    parser = argparse.ArgumentParser()
    parser.add_argument("--data", type=Path, default=Path("samples"))
    parser.add_argument("--out", type=Path, default=Path("reports"))
    parser.add_argument("--limit", type=int)
    parser.add_argument("--name", default="Đánh giá pipeline")
    args = parser.parse_args()
    report = evaluate(args.data, args.limit, LocalOcrEngine())
    args.out.mkdir(parents=True, exist_ok=True)
    (args.out / "evaluation.json").write_text(json.dumps(report, ensure_ascii=False, indent=2), encoding="utf-8")
    (args.out / "evaluation.md").write_text(markdown(report, args.name), encoding="utf-8")
    print(markdown(report, args.name), end="")


if __name__ == "__main__":
    main()
