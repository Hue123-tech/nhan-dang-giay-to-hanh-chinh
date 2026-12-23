from PIL import Image

from scripts.make_samples import make_lines, render


def test_sample_templates_cover_all_types_and_render_watermark():
    import random

    for kind in ("administrative", "citizen_id", "birth_certificate"):
        fields, lines = make_lines(kind, 0)
        image = render(lines, random.Random(12), 0)
        assert fields and lines
        assert image.size == (1240, 1754)
        watermark = image.crop((930, 1610, 1220, 1740))
        assert any(r > g * 1.5 and r > b * 1.5 for r, g, b in watermark.getdata())

