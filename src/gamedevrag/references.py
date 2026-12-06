from __future__ import annotations

from pathlib import Path
from typing import Any

from .config import repo_root

_REFERENCE_PNGS = [
    ("anime_eyes", "assets/references/ref_anime_eyes_3x3_and_5x5.png", "3x3 and 5x5 front-view anime/chibi eye pixel coordinate recipes"),
    ("chibi_64px", "assets/references/ref_chibi_64px_proportions.png", "64x64 front-view chibi character proportions & silhouette guides"),
    ("hair_equipment", "assets/references/ref_hair_clusters_and_equipment.png", "Triangular bangs, pauldrons, capes & sword bevel pixel clusters"),
    ("hex_palettes", "assets/references/ref_hex_palettes_swatches.png", "Hue-shifted hex color ramp swatches"),
    ("mask_shading", "assets/references/ref_mask_shading_vs_pillow.png", "Directional shift-mask shading vs pillow shading comparison"),
    ("topdown_autotile", "assets/references/ref_topdown_3_4_and_autotile.png", "3/4 top-down oblique perspective, Y-sort feet pivot & Dual-Grid autotile"),
]

_PALETTE_RAMPS = {
    "skin_warm": ["#4A2521", "#8C4B3B", "#C87D55", "#F0B584", "#FCE1B8"],
    "steel_armor": ["#1B1F2E", "#38435C", "#657699", "#9FB2CC", "#DCE8F2"],
    "gold_trim": ["#472214", "#8F4A18", "#D48824", "#FAD14D", "#FFF6B3"],
    "forest_ground_muted": ["#1E2924", "#2E4032", "#40593D", "#567048"],
    "crimson_cape": ["#2B1120", "#61192A", "#9E2634", "#D44848"],
}

_TOP_DOWN_METRICS = {
    "spatial_units": {
        "player_footprint_units": 1.0,
        "min_corridor_units": 2.0,
        "standard_combat_corridor_units": 3.5,
        "min_combat_arena_units": "13x9",
        "door_safe_entry_buffer_units": 3.0,
        "enemy_aggro_enter_units": 6.0,
        "enemy_aggro_leash_units": 9.5,
    },
    "game_feel_starting_numbers": {
        "input_buffer_ms": 120,
        "hitstop_light_ms": 35,
        "hitstop_heavy_ms": 85,
        "hit_flash_sec": 0.08,
        "player_post_hit_iframes_sec": 0.65,
        "enemy_windup_standard_ms": "350-550",
        "enemy_windup_heavy_ms": "650-1000",
        "pixel_smear_frame_ms": 50,
    },
    "balance_anchors": {
        "armor_formula": "ATK * K / (K + DEF), K=100",
        "grunt_hits_to_kill": "3-5",
        "elite_hits_to_kill": "10-16",
        "player_survival_hits": "3-5",
        "vendor_sell_ratio_max": 0.35,
    },
}

_DAY0_UNITY_LAYERS = {
    "physics2d_layers": {
        6: "Walls_Solid (blocks feet + bullets)",
        7: "Pit_Water (blocks walking feet; allows bullets + PlayerDash)",
        8: "PlayerFoot",
        9: "PlayerHurtbox (trigger)",
        10: "PlayerDash (ignores Pit_Water)",
        11: "CompanionFoot (ignores PlayerFoot)",
        12: "EnemyFoot",
        13: "EnemyHurtbox (trigger)",
        14: "PlayerProjectile",
        15: "EnemyProjectile",
        16: "Interactable_Pickup (trigger)",
        17: "CameraBounds (all matrix boxes unchecked)",
    },
    "sorting_layers": ["Ground", "GroundDecal", "YSortedEntities", "OverheadCanopy", "VFX_Overlay", "WorldUI"],
    "urp_renderer2d": {
        "transparency_sort_mode": "Custom Axis",
        "transparency_sort_axis": [0, 1, 0],
        "sprite_sort_point": "Pivot (bottom-center 0.5, 0.0)",
    },
}


def get_design_reference(topic: str = "all", root: Path | None = None) -> dict[str, Any]:
    """Return structured 2D top-down metrics, Unity Day-0 layers, hex palettes, and PNG paths."""
    base = root or repo_root()
    t = (topic or "all").strip().lower()

    pngs = []
    for key, rel, desc in _REFERENCE_PNGS:
        full = base / rel
        if full.exists():
            pngs.append({"key": key, "path": full.as_posix(), "description": desc})

    data = {
        "palettes": _PALETTE_RAMPS,
        "metrics": _TOP_DOWN_METRICS,
        "layers": _DAY0_UNITY_LAYERS,
        "pixel_art_refs": pngs,
    }
    if t in data:
        return {"topic": t, "data": data[t]}
    return {"topic": "all", "data": data}
