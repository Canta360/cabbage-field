#!/usr/bin/env python3
"""Draw your GitHub contributions as a field of cabbages.

Writes two animations, wide and narrow, each as a small AVIF and as a WebP for
browsers without AVIF, plus wide-still.webp and narrow-still.webp (first frame
only).
"""
import argparse
import json
import math
import os
import random
import sys
import urllib.error
import urllib.request
from concurrent.futures import ProcessPoolExecutor
from pathlib import Path

from PIL import Image, ImageDraw, ImageFilter, ImageFont

ASSETS = Path(__file__).resolve().parent / "assets"

# Colors
BACKGROUND = "#f1f4e6"
SOIL = "#dfe6cf"
TITLE_COLOR = "#17301d"
TEXT_COLOR = "#4d6350"
SHADOW = (40, 60, 20)

# The sprite sheet: one cabbage per row, rolled a little further in each column.
SPRITE = 100
KINDS = 12
STEPS = 40

SIZES = [0, 0.46, 0.64, 0.82, 1.0]  # cabbage size for each contribution level
SCALE = 2  # images are drawn at twice their display size
NARROW_AVIF = (800, 716)  # phones do not need the full size
FPS = 25
HOLD_MS = 3400  # how long the full field stays still
ROLL_ACCEL = 430  # px/s^2
REGROW_AT = 1.75  # seconds until the first cabbage grows back
GROW_TIME = 0.45

LAYOUTS = {
    "wide": dict(size=(846, 236), cell=29, field_y=17, margin=30,
                 title=(39, 62), text=(19, 118, 28)),
    "narrow": dict(size=(480, 430), cell=28, field_y=210, margin=28,
                   title=(48, 34), text=(26, 104, 36)),
}

QUERY = """query($login: String!) { user(login: $login) { contributionsCollection {
  contributionCalendar { weeks { contributionDays { weekday contributionLevel } } } } } }"""
LEVELS = {"NONE": 0, "FIRST_QUARTILE": 1, "SECOND_QUARTILE": 2,
          "THIRD_QUARTILE": 3, "FOURTH_QUARTILE": 4}


def fetch_weeks(user, token):
    """Return a list of weeks, each a {weekday: level} dict. Sunday is 0."""
    request = urllib.request.Request(
        "https://api.github.com/graphql",
        data=json.dumps({"query": QUERY, "variables": {"login": user}}).encode(),
        headers={"Authorization": f"Bearer {token}", "User-Agent": "cabbage-field"})
    try:
        with urllib.request.urlopen(request, timeout=30) as response:
            reply = json.load(response)
    except urllib.error.HTTPError as error:
        sys.exit(f"GitHub returned {error.code}. Check that the token is valid.")
    except urllib.error.URLError as error:
        sys.exit(f"Could not reach GitHub: {error.reason}")
    found = (reply.get("data") or {}).get("user")
    if not found:
        errors = reply.get("errors") or [{"message": "no such user"}]
        sys.exit(f"Could not read contributions for {user}: {errors[0]['message']}")
    weeks = found["contributionsCollection"]["contributionCalendar"]["weeks"]
    return [{day["weekday"]: LEVELS[day["contributionLevel"]]
             for day in week["contributionDays"]} for week in weeks]


def demo_weeks(count, seed):
    rng = random.Random(seed)
    return [{day: rng.choices(range(5), (5, 3, 3, 2, 2))[0] for day in range(7)}
            for _ in range(count)]


def font(size, weight):
    face = ImageFont.truetype(str(ASSETS / "MPLUS1.ttf"), round(size * SCALE))
    face.set_variation_by_axes([weight])
    return face


def fit(text, size, weight, width):
    """The font at this size, or smaller if the text would not fit."""
    face = font(size, weight)
    length = face.getlength(text)
    if length > width * SCALE:
        face = font(max(size * width * SCALE / length, 8), weight)
    return face


def draw_background(layout, weeks, title, lines, field_x):
    width, height = layout["size"]
    cell, field_y, margin = layout["cell"], layout["field_y"], layout["margin"]
    image = Image.new("RGBA", (width * SCALE, height * SCALE), BACKGROUND)
    draw = ImageDraw.Draw(image)
    inset = cell * 0.08
    for column, week in enumerate(weeks):
        for day in week:
            x, y = field_x + column * cell, field_y + day * cell
            box = [(x + inset) * SCALE, (y + inset) * SCALE,
                   (x + cell - inset) * SCALE, (y + cell - inset) * SCALE]
            draw.rounded_rectangle(box, cell * 0.2 * SCALE, fill=SOIL)

    room = (field_x if width > height * 2 else width) - margin * 2
    size, top = layout["title"]
    draw.text((margin * SCALE, (top + size * 0.55) * SCALE), title, TITLE_COLOR,
              fit(title, size, 700, room), anchor="lm")
    size, top, step = layout["text"]
    for index, line in enumerate(lines):
        draw.text((margin * SCALE, (top + step * (index + 0.5)) * SCALE), line,
                  TEXT_COLOR, fit(line, size, 500, room), anchor="lm")
    return image


def rounded_mask(size):
    big = Image.new("L", (size[0] * 2, size[1] * 2))
    ImageDraw.Draw(big).rounded_rectangle(
        [0, 0, big.width - 1, big.height - 1], 12 * SCALE * 2, fill=255)
    return big.resize(size, Image.Resampling.LANCZOS)


