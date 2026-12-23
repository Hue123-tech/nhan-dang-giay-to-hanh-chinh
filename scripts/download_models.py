"""Tải cấu hình và trọng số VietOCR cần thiết."""

from pathlib import Path
from urllib.request import urlopen


ROOT = Path(__file__).resolve().parent.parent
MODEL_DIR = ROOT / "models"
CONFIG_URL = "https://raw.githubusercontent.com/pbcquoc/vietocr/master/config/vgg-transformer.yml"
WEIGHTS_URL = "https://vocr.vn/data/vietocr/vgg_transformer.pth"


def download(url: str, destination: Path) -> None:
    """Tải một tệp nếu tệp chưa có."""
    if destination.is_file():
        return
    with urlopen(url, timeout=60) as response, destination.open("wb") as output:
        while chunk := response.read(1024 * 1024):
            output.write(chunk)


def main() -> None:
    """Tải các tệp mô hình vào thư mục models."""
    MODEL_DIR.mkdir(parents=True, exist_ok=True)
    download(CONFIG_URL, MODEL_DIR / "vgg_transformer.yml")
    download(WEIGHTS_URL, MODEL_DIR / "vgg_transformer.pth")


if __name__ == "__main__":
    main()
