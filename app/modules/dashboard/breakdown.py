"""Geometry for the Dashboard's labelled spending donut."""

from math import cos, pi, sin, tau

from app.modules.budgets.rules import split_integer


PALETTE = ("#6358d5", "#b9b1ed", "#e8a18e", "#95c9b8")
WIDTH, HEIGHT = 560, 300
CENTER_X, CENTER_Y = WIDTH / 2, HEIGHT / 2
OUTER, INNER = 114, 80
LABEL_GAP = 56


def _point(radius, angle):
    return CENTER_X + radius * cos(angle), CENTER_Y + radius * sin(angle)


def _coords(point):
    return f"{point[0]:.2f},{point[1]:.2f}"


def _sector(offset, share):
    # Trim both edges for white separation, scaling the trim down for tiny slices.
    gap = min(5.6, share / 4)
    start = tau * (offset + gap) / 1000 - pi / 2
    end = tau * (offset + share - gap) / 1000 - pi / 2
    large = int(end - start > pi)
    return (
        f"M {_coords(_point(OUTER, start))} "
        f"A {OUTER} {OUTER} 0 {large} 1 {_coords(_point(OUTER, end))} "
        f"L {_coords(_point(INNER, end))} "
        f"A {INNER} {INNER} 0 {large} 0 {_coords(_point(INNER, start))} Z"
    )


def _place_labels(labels, direction):
    dot_x = CENTER_X + direction * 164
    text_x = dot_x + direction * 10
    previous_y = 36 - LABEL_GAP
    ordered = sorted(labels, key=lambda item: _point(131, item[1])[1])
    for index, (row, angle) in enumerate(ordered):
        elbow = _point(131, angle)
        max_y = HEIGHT - 36 - (len(ordered) - index - 1) * LABEL_GAP
        label_y = min(max(elbow[1], previous_y + LABEL_GAP), max_y)
        previous_y = label_y
        points = (_point(120, angle), elbow, (dot_x - direction * 12, label_y), (dot_x, label_y))
        row["label"] = {
            "side": "left" if direction < 0 else "right",
            "x": round(text_x / WIDTH * 100, 3),
            "y": round(label_y / HEIGHT * 100, 3),
            "dot_x": dot_x, "dot_y": round(label_y, 2),
            "connector": " ".join(map(_coords, points)),
        }


def build_breakdown(categories):
    details = sorted(categories, key=lambda row: (-row["amount"], row["id"]))
    if not details:
        return [], []

    rows = details
    if len(details) > len(PALETTE):
        rows = details[:3] + [{
            "id": "other", "name": None, "amount": sum(row["amount"] for row in details[3:]),
        }]

    # Integer tenths keep rounded shares consistent even for very large VND values.
    shares = split_integer(1000, [row["amount"] for row in rows])
    labels = {-1: [], 1: []}
    offset = 0
    for row, share, color in zip(rows, shares, PALETTE):
        row.update(share=share, color=color, label=None, path=None)
        if share:
            if share < 1000:
                row["path"] = _sector(offset, share)
                row["stroke_width"] = min(4, share / 4)
            angle = -pi / 5 if share == 1000 else tau * (offset + share / 2) / 1000 - pi / 2
            labels[-1 if cos(angle) < 0 else 1].append((row, angle))
        offset += share
    for direction, positions in labels.items():
        _place_labels(positions, direction)
    return rows, details
