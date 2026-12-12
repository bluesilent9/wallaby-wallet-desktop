"""Pack Blender frames for the installed WebEngine view (requires Pillow)."""
import sys
from pathlib import Path
from PIL import Image

source, destination = map(Path, sys.argv[1:])
destination.mkdir(parents=True, exist_ok=True)


def atlas(name, frames, columns, quality=88):
    first = Image.open(source / (frames[0] + '.png'))
    width, height = first.size
    rows = (len(frames) + columns - 1) // columns
    sheet = Image.new('RGBA', (columns * width, rows * height))
    for position, frame in enumerate(frames):
        with Image.open(source / (frame + '.png')) as image:
            sheet.paste(image, ((position % columns) * width, (position // columns) * height))
    sheet.save(destination / (name + '.webp'), 'WEBP', quality=quality, method=6)


for color in ('red', 'green'):
    atlas(color, [f'{color}-{i:03}' for i in range(101)], 11)
atlas('well', [f'well-{i:02}' for i in range(1, 9)], 8)
atlas('drain', [f'drain-{i:02}' for i in range(11)], 11)
atlas('prism', [f'prism-{i:02}' for i in range(42)], 42, 94)
atlas('floor', ['floor'], 1)
atlas('bubble', ['bubble'], 1, 94)
