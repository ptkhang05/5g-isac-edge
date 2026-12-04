"""Metric geometry for the synthetic yard; rectangles are oriented footprints."""

import math


def footprint(vehicle, margin=0.0, pose=None):
    x, y, angle = (vehicle.x, vehicle.y, vehicle.heading) if pose is None else pose[:3]
    c, s = math.cos(angle), math.sin(angle)
    length, width = vehicle.length / 2 + margin, vehicle.width / 2 + margin
    return [
        (x + u * c - v * s, y + u * s + v * c)
        for u, v in [
            (-length, -width),
            (length, -width),
            (length, width),
            (-length, width),
        ]
    ]


def rectangle(x, y, width, height):
    """Axis-aligned rectangle specified by its centre, in metres."""
    x -= width / 2
    y -= height / 2
    return [(x, y), (x + width, y), (x + width, y + height), (x, y + height)]


def overlaps(a, b):
    for polygon in (a, b):
        for p, q in zip(polygon, polygon[1:] + polygon[:1]):
            axis = (-(q[1] - p[1]), q[0] - p[0])
            aa = [x * axis[0] + y * axis[1] for x, y in a]
            bb = [x * axis[0] + y * axis[1] for x, y in b]
            if max(aa) <= min(bb) or max(bb) <= min(aa):
                return False
    return True


def braking_distance(speed, deceleration=0.8, reaction=0.25, margin=1.0):
    return speed * reaction + speed * speed / (2 * deceleration) + margin
