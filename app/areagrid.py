"""The game's own map area at Link's position, from the game's own area grid (docs/RESEARCH.md "The current place").

The game's map areas (the names its Compendium and its map use: Hyrule Ridge, Tabantha Frontier, West Necluda Depths,
Hyrule Ridge Sky ...) are a grid over the whole map, one for each layer: `Ecosystem/FieldMapArea/<layer>.beco`, each
cell an area number whose name is in `Ecosystem/<layer>.ecocat` and `LocationMsg/Location` (app/areas.py reads it and
already gives the markers their regions). Looking a position up in it is exact and has no delay. It replaces the
Link card's old guess, the nearest of the region label points (which the game does not use).

Looked at beside the game's own live reading of it (2026-11-14, two flights of 8,000 and 12,000 units, docs/RESEARCH.md "The
current place"): the base location the game's location manager keeps follows the areas but changes 40 to 295 seconds
(about 500 to 900 units) after this grid does at most borders, and the game shows it nowhere, so the grid is what the
map's areas are and the base is not used.

The layer is told by height as the page does (web/view.js layerOf): under -150 the Depths, from 950 the sky islands.
The grid is read from the running game's own files in a background thread (3 seconds, 7 MB); a game whose files
it cannot read is declared unsupported with the reason, and the card keeps the nearest label.
"""
import threading

DEPTHS_BELOW, SKY_FROM = -150.0, 950.0


def layer_of(pos):
    """'depths', 'sky' or 'surface' by Link's height (as web/view.js layerOf)."""
    return 'depths' if pos[1] < DEPTHS_BELOW else 'sky' if pos[1] >= SKY_FROM else 'surface'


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
