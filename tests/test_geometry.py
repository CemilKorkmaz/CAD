import math

from cadgen.geometry import Polygon, Vec2


def rect(w=4.0, h=3.0, x0=0.0, y0=0.0) -> Polygon:
    return Polygon([(x0, y0), (x0 + w, y0), (x0 + w, y0 + h), (x0, y0 + h)])


def test_area_centroid_bbox():
    p = rect()
    assert abs(p.area - 12.0) < 1e-9
    assert abs(p.centroid[0] - 2.0) < 1e-9
    assert abs(p.centroid[1] - 1.5) < 1e-9
    assert p.bbox == (0.0, 0.0, 4.0, 3.0)


def test_contains():
    p = rect()
    assert p.contains((1.0, 1.0))
    assert p.contains((0.0, 1.0))  # kenar dahil
    assert not p.contains((4.5, 1.0))


def test_inset_points_count_and_inside():
    p = rect()
    for n in (1, 2, 4, 8):
        pts = p.inset_points(n, inset=0.2)
        assert len(pts) == n
        for pt in pts:
            assert p.contains(pt)


def test_interior_points_inside():
    p = rect(8, 6)
    pts = p.interior_points(5, margin=0.5)
    assert len(pts) == 5
    for pt in pts:
        assert p.contains(pt)
    # birbirine yakin olmamali
    for i, a in enumerate(pts):
        for b in pts[i + 1:]:
            assert math.dist(a, b) > 0.5


def test_perimeter():
    p = rect(4, 3)
    assert abs(p.perimeter - 14.0) < 1e-9
