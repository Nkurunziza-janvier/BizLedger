"""Generate application icons and Windows installer graphics from BizLedger's vector logo."""

from __future__ import annotations

import os
import sys
from pathlib import Path

os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")

from PIL import Image, ImageDraw, ImageFont
from PySide6.QtCore import QBuffer, QIODevice, QPointF, QRectF, Qt
from PySide6.QtGui import QColor, QLinearGradient, QPainter, QPainterPath, QPixmap
from PySide6.QtWidgets import QApplication

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))

from app.ui.icons import logo_pixmap  # noqa: E402


def _pixmap_to_pil(pixmap: QPixmap) -> Image.Image:
    buf = QBuffer()
    buf.open(QIODevice.OpenModeFlag.WriteOnly)
    pixmap.save(buf, "PNG")
    data = bytes(buf.data())
    from io import BytesIO

    return Image.open(BytesIO(data)).convert("RGBA")


def generate_icon_files(app_res_dir: Path) -> None:
    app_res_dir.mkdir(parents=True, exist_ok=True)
    sizes = [16, 24, 32, 48, 64, 128, 256]
    # Render crisp 1x target images from logo_pixmap (which renders at 2x DPR)
    frames: list[Image.Image] = []
    for size in sizes:
        px = logo_pixmap(size)
        img = _pixmap_to_pil(px).resize((size, size), Image.Resampling.LANCZOS)
        frames.append(img)

    # Save 256x256 PNG
    png_path = app_res_dir / "bizledger.png"
    frames[-1].save(png_path, format="PNG")

    # Save multi-resolution Windows ICO
    ico_path = app_res_dir / "bizledger.ico"
    frames[-1].save(
        ico_path,
        format="ICO",
        sizes=[(s, s) for s in sizes],
        append_images=frames[:-1],
    )
    print(f"Generated {ico_path} and {png_path}")


def _find_font(bold: bool = False) -> ImageFont.FreeTypeFont | ImageFont.ImageFont:
    candidates = (
        [
            r"C:\Windows\Fonts\segoeuib.ttf",
            r"C:\Windows\Fonts\arialbd.ttf",
            "/usr/share/fonts/truetype/dejavu/DejaVuSans-Bold.ttf",
        ]
        if bold
        else [
            r"C:\Windows\Fonts\segoeui.ttf",
            r"C:\Windows\Fonts\arial.ttf",
            "/usr/share/fonts/truetype/dejavu/DejaVuSans.ttf",
        ]
    )
    size = 20 if bold else 11
    for path in candidates:
        if Path(path).is_file():
            return ImageFont.truetype(path, size=size)
    return ImageFont.load_default()


def generate_installer_bmps(assets_dir: Path) -> None:
    assets_dir.mkdir(parents=True, exist_ok=True)

    # 164 x 314 Inno Setup left sidebar image
    sidebar = QPixmap(164, 314)
    sidebar.fill(QColor("#072C22"))
    painter = QPainter(sidebar)
    painter.setRenderHint(QPainter.RenderHint.Antialiasing)

    grad = QLinearGradient(0, 0, 164, 314)
    grad.setColorAt(0.0, QColor("#06251C"))
    grad.setColorAt(0.55, QColor("#0B543E"))
    grad.setColorAt(1.0, QColor("#118560"))
    painter.fillRect(0, 0, 164, 314, grad)

    # Subtle decorative geometric arcs
    painter.setPen(Qt.PenStyle.NoPen)
    painter.setBrush(QColor(255, 255, 255, 14))
    painter.drawEllipse(QPointF(140, 40), 75, 75)
    painter.drawEllipse(QPointF(20, 290), 90, 90)

    # Centered BizLedger emblem
    badge = logo_pixmap(76)
    painter.drawPixmap(QRectF(44, 62, 76, 76), badge, QRectF(0, 0, badge.width(), badge.height()))

    # Subtle bottom gold accent line
    accent = QPainterPath()
    accent.addRoundedRect(QRectF(56, 232, 52, 3), 1.5, 1.5)
    painter.fillPath(accent, QColor("#F59E0B"))
    painter.end()

    sidebar_img = _pixmap_to_pil(sidebar).convert("RGB")
    draw = ImageDraw.Draw(sidebar_img)
    title_font = _find_font(bold=True)
    sub_font = _find_font(bold=False)
    draw.text((82, 162), "BizLedger", fill="#FFFFFF", font=title_font, anchor="mm")
    draw.multiline_text(
        (82, 198),
        "Offline business\n& ledger manager",
        fill="#BEE8D7",
        font=sub_font,
        anchor="mm",
        align="center",
        spacing=3,
    )
    sidebar_bmp = assets_dir / "wizard_sidebar.bmp"
    sidebar_img.save(sidebar_bmp, format="BMP")

    # 55 x 55 Inno Setup top-right header image on white background
    small = QPixmap(55, 55)
    small.fill(QColor("#FFFFFF"))
    sp = QPainter(small)
    sp.setRenderHint(QPainter.RenderHint.Antialiasing)
    badge_sm = logo_pixmap(44)
    sp.drawPixmap(QRectF(5.5, 5.5, 44, 44), badge_sm, QRectF(0, 0, badge_sm.width(), badge_sm.height()))
    sp.end()

    small_img = _pixmap_to_pil(small).convert("RGB")
    small_bmp = assets_dir / "wizard_small.bmp"
    small_img.save(small_bmp, format="BMP")
    print(f"Generated {sidebar_bmp} and {small_bmp}")


def main() -> int:
    app = QApplication.instance() or QApplication([])
    _ = app
    generate_icon_files(ROOT / "app" / "resources")
    generate_installer_bmps(ROOT / "installer" / "assets")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
