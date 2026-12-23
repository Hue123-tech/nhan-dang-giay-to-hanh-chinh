"""Tải cấu hình và trọng số VietOCR vào thư mục models."""

from pathlib import Path
from urllib.request import urlopen

from vietocr.tool.config import Cfg

MODEL_DIR = Path(__file__).resolve().parent.parent / "models"
NAME = "vgg_transformer"


def download(url: str, destination: Path) -> None:
    """Tải vào tệp tạm trước, tải xong mới đổi tên để không để lại tệp hỏng."""
    temporary = destination.with_suffix(".part")
    with urlopen(url, timeout=60) as response, temporary.open("wb") as output:
        while chunk := response.read(1024 * 1024):
            output.write(chunk)
    temporary.replace(destination)


def main(model_dir: Path = MODEL_DIR) -> None:
    model_dir.mkdir(parents=True, exist_ok=True)
    config = Cfg.load_config_from_name(NAME)
    config.save(str(model_dir / f"{NAME}.yml"))
    weights = model_dir / f"{NAME}.pth"
    if not weights.is_file():
        print("Đang tải mô hình, khoảng 150 MB...")
        download(config["weights"], weights)
    print("Đã có đủ mô hình trong", model_dir)


if __name__ == "__main__":
    main()
