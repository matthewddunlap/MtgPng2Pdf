"""
Skin map support for MtgPng2Pdf (campaign C1).

MtgPng2Pdf consumes a ccAutomator ALT-THEME skin map (the JSON written by
`generate_alt_theme.py install`) so a CANONICAL deck list can drive a themed
PDF without converting the list to skin names first.  The map's shape:

    {
      "Sol Ring": {                       # canonical Magic card name (key)
        "default": {                      # skin used for unpinned lines
          "title": "Arc Reactor",         # required, non-empty string
          "flavor": "...",                # optional string
          "type": "...",                  # optional string
          "art": "arc-reactor.png",       # optional string
          "arts": [...],                  # optional non-empty list of strings
          "rules_text": "..."             # optional string (accepted, IGNORED
                                          # for PDF — see _validate_skin)
        },
        "sets": {                         # optional: per-set skins
          "lea": { "title": "..." }
        }
      }
    }

Resolution (resolve_skin) matches ccAutomator's skin_map.resolve_skin:
a line's SET pin (lower-cased) selects `sets[pin]`; otherwise `default`
is used.  A card with ONLY per-set skins and an unpinned line resolves to
None (no skin) — never a silent guess.

Self-contained: standard library only.  The PNG-key normalization in
parsing_utils.normalize_card_name is a different (stricter) folding — do
NOT mix the two; look up map keys with normalize_name (below) and key the
resolved skin TITLE into all_cards_map with normalize_card_name.
"""

import json
import os
import re
import unicodedata
from typing import Optional


class SkinMapError(Exception):
    """A skin map file failed to load or validate."""


def normalize_name(name: str) -> str:
    """Case/accent-fold a card name for map keys and lookups.

    Same folding family as ccAutomator's skin_map.normalize_name (NFKD +
    drop combining marks + lower + strip): the map stores Scryfall's
    canonical spelling (often accented, e.g. 'Ghazbán Ogre') while a deck
    list may carry 'Ghazban Ogre'; both must hit the same key.  Spaces and
    punctuation are preserved — the map key and the deck-list name are the
    same canonical name, only case/accents drift.
    """
    folded = unicodedata.normalize('NFKD', str(name))
    folded = ''.join(ch for ch in folded if not unicodedata.combining(ch))
    return folded.lower().strip()


def _validate_skin(raw: dict, where: str) -> dict:
    """Validate one skin object.  Returns a NEW dict.  Raises SkinMapError
    on any violation."""
    if not isinstance(raw, dict):
        raise SkinMapError(f"{where}: a skin must be a JSON object, got {type(raw).__name__}")
    skin = dict(raw)
    for key in skin:
        if key not in ('title', 'flavor', 'type', 'art', 'arts', 'rules_text'):
            raise SkinMapError(f"{where}: unknown skin field '{key}' "
                               f"(allowed: title, flavor, type, art, arts, "
                               f"rules_text)")

    title = skin.get('title')
    if not isinstance(title, str) or not title.strip():
        raise SkinMapError(f"{where}: 'title' is required and must be a non-empty string")
    skin['title'] = title.strip()

    for field in ('flavor', 'type'):
        value = skin.get(field)
        if value is not None and not (isinstance(value, str) and value.strip()):
            raise SkinMapError(f"{where}: '{field}' must be a non-empty string when present")
        if isinstance(value, str):
            skin[field] = value.strip()

    # 'rules_text' (campaign D2a): accepted so ccAutomator skin maps (D1/D2)
    # load here unmodified — at render time ccAutomator uses it to replace
    # the card's rules-text body, and the resulting PNGs ALREADY carry the
    # themed text, so MtgPng2Pdf IGNORES the field for PDF purposes.  It is
    # validated exactly like ccAutomator's D1 rule (present => non-empty,
    # non-whitespace string; absent => no key), so a map is either valid on
    # both sides or hard-fails on both.
    if 'rules_text' in skin:
        rules_text = skin['rules_text']
        if not isinstance(rules_text, str) or not rules_text.strip():
            raise SkinMapError(f"{where}: 'rules_text' must be a non-empty, "
                               f"non-whitespace string when present "
                               f"(omit the key to keep the canonical rules text)")
        skin['rules_text'] = rules_text.strip()

    art = skin.get('art')
    if art is not None and not (isinstance(art, str) and art.strip()):
        raise SkinMapError(f"{where}: 'art' must be a non-empty string when present")

    arts = skin.get('arts')
    if arts is not None:
        if not isinstance(arts, list) or not arts or not all(
                isinstance(a, str) and a.strip() for a in arts):
            raise SkinMapError(f"{where}: 'arts' must be a non-empty list of "
                               f"non-empty strings when present")

    return skin


