from __future__ import annotations

from pathlib import Path
from typing import Any

from .config import repo_root

_REFERENCE_PNGS = [
    ("anime_eyes", "assets/references/ref_anime_eyes_3x3_and_5x5.png", "2x2/3x3/5x5 anime eye recipes plus Blink (50-80ms), Hurt (> <) & 3/4 side glance"),
    ("chibi_64px", "assets/references/ref_chibi_64px_proportions.png", "64x64 chibi proportions (4x grid), 1x grass context, grayscale Squint Test & silhouette"),
    ("hair_equipment", "assets/references/ref_hair_clusters_and_equipment.png", "Tapered hair clusters, pauldron/cape overlap, 3px sword bevel & 50ms smear arc"),
    ("hex_palettes", "assets/references/ref_hex_palettes_swatches.png", "Hue-shifted hero ramps + 2024-2026 world moods (Mistria, Core Keeper, Sea of Stars, Drova, HDR Emissive)"),
    ("mask_shading", "assets/references/ref_mask_shading_vs_pillow.png", "Pillow shading bad vs 11h cluster/sel-out vs URP 2D Normal + Emissive + Torch-Lit hybrid"),
    ("topdown_autotile", "assets/references/ref_topdown_3_4_and_autotile.png", "3/4 top-down oblique (35%/65%), Y-sort curved pivot & organic Dual-Grid (15 tiles replace 47)"),
    ("sample_chibi_knight", "assets/references/sample_chibi_knight_64x64.png", "64x64 transparent master sprite (strict 0/255 alpha, connected jaw/neck & sel-out armor)"),
    ("elevation_shadows", "assets/references/ref_elevation_value_and_cliff_shadows.png", "Elevation value hierarchy, overpass/underpass bridge sorting, fake zHeight jump & ricochet angle"),
    ("adventure_32x48", "assets/references/ref_adventure_32x48_and_480x270.png", "Adventure RPG 32x48 hero proportions @ 480x270 plus 2D URP vs 2.5D URP 3D comparison"),
]

_PALETTE_RAMPS = {
    "skin_warm": ["#5A2E3E", "#8F4852", "#C4746C", "#F0AD8E", "#FFE0BD"],
    "hair_indigo": ["#12101F", "#1E1C36", "#2D2E52", "#424875", "#7583B5"],
    "steel_armor": ["#1B1E2E", "#363F59", "#5B6C8F", "#96ABC7", "#E8F2FF"],
    "gold_trim": ["#472318", "#7D411C", "#B56C24", "#EBAA34", "#FFF294"],
    "crimson_cape": ["#300E20", "#59162E", "#8C2238", "#BF3742", "#EB6C5E"],
    "forest_ground_muted": ["#273A34", "#354F41", "#486649", "#638252"],
    "cavern_stone_core_keeper": ["#181A24", "#262938", "#383E52", "#4E566E"],
    "sea_of_stars_magic": ["#1D183D", "#3B2B6E", "#6E479C", "#BF6BB5", "#FFD4A3"],
    "drova_peat_iron": ["#211B19", "#382F29", "#52493B", "#756A54"],
    "hdr_emissive_bloom": ["#00E5FF", "#39FF9C", "#FFBE2E", "#FF3B6B"],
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
    "adventure_combat_metrics": {
        "parry_window_ms": 135,
        "parry_cooldown_ms": 350,
        "guard_chip_reduction_pct": 70,
        "ricochet_max_bounces": 3,
        "ricochet_wall_normal_offset": 0.02,
        "stagger_break_duration_sec": 2.5,
        "break_damage_multiplier": 1.75,
        "jump_initial_z_vel": 8.5,
        "jump_gravity_z": 24.0,
        "shadow_min_scale_at_peak": 0.55,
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
        18: "Elevation_1 (upper bridge/cliff walls; swapped per entity via triggers)",
    },
    "sorting_layers": ["Ground", "GroundDecal", "YSortedEntities", "OverheadEntities", "OverheadCanopy", "VFX_Overlay", "WorldUI"],
    "urp_renderer2d": {
        "transparency_sort_mode": "Custom Axis",
        "transparency_sort_axis": [0, 1, 0],
        "sprite_sort_point": "Pivot (bottom-center 0.5, 0.0)",
    },
    "elevation_layers": {
        "max_elevation_tiers": 3,
        "tier_0": "Base ground (Player_Elev0, Walls_Solid layer 6, SortingLayer=YSortedEntities)",
        "tier_1": "Raised cliffs & bridges (Player_Elev1, Elevation_1 layer 18, SortingLayer=OverheadEntities)",
        "overpass_rule": "Never call global Physics2D.IgnoreLayerCollision; swap entity layer + SortingGroup at stair Triggers",
        "z_height_jump": "Shift VisualRoot.localPosition.y by zHeight; keep Rigidbody2D + groundShadow anchored at z=0",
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
    if t == "elevation_layers":
        return {"topic": t, "data": _DAY0_UNITY_LAYERS["elevation_layers"]}
    if t == "adventure_combat_metrics":
        return {"topic": t, "data": _TOP_DOWN_METRICS["adventure_combat_metrics"]}
    return {"topic": "all", "data": data}
