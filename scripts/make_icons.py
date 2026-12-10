"""Render ClearTube icons for the extension and the Apple app targets."""
import json
from pathlib import Path
from PIL import Image, ImageDraw

ROOT = Path(__file__).resolve().parent.parent
S = 1024


def render(rounded: bool) -> Image.Image:
    img = Image.new("RGBA", (S, S), (0, 0, 0, 0))
    d = ImageDraw.Draw(img)
    # background: vertical gradient, rounded square (Apple masks its own corners)
    grad = Image.new("RGBA", (S, S))
    gd = ImageDraw.Draw(grad)
    top, bot = (239, 68, 68), (159, 18, 57)
    for y in range(S):
        t = y / (S - 1)
        gd.line([(0, y), (S, y)], fill=tuple(int(a + (b - a) * t) for a, b in zip(top, bot)) + (255,))
    mask = Image.new("L", (S, S), 0)
    ImageDraw.Draw(mask).rounded_rectangle([0, 0, S - 1, S - 1], radius=230 if rounded else 0, fill=255)
    img.paste(grad, (0, 0), mask)
    # play triangle
    d.polygon([(380, 290), (380, 734), (760, 512)], fill=(255, 255, 255, 255))
    # filter slash
    d.line([(250, 800), (800, 230)], fill=(255, 255, 255, 255), width=70)
    d.line([(250, 800), (800, 230)], fill=(190, 30, 60, 255), width=26)
    return img


ext = render(rounded=True)
for n in (16, 32, 48, 128, 256, 512):
    ext.resize((n, n), Image.LANCZOS).save(ROOT / f"extension/icons/icon-{n}.png")

assets = ROOT / "apple/Shared/Assets.xcassets"
app_dir = assets / "AppIcon.appiconset"
app_dir.mkdir(parents=True, exist_ok=True)
render(rounded=False).convert("RGB").save(app_dir / "icon-ios-1024.png")
images = [{"filename": "icon-ios-1024.png", "idiom": "universal", "platform": "ios", "size": "1024x1024"}]
# macOS still wants every size; its icons carry their own rounded shape.
for pt in (16, 32, 128, 256, 512):
    for scale in (1, 2):
        name = f"icon-mac-{pt}@{scale}x.png"
        ext.resize((pt * scale, pt * scale), Image.LANCZOS).save(app_dir / name)
        images.append({"filename": name, "idiom": "mac", "scale": f"{scale}x", "size": f"{pt}x{pt}"})
info = {"author": "xcode", "version": 1}
(app_dir / "Contents.json").write_text(json.dumps({"images": images, "info": info}, indent=2))

logo = assets / "Logo.imageset"
logo.mkdir(exist_ok=True)
ext.resize((512, 512), Image.LANCZOS).save(logo / "logo.png")
(logo / "Contents.json").write_text(json.dumps(
    {"images": [{"filename": "logo.png", "idiom": "universal"}], "info": info}, indent=2))
(assets / "Contents.json").write_text(json.dumps({"info": info}, indent=2))
print("icons written")
