from harness import palette as P


def _curve(s):
    return [tuple(map(float, p.split("/"))) for p in s.split()]


def test_tone_curve_moves_toward_reference_and_stays_smooth():
    ref = [[0, 2, 10, 30, 60, 120, 200, 250]] * 3   # dark reference
    ours = [[0, 2, 20, 80, 120, 160, 200, 250]] * 3  # brighter mid tones
    c = P.tone_curve(ref, ours)
    for ch in ("r", "g", "b"):
        pts = _curve(c[ch])
        assert pts[0] == (0.0, 0.0) and pts[-1] == (1.0, 1.0)
        xs = [x for x, _ in pts]
        assert xs == sorted(xs) and len(set(xs)) == len(xs)
        for (x0, y0), (x1, y1) in zip(pts, pts[1:]):
            slope = (y1 - y0) / (x1 - x0)
            assert 0.39 <= slope <= 2.51 or x1 == 1.0
        mid = [y for x, y in pts if abs(x - 80 / 255) < 0.01][0]
        assert mid < 80 / 255  # our mid grey is pulled down toward the reference


def test_stats_classes_and_derive():
    px = bytes([0, 0, 0] * 50 + [20, 22, 24] * 30 + [90, 80, 70] * 15 + [250, 200, 150] * 5)
    s = P.stats([(10, 10, px)])
    assert abs(sum(v["share"] for v in s.values()) - 1) < 1e-6
    assert s["sky"]["share"] == 0.5 and s["haze"]["share"] == 0.3
    d = P.derive(s, s)
    assert d["planet"]["albedo_gain"] == 1.0  # same brightness: no change
    assert d["haze"]["strength"] == 0.0
