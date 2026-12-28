"""The game's own map area at Link's position, from the game's own area grid (docs/RESEARCH.md "The current place").

The game's map areas (the names its Compendium and its map use: Hyrule Ridge, Tabantha Frontier, West Necluda Depths,
Hyrule Ridge Sky ...) are a grid over the whole map, one for each layer: `Ecosystem/FieldMapArea/<layer>.beco`, each
cell an area number whose name is in `Ecosystem/<layer>.ecocat` and `LocationMsg/Location` (app/areas.py reads it and
already gives the markers their regions). Looking a position up in it is exact and has no delay. It replaces the
Link card's old guess, the nearest of the region label points (which the game does not use).

The base location that the game's location manager keeps (places.py) is the same area: at all seven places where it changed on a flight
(2026-11-14) this grid changes the same way within 1 to 10 units. It seemed to lag by 500 to 900 units until the grid was read at
its right size on 2026-12-25 (areas.py X0; docs/RESEARCH.md "The area on an icon's card").

The layer is told by height as the page does (web/view.js layerOf): under -150 the Depths, from 950 the sky islands.
The grid is read from the running game's own files in a background thread (0.6 seconds, 7 MB); a game whose files
it cannot read is declared unsupported with the reason, and the card keeps the nearest label.

The same grid names the areas of the icons the page makes as it runs (stamps, pins, medallions, quests: server.py get_areas,
web/search.js nameAreas); those of the game's files got theirs when the data was built (importer.py).
"""
import os
import threading

DEPTHS_BELOW, SKY_FROM = -150.0, 950.0
_GRIDS, _GRIDS_LOCK = {}, threading.Lock()


def layer_of(pos):
    """'depths', 'sky' or 'surface' by Link's height (as web/view.js layerOf)."""
    return 'depths' if pos[1] < DEPTHS_BELOW else 'sky' if pos[1] >= SKY_FROM else 'surface'


def of(folder, again=False):
    """The one grid of a game folder, read at its first use and kept. With `again` (a game just started) one that could not
    be read is tried once more."""
    key = folder and os.path.normcase(os.path.abspath(folder))
    with _GRIDS_LOCK:
        g = _GRIDS.get(key)
        if g is None or (again and g.status == 'unsupported'):
            g = _GRIDS[key] = AreaGrid(folder)
        return g


class AreaGrid:
    def __init__(self, folder):
        self.status = 'preparing'       # 'preparing', 'ready', 'unsupported'
        self.why = ''
        self.areas = None
        self.named = None               # the last name given (the report: whether it has answered)
        threading.Thread(target=self._load, args=(folder,), daemon=True).start()

    def _load(self, folder):
        try:
            if not folder:
                self.status, self.why = 'unsupported', "the game's folder is not known (its files hold the grid)"
                return
            import areas
            import totkfmt as t
            self.areas = areas.Areas(t.RomFS.shared(folder))
            self.status = 'ready'
        except Exception as e:      # (whatever it was: this thread must end with a reason, not silently)
            self.status, self.why = 'unsupported', f"the game's area grid could not be read ({e.__class__.__name__}: {e})"

    def at(self, pos, layer=None):
        """The area's name at a position [x, y, z] on a layer (by its height where not given), or None (not ready, or
        outside the map)."""
        if self.status != 'ready' or not pos:
            return None
        name = self.areas.at(layer or layer_of(pos), pos[0], pos[2])
        if name:
            self.named = name
        return name

    def report(self):
        return [f"map area from the game's area grid: {self.status}" + (f' ({self.why})' if self.why else '')
                + (f"; last named {self.named}" if self.named else '')]