def plant(layout, weeks, field_x, rng):
    """Place a cabbage on every day with contributions."""
    cell, field_y = layout["cell"], layout["field_y"]
    cabbages, kinds = [], {}
    for column, week in enumerate(weeks):
        for day, level in week.items():
            if not level:
                continue
            near = {kinds.get((column + dx, day + dy)) for dx, dy in
                    ((-1, -1), (-1, 0), (-1, 1), (0, -1))}
            kind = rng.choice([k for k in range(KINDS) if k not in near])
            kinds[column, day] = kind
            cabbages.append(dict(
                x=field_x + (column + 0.5) * cell, y=field_y + (day + 0.5) * cell,
                size=SIZES[level], kind=kind, turn=rng.randrange(STEPS),
                leaves=(len(weeks) - 1 - column) * 0.045 + rng.uniform(0, 0.10),
                returns=REGROW_AT + column * 0.085 + rng.uniform(0, 0.12)))
    return cabbages


def pose(cabbage, time, cell, width):
    """Where a cabbage is: (x, grown, column in the sheet), or None if away."""
    if time <= cabbage["leaves"]:
        return cabbage["x"], 1, cabbage["turn"]
    if time >= cabbage["returns"]:
        t = min((time - cabbage["returns"]) / GROW_TIME, 1)
        grown = 1 - (1 - t) ** 3 * math.cos(t * 4.6)
        return cabbage["x"], max(grown, 0.02), cabbage["turn"]
    # Roll without slipping: the turn follows from the distance and the radius.
    distance = ROLL_ACCEL * (time - cabbage["leaves"]) ** 2 / 2
    x = cabbage["x"] + distance
    if x > width + cell:
        return None
    angle = distance / (0.45 * cell * cabbage["size"])
    return x, 1, (cabbage["turn"] + round(angle / math.tau * STEPS)) % STEPS


def render(name, weeks, title, lines, seed, out):
    layout = LAYOUTS[name]
    width, height = layout["size"]
    cell = layout["cell"]
    span = len(weeks) * cell
    field_x = width - 13 - span if name == "wide" else (width - span) / 2
    background = draw_background(layout, weeks, title, lines, field_x)
    mask = rounded_mask(background.size)
    sheet = Image.open(ASSETS / "cabbages.webp").convert("RGBA")
    cabbages = plant(layout, weeks, field_x, random.Random(seed))
    cabbages.sort(key=lambda c: c["y"])

    def frame(time):
        layer = Image.new("RGBA", background.size)
        for cabbage in cabbages:
            place = pose(cabbage, time, cell, width)
            if not place:
                continue
            x, grown, turn = place
            left, top = turn * SPRITE, cabbage["kind"] * SPRITE
            side = max(round(cell * SCALE * 1.7 * cabbage["size"] * grown), 1)
            sprite = sheet.crop((left, top, left + SPRITE, top + SPRITE)).resize(
                (side, side), Image.Resampling.LANCZOS)
            at = round(x * SCALE - side / 2), round(cabbage["y"] * SCALE - side / 2)
            layer.paste(Image.alpha_composite(
                layer.crop((*at, at[0] + side, at[1] + side)), sprite), at)
        shade = Image.new("L", background.size)
        shade.paste(layer.getchannel("A"), (3, 6))
        shade = shade.filter(ImageFilter.GaussianBlur(4)).point(lambda v: v * 0.38)
        image = background.copy()
        image.paste(SHADOW, mask=shade)
        image.alpha_composite(layer)
        image.putalpha(mask)
        return image

    end = max((c["returns"] for c in cabbages), default=0) + GROW_TIME + 0.1
    count = math.ceil(end * FPS) if cabbages else 1
    frames = [frame(index / FPS) for index in range(count)]
    frames[0].save(out / f"{name}-still.webp", quality=90, method=6)
    durations = [HOLD_MS] + [1000 // FPS] * (count - 1)
    frames[0].save(out / f"{name}.webp", save_all=True, append_images=frames[1:],
                   duration=durations, loop=0, quality=62, method=3)
    if name == "narrow":
        frames = [f.resize(NARROW_AVIF, Image.Resampling.LANCZOS) for f in frames]
    frames[0].save(out / f"{name}.avif", save_all=True, append_images=frames[1:],
                   duration=durations, quality=50, speed=6)


def main():
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    source = parser.add_mutually_exclusive_group(required=True)
    source.add_argument("--user", help="GitHub user name (needs GITHUB_TOKEN)")
    source.add_argument("--demo", action="store_true", help="use made-up data")
    parser.add_argument("--title", help="the large text (default: Hi, I'm USER.)")
    parser.add_argument("--text", default="", help=r"up to two lines, split with \n")
    parser.add_argument("--weeks", type=int, default=15, help="4 to 15 (default: 15)")
    parser.add_argument("--seed", type=int, default=3, help="changes the arrangement")
    parser.add_argument("--out", type=Path, default=Path("cabbage-field"))
    args = parser.parse_args()
    if not 4 <= args.weeks <= 15:
        parser.error("--weeks must be from 4 to 15")
    lines = args.text.replace("\\n", "\n").splitlines()
    if len(lines) > 2:
        parser.error("--text can have at most two lines")

    if args.demo:
        weeks = demo_weeks(args.weeks, args.seed)
    else:
        token = os.environ.get("GITHUB_TOKEN")
        if not token:
            sys.exit("Set GITHUB_TOKEN to read contributions, or try --demo.")
        weeks = fetch_weeks(args.user, token)[-args.weeks:]
    title = args.title or f"Hi, I’m {args.user or 'Your Name'}."

    args.out.mkdir(parents=True, exist_ok=True)
    with ProcessPoolExecutor(2) as pool:
        jobs = [pool.submit(render, name, weeks, title, lines, args.seed, args.out)
                for name in LAYOUTS]
        for job in jobs:
            job.result()
    for path in sorted([*args.out.glob("*.avif"), *args.out.glob("*.webp")]):
        print(f"{path} ({path.stat().st_size // 1024} KB)")


if __name__ == "__main__":
    main()