def load_skin_map(path: str) -> dict:
    """Load and validate a skin map.  HARD FAILS (SkinMapError) on any
    violation — nothing is processed from a bad map.

    Returns a dict mapping normalize_name(canonical) -> {'default': skin|None,
    'sets': {set_code_lower: skin}}.
    """
    if not os.path.exists(path):
        raise SkinMapError(f"skin map not found: {path}")
    try:
        with open(path, 'r', encoding='utf-8') as f:
            raw = json.load(f)
    except json.JSONDecodeError as e:
        raise SkinMapError(f"skin map is not valid JSON ({path}): {e}")
    if not isinstance(raw, dict) or not raw:
        raise SkinMapError(f"skin map must be a non-empty JSON object "
                           f"({path}); got {type(raw).__name__}")

    skin_map = {}
    for key, entry in raw.items():
        where = f"'{key}'"
        if not isinstance(entry, dict):
            raise SkinMapError(f"{where}: entry must be an object "
                               f"with 'default' and/or 'sets'")
        if 'default' not in entry and 'sets' not in entry:
            raise SkinMapError(f"{where}: entry needs a 'default' skin "
                               f"and/or a 'sets' map")

        normalized = {}
        default = entry.get('default')
        if default is not None:
            normalized['default'] = _validate_skin(default, f"{where}.default")
        else:
            normalized['default'] = None

        sets = entry.get('sets')
        if sets is not None:
            if not isinstance(sets, dict) or not sets:
                raise SkinMapError(f"{where}.sets: must be a non-empty "
                                   f"object of set_code -> skin")
            normalized_sets = {}
            for set_code, raw_skin in sets.items():
                if not re.fullmatch(r'[A-Za-z0-9]{2,5}', str(set_code).strip()):
                    raise SkinMapError(f"{where}.sets: '{set_code}' is not a "
                                       f"valid set code (2-5 alphanumerics)")
                normalized_sets[str(set_code).strip().lower()] = _validate_skin(
                    raw_skin, f"{where}.sets.{set_code}")
            normalized['sets'] = normalized_sets
        else:
            normalized['sets'] = {}

        norm_key = normalize_name(key)
        if norm_key in skin_map:
            raise SkinMapError(f"duplicate entry (after normalization): "
                               f"'{key}' collides with an earlier key")
        skin_map[norm_key] = normalized

    return skin_map


def resolve_skin(entry: Optional[dict], set_code: Optional[str] = None) -> Optional[dict]:
    """Resolve the skin for one deck-list line, given its map entry.

    Matches ccAutomator's resolve_skin semantics: `sets[lower(pin)]` when
    the line carries a SET pin; otherwise `default`.  A card with only
    per-set skins and no pin resolves to None (no skin for this line).
    `entry` None (card not in the map) also yields None.
    """
    if entry is None:
        return None
    sets = entry.get('sets') or {}
    if set_code:
        pinned = sets.get(str(set_code).strip().lower())
        if pinned is not None:
            return pinned
        # Pinned to a set with no per-set skin: the default skin (if any)
        # still applies — the pin is about the PRINT, not the skin.
        if entry.get('default') is not None:
            return entry['default']
        return None
    if entry.get('default') is not None:
        return entry['default']
    # Sets-only card, no pin -> no skin for this line.
    return None
