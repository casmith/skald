"""The map's ground, drawn for its shape as well as its biomes.

Each biome in its own colour, lifted with height, the relief shaded from
the north-west, a contour every
twenty metres and a heavier one every hundred. It began as a second view
beside a flat biome map and replaced it.
"""
import re
import struct
from array import array

from skald import app
from skald import worldgen as w


def _rows(hs, size, biome="Meadows"):
    biomes = bytearray([w.BIOMES.index(biome)]) * (size * size)
    raw = w.topo_rows(array("f", hs), biomes, size)
    stride = 1 + 3 * size
    return [[tuple(raw[j * stride + 1 + 3 * i:j * stride + 4 + 3 * i])
             for i in range(size)] for j in range(size)]


def _slope(size, start, per_pixel):
    """Ground rising eastward, the same in every row."""
    return [start + i * per_pixel for _ in range(size) for i in range(size)]


def test_it_draws_a_png_of_the_right_size():
    png = w.render(w.World(849384111), size=24)
    assert png.startswith(b"\x89PNG")
    assert struct.unpack(">IIBB", png[16:26]) == (24, 24, 8, 2)


def test_a_contour_where_the_ground_crosses_one():
    """Rising four metres a pixel from the shore: a line at 20, 40, 60 and
    80 metres, and nowhere between them."""
    size = 32
    row = _rows(_slope(size, w.SEA_LEVEL + 1.0, 4.0), size)[size // 2]
    plain = row[2]
    lines = [i for i in range(1, size - 2)
             if sum(row[i]) < sum(row[i - 1]) and sum(row[i]) < sum(row[i + 1])]
    # 1 + 4i metres above the sea crosses a multiple of 20 between i=4,5 etc.
    assert lines[:4] == [4, 9, 14, 19], lines
    assert sum(plain) > sum(row[4])


def test_every_hundred_metres_the_line_is_heavier():
    size = 40
    row = _rows(_slope(size, w.SEA_LEVEL + 1.0, 4.0), size)[size // 2]
    light, heavy = row[19], row[24]       # 80 m and 100 m
    # compare against the fill beside each, since the tint changes with height
    assert sum(heavy) / sum(row[23]) < sum(light) / sum(row[18])


def test_the_coast_is_a_line_on_the_land_side_whichever_way_it_faces():
    """The first version only looked east and south, so every shore with
    the sea to its west or north went undrawn."""
    size = 16
    for sea_west in (True, False):
        hs = [w.SEA_LEVEL + (-3.0 if (i < 8) == sea_west else 3.0)
              for _ in range(size) for i in range(size)]
        row = _rows(hs, size)[8]
        land, water = (8, 7) if sea_west else (7, 8)
        assert row[land] == w.COAST, sea_west
        assert row[water] != w.COAST
    # and to the north and south, the same
    for sea_north in (True, False):
        hs = [w.SEA_LEVEL + (-3.0 if (j < 8) == sea_north else 3.0)
              for j in range(size) for _ in range(size)]
        rows = _rows(hs, size)
        land, water = (8, 7) if sea_north else (7, 8)
        assert rows[land][4] == w.COAST, sea_north
        assert rows[water][4] != w.COAST


def test_the_water_is_drawn_where_the_games_map_draws_it():
    """Two and a half metres under the sea, in every biome. Marsh ground,
    just under the sea by construction, stays bog; a river cut through the
    swamp, deeper, is water. Drawing water at sea level drowned every swamp,
    and exempting swamp from it hid the rivers that run through them."""
    size = 8
    bog = _rows([w.SEA_LEVEL - 2.0] * (size * size), size, "Swamp")[4][4]
    river = _rows([w.SEA_LEVEL - 5.0] * (size * size), size, "Swamp")[4][4]
    shallow = _rows([w.SEA_LEVEL - 2.0] * (size * size), size)[4][4]
    assert bog[2] < bog[1]                 # green-brown
    assert river[2] > river[0]             # blue
    assert shallow[2] < shallow[1]         # land too, outside a swamp


def test_each_biome_keeps_its_colour():
    """A mountain is still white and a swamp still brown: the colour says
    where you are, and the shading and contours say how high."""
    size = 8
    flat = [w.SEA_LEVEL + 60.0] * (size * size)
    mountain = _rows(flat, size, "Mountain")[4][4]
    forest = _rows(flat, size, "BlackForest")[4][4]
    ash = _rows(flat, size, "AshLands")[4][4]
    assert min(mountain) > 180                    # pale
    assert forest[1] > forest[0] and forest[1] > forest[2]   # green
    assert ash[0] > ash[1] and ash[0] > ash[2]    # red


def test_higher_ground_is_paler_within_a_biome():
    size = 8
    low = _rows([w.SEA_LEVEL + 5.0] * 64, size, "Meadows")[4][4]
    high = _rows([w.SEA_LEVEL + 200.0] * 64, size, "Meadows")[4][4]
    assert sum(high) > sum(low)


def test_cliffs_keep_only_their_heavy_lines(monkeypatch):
    """Forty metres a pixel would run twenty-metre lines into a smear."""
    size = 32
    hs = _slope(size, w.SEA_LEVEL + 1.0, 40.0)
    # With the heavy lines spaced past the end of the slope, the twenty-metre
    # ones are all that could be drawn -- and drawing nothing at all looks
    # the same.
    monkeypatch.setattr(w, "INDEX_CONTOUR", 1e6)
    minor_only = _rows(hs, size)
    monkeypatch.setattr(w, "CONTOUR", 1e6)
    assert minor_only == _rows(hs, size)


def test_gentle_ground_keeps_its_light_lines(monkeypatch):
    size = 32
    hs = _slope(size, w.SEA_LEVEL + 1.0, 4.0)
    monkeypatch.setattr(w, "INDEX_CONTOUR", 1e6)
    minor_only = _rows(hs, size)
    monkeypatch.setattr(w, "CONTOUR", 1e6)
    assert minor_only != _rows(hs, size)


# ---- the page --------------------------------------------------------------

def _page(monkeypatch, **view):
    monkeypatch.setattr(app, "WORLD_MAPS", {
        "Midgard": {"edge": 2048, "seen": 1000, "explored": b"", "pins": []}})
    monkeypatch.setattr(app, "WORLD_BUILT", {"Midgard": [(0.0, 0.0, False)]})
    monkeypatch.setattr(app, "terrain_png", lambda world: b"PNG")
    return app.render_map("Midgard",
                          shared={"Midgard": {"edge": 2048, "seen": 1000}},
                          seeds={"Midgard": {"seed": 1, "seed_name": "x"}},
                          **view)


def test_the_map_is_drawn_on_the_topography(monkeypatch):
    page = _page(monkeypatch)
    assert f'src="/topo.png?world=Midgard&v={w.MODEL}"' in page
    assert "a contour every 20 m" in page
    # one view, so nothing to switch to
    assert "topo=1" not in page and "topograph" not in page.lower().split(
        "<style>")[0]


def test_never_the_retired_flat_address(monkeypatch):
    """Caches still hold the old flat drawing at /terrain.png?v=2, for a
    week, and would serve it in place of this one."""
    assert "/terrain.png" not in _page(monkeypatch)
    assert "/terrain.png" not in _page(monkeypatch, night=True)


def test_night_is_still_night(monkeypatch):
    page = _page(monkeypatch, night=True)
    plate = re.search(r'class="plate([^"]*)"', page).group(1)
    assert "night" in plate
    assert 'src="/built.png?world=Midgard&night=1"' in page


def test_the_map_asks_for_the_height(monkeypatch):
    page = _page(monkeypatch)
    assert 'data-ground="/height?world=Midgard"' in page
    assert 'id="readout"' in page
    assert "point or tap for the height" in page


def test_no_drawing_no_readout(monkeypatch):
    """While the world is still being drawn there is nothing to point at."""
    monkeypatch.setattr(app, "WORLD_MAPS", {})
    monkeypatch.setattr(app, "WORLD_BUILT", {})
    monkeypatch.setattr(app, "terrain_png", lambda world: None)
    page = app.render_map("Midgard", shared={},
                          seeds={"Midgard": {"seed": 1, "seed_name": "x"}})
    assert "data-ground" not in page and 'id="readout"' not in page


def test_a_redrawn_world_has_a_new_address(monkeypatch):
    """A week's cache, in the browser and in a CDN, keyed on the address:
    bumping the drawing's version has to change it, or nobody sees the
    new drawing for a week. That is how 0.29.0 first went out."""
    src = re.compile(r'src="(/topo.png[^"]*)"')
    before = src.search(_page(monkeypatch)).group(1)
    monkeypatch.setattr(w, "MODEL", w.MODEL + 1)
    assert src.search(_page(monkeypatch)).group(1) != before


# ---- the height under the pointer ------------------------------------------

def _ground(monkeypatch, fog_off, explored=None, edge=8):
    import dataclasses
    monkeypatch.setattr(app, "world_metadata",
                        lambda world: {"seed": 849384111, "seed_name": "",
                                       "uid": 1})
    monkeypatch.setattr(app, "CONFIG",
                        dataclasses.replace(app.CONFIG, allow_fog_off=fog_off))
    maps = {}
    if explored is not None:
        maps["Midgard"] = {"edge": edge, "explored": explored}
    monkeypatch.setattr(app, "WORLD_MAPS", maps)


def test_the_height_is_the_seeds_own_at_that_exact_point(monkeypatch):
    """Not the drawing's 12 m pixel: the point itself, which is what finding
    the top of a peak needs."""
    _ground(monkeypatch, fog_off=True)
    gen = w.World(849384111)
    for x, z in ((0.0, 0.0), (1234.5, -2210.25), (-4000.0, 3999.9)):
        got = app.ground_at("Midgard", x, z)
        biome, base = gen.sample(x, z)
        h = gen.height(x, z, biome, base)
        assert got["y"] == round(h, 1)
        assert got["above"] == round(h - w.SEA_LEVEL, 1)
        assert got["biome"] == app.BIOME_NAMES.get(biome, biome)


def test_off_the_map_is_nothing(monkeypatch):
    _ground(monkeypatch, fog_off=True)
    assert app.ground_at("Midgard", w.MAP_SPAN + 1, 0.0) is None
    assert app.ground_at("Midgard", float("nan"), 0.0) is None


def test_the_fog_keeps_its_secrets_when_it_cannot_be_lifted(monkeypatch):
    """A height and a biome are exactly what the fog is there to hold back.
    An 8-pixel map with only its top-left pixel explored."""
    explored = bytes([1]) + bytes(7)
    _ground(monkeypatch, fog_off=False, explored=explored)
    span = w.MAP_SPAN
    seen = app.ground_at("Midgard", -span + 10, span - 10)
    assert "y" in seen
    assert app.ground_at("Midgard", 0.0, 0.0) == {"unexplored": True}


def test_with_the_fog_liftable_every_point_answers(monkeypatch):
    _ground(monkeypatch, fog_off=True, explored=bytes(8))
    assert "y" in app.ground_at("Midgard", 0.0, 0.0)


def test_a_world_with_no_table_has_no_fog_to_keep(monkeypatch):
    _ground(monkeypatch, fog_off=False)
    assert "y" in app.ground_at("Midgard", 0.0, 0.0)


# --- the boiling sea --------------------------------------------------------

def test_the_ashlands_sea_boils_where_the_game_says():
    """The game's own formula: the far south is boiling, the rest is not,
    and it is the same in every world."""
    assert w.ashlands_ocean_gradient(0.0, -10000.0) > 0.0
    assert w.ashlands_ocean_gradient(0.0, 0.0) < 0.0
    assert w.ashlands_ocean_gradient(0.0, 10000.0) < 0.0      # not the north
    # Straight south the angle term is zero: the edge is 12000 m from the
    # centre four thousand metres south, and 300 m on is the worst of it.
    assert abs(w.ashlands_ocean_gradient(0.0, -8000.0)) < 1e-9
    assert abs(w.ashlands_ocean_gradient(0.0, -8300.0) - 1.0) < 1e-9


def test_boiling_water_is_drawn_hot_and_safe_water_is_not():
    size = 64
    rows = _rows([0.0] * (size * size), size)       # all sea, 30 m deep
    step = 2 * w.MAP_SPAN / size
    centre = size // 2

    def at(wy):
        return rows[int((w.MAP_SPAN - wy) / step)][centre]

    cool, hot = at(0.0), at(-10000.0)
    assert cool[2] > cool[0], "open sea is blue"
    assert hot[0] > hot[2], "boiling sea is red"


def test_land_in_the_ashlands_is_not_tinted_as_sea():
    """Flat land the same everywhere draws the same in the south as in the
    middle: only water boils."""
    size = 64
    rows = _rows([w.SEA_LEVEL + 10.0] * (size * size), size, "AshLands")
    step = 2 * w.MAP_SPAN / size
    south = rows[int((w.MAP_SPAN + 10000.0) / step)][size // 2]
    middle = rows[int(w.MAP_SPAN / step)][size // 2]
    assert south == middle


def test_a_line_where_the_boiling_starts():
    size = 256
    rows = _rows([0.0] * (size * size), size)
    column = [r[size // 2] for r in rows]
    assert w.SCALD in column
    edge = column.index(w.SCALD)
    step = 2 * w.MAP_SPAN / size
    wy = w.MAP_SPAN - (edge + 0.5) * step
    # The line sits on the last safe pixel before the water turns.
    assert w.ashlands_ocean_gradient(0.0, wy) < 0.0
    assert w.ashlands_ocean_gradient(0.0, wy - step) >= 0.0
