from __future__ import annotations

import re

from .text_utils import extract_code_symbols, strip_diacritics, tokenize

# English + accented Vietnamese stopwords checked literally (case-insensitive)
_EXACT_STOPWORDS: frozenset[str] = frozenset(
    {
        "a", "an", "and", "or", "not", "near", "the", "is", "are", "was", "were",
        "in", "on", "at", "to", "for", "of", "with", "by", "from", "into", "about",
        "how", "what", "why", "when", "where", "which", "who", "do", "does", "did",
        "can", "could", "should", "would", "make", "get", "set", "use", "using", "setup",
        "và", "là", "có", "cho", "với", "của", "trong", "như", "thế", "nào", "làm",
        "sao", "để", "mà", "không", "bị", "khi", "thì", "nhưng", "các", "một", "hay",
        "hoặc", "trên", "dưới", "giúp", "cách", "nên", "về", "qua",
    }
)

# Unaccented Vietnamese stopwords checked ONLY when input token itself has no diacritics,
# preventing accented content words ("đồ", "độ", "vẽ", "tố", "cân", "thể") from colliding.
_UNACCENTED_VI_STOPWORDS: frozenset[str] = frozenset(
    {
        "va", "la", "co", "cho", "voi", "cua", "trong", "nhu", "nao", "lam", "sao",
        "de", "qua", "ma", "khong", "bi", "khi", "thi", "nhung", "cac", "mot", "hoac",
        "tren", "duoi", "giup", "cach", "nen", "ve",
    }
)

FTS_STOPWORDS: frozenset[str] = _EXACT_STOPWORDS | _UNACCENTED_VI_STOPWORDS


def is_fts_stopword(token: str) -> bool:
    """Return True if token is an English, accented Vietnamese, or unaccented ASCII-VI stopword."""
    low = token.lower().strip()
    if not low:
        return True
    if low in _EXACT_STOPWORDS:
        return True
    return low == strip_diacritics(low) and low in _UNACCENTED_VI_STOPWORDS

# Accented Vietnamese phrases (checked on lowercased original text to avoid ASCII collisions)
ACCENTED_VI_EXPANSIONS: dict[str, str] = {
    # Day-0 Project Setup & Layers
    "khởi tạo project": "Day-0 Physics2D Layers Layer Collision Matrix Sorting Layers Renderer2DData Custom Axis asmdef",
    "mới tạo project": "Day-0 Physics2D Layers Layer Collision Matrix Sorting Layers Renderer2DData Custom Axis asmdef",
    "hiển thị damage": "floating damage popup WorldSpace TextMeshPro TMP_Text SetText ObjectPool MaterialPropertyBlock hit flash hitstop",
    "hiển thị sát thương": "floating damage popup WorldSpace TextMeshPro TMP_Text SetText ObjectPool MaterialPropertyBlock hit flash hitstop",
    "số sát thương": "floating damage popup WorldSpace TextMeshPro TMP_Text SetText ObjectPool",
    "tối ưu bộ nhớ": "Addressables Memory Profiler ObjectPool zero GC Resources",
    # Unity 2D Top-Down Physics & Movement
    "rơi xuyên": "TilemapCollider2D CompositeCollider2D collision detection layer matrix",
    "xuyên tường": "Rigidbody2D Continuous collision detection TilemapCollider2D",
    "kẹt góc": "CircleCollider2D CapsuleCollider2D corner snagging zero friction",
    "không kẹt": "CircleCollider2D CapsuleCollider2D corner snagging PlayerDash",
    "di chuyển chéo": "Vector2.ClampMagnitude diagonal speed normalize input",
    "một chiều": "PlatformEffector2D one-way platform collide from above",
    "lướt": "dash layer swap PlayerDash knockback gating FixedUpdate",
    "hố sâu": "PlayerDash Pit_Water layer collision matrix dash",
    "đẩy lùi": "knockback impulse stunTimer FixedUpdate gating",
    # Camera, Tilemap & Y-Sort
    "sắp xếp": "Custom Axis 0 1 0 Y-sorting pivot feet SortingGroup",
    "che khuất": "Custom Axis Y-sort bottom pivot SortingGroup",
    "kẻ sọc": "tile bleed 1px extrude Point filter SpriteAtlas mipmaps off",
    "lộ đường kẻ": "tile bleed 1px extrude Point filter pixel snap",
    "bị mờ": "Point filter Mip Maps Off Compression None PixelPerfectCamera",
    "rung màn hình": "CinemachineImpulseSource CinemachinePositionComposer trauma shake",
    "giới hạn camera": "CinemachineConfiner2D BoundingShape2D IsTrigger CameraBounds",
    # Combat, AI & RPG
    "đánh hụt": "hitbox hurtbox ContactFilter2D HashSet hitThisSwing i-frames",
    "nhận sát thương": "IDamageable hurtbox invulnerability i-frames hitstop",
    "khựng đòn": "hitstop freeze frames timescale combat feel Sakurai",
    "lưu game": "JsonUtility persistentDataPath atomic save DTO no BinaryFormatter",
    "túi đồ": "inventory drag and drop ScriptableObject item stack hotbar",
    "kỹ năng": "ability system ScriptableObject cooldown resource cost synergy",
    "nguyên tố": "elemental reaction matrix status effect aura tick stack",
    "tìm đường": "Context Steering NavMeshPlus Grid A* obstacle avoidance",
    "đối thoại": "dialogue Ink Yarn Spinner Localization StringTable",
    "cân bằng": "hyperbolic armor formula hits to kill sink faucet dominant strategy",
    # Pixel Art, Elevation & Aseprite
    "đổ bóng": "pillow shading hue shifting directional light contact shadow",
    "răng cưa": "jaggies doubles pixel perfect cluster smoothing sel-out",
    "đi bộ": "walk cycle 4 direction 8 direction vertical bob contact passing",
    "tấn công": "attack anticipation smear 50ms follow through recovery",
    "bảng màu": "hex color palette ramp hue shifting endesga dawnbringer",
    "đa tầng": "multi elevation Elevation_1 bridge overpass underpass sorting trigger zHeight",
    "nhiều tầng": "multi elevation Elevation_1 bridge overpass underpass sorting trigger zHeight",
    "cầu vượt": "bridge overpass underpass Elevation_1 sorting layer swap trigger",
    "dưới gầm cầu": "bridge overpass underpass Elevation_1 sorting layer swap trigger",
    "nhảy": "fake zHeight jump shadow anchor ledge elevation",
    "bật tường": "ricochet bounce projectile ContactFilter2D Vector2.Reflect puzzle switch",
    "nảy tường": "ricochet bounce projectile ContactFilter2D Vector2.Reflect puzzle switch",
    "công tắc": "ricochet puzzle switch trigger bounce elemental break",
    "đỡ đòn": "guard perfect parry stagger break window counter",
    "phản đòn": "guard perfect parry stagger break window counter",
    "phá giáp": "stagger break gauge shield ricochet weak point",
    "vách đá": "cliff elevation value hierarchy drop shadow ShadowCaster2D",
    "2.5d": "2.5D URP 3D UniversalRendererData texel snapping billboard sprite rig",
    # Audio, UI & Shipping
    "âm thanh": "AudioMixer logarithmic dB Mathf.Log10 pooled AudioSource",
    "phím bấm": "InputAction InputSystem rebinding binding overrides glyph",
    "nút bấm": "InputSystemUIInputModule Selectable EventSystem focus navigation",
    "phát hành": "Steamworks Steam Deck Verified Content Survey AI disclosure",
    "cắt scope": "vertical slice scope management prototype timebox",
}

# Unaccented multi-word Vietnamese triggers
UNACCENTED_VI_EXPANSIONS: dict[str, str] = {
    "khoi tao project": "Day-0 Physics2D Layers Layer Collision Matrix Sorting Layers Renderer2DData Custom Axis asmdef",
    "hien thi damage": "floating damage popup WorldSpace TextMeshPro TMP_Text SetText ObjectPool MaterialPropertyBlock hit flash",
    "hien thi sat thuong": "floating damage popup WorldSpace TextMeshPro TMP_Text SetText ObjectPool MaterialPropertyBlock hit flash",
    "so sat thuong": "floating damage popup WorldSpace TextMeshPro TMP_Text SetText ObjectPool",
    "toi uu bo nho": "Addressables Memory Profiler ObjectPool zero GC Resources",
    "roi xuyen": "TilemapCollider2D CompositeCollider2D collision detection",
    "ket goc": "CircleCollider2D CapsuleCollider2D corner snagging",
    "khong ket": "CircleCollider2D CapsuleCollider2D corner snagging PlayerDash",
    "ho sau": "PlayerDash Pit_Water dash layer collision matrix",
    "qua ho": "PlayerDash Pit_Water dash layer swap",
    "di chuyen cheo": "Vector2.ClampMagnitude diagonal speed input",
    "rung man hinh": "CinemachineImpulseSource trauma shake",
    "luu game": "JsonUtility persistentDataPath atomic save DTO",
    "tui do": "inventory drag and drop ScriptableObject hotbar",
    "ky nang": "ability system ScriptableObject cooldown synergy",
    "tim duong": "Context Steering NavMeshPlus Grid A* pathfinding",
    "can bang": "hyperbolic armor formula hits to kill sink faucet",
    "am thanh": "AudioMixer logarithmic dB pooled AudioSource",
    "bi mo": "Point filter Mip Maps Off Compression None",
    "lo duong ke": "tile bleed 1px extrude Point filter SpriteAtlas",
    "da tang": "multi elevation Elevation_1 bridge overpass underpass sorting trigger zHeight",
    "nhieu tang": "multi elevation Elevation_1 bridge overpass underpass sorting trigger zHeight",
    "cau vuot": "bridge overpass underpass Elevation_1 sorting layer swap trigger",
    "bat tuong": "ricochet bounce projectile ContactFilter2D Vector2.Reflect puzzle switch",
    "nay tuong": "ricochet bounce projectile ContactFilter2D Vector2.Reflect puzzle switch",
    "do don": "guard perfect parry stagger break window counter",
    "phan don": "guard perfect parry stagger break window counter",
    "pha giap": "stagger break gauge shield ricochet weak point",
}

# Domain shorthands & English symptom-to-component expansions
SYMPTOM_AND_SHORTHAND_EXPANSIONS: dict[str, str] = {
    "collider layer": "Physics2D Layers Layer Collision Matrix Walls_Solid Pit_Water PlayerFoot PlayerHurtbox CameraBounds",
    "render layer": "Sorting Layers YSortedEntities Custom Axis Renderer2DData OverheadCanopy WorldUI",
    "sorting layer": "Sorting Layers YSortedEntities Custom Axis Renderer2DData OverheadCanopy WorldUI",
    "damage numbers": "floating damage popup WorldSpace TextMeshPro TMP_Text SetText ObjectPool",
    "floating text": "floating damage popup WorldSpace TextMeshPro TMP_Text SetText ObjectPool",
    "falls through": "TilemapCollider2D CompositeCollider2D collision layer matrix rơi xuyên",
    "diagonal": "Vector2.ClampMagnitude diagonal speed normalize di chuyển chéo",
    "corner snag": "CircleCollider2D CapsuleCollider2D CompositeCollider2D kẹt góc",
    "dash": "PlayerDash Pit_Water dashDuration FixedUpdate linearVelocity",
    "knockback": "stunTimer isDashing FixedUpdate linearVelocity đẩy lùi",
    "dropped input": "input buffer Update FixedUpdate WasPressedThisFrame mất nút",
    "coyote": "coyote time input buffering jump forgiveness",
    "screen shake": "CinemachineImpulseSource trauma shake rung màn hình",
    "screenshake": "CinemachineImpulseSource trauma shake rung màn hình",
    "rebind": "InputAction binding overrides SaveBindingOverridesAsJson phím bấm",
    "y-sort": "Transparency Sort Mode Custom Axis 0 1 0 SpriteSortPoint Pivot SortingGroup sắp xếp",
    "ysort": "Transparency Sort Mode Custom Axis 0 1 0 SpriteSortPoint Pivot SortingGroup sắp xếp",
    "tile bleed": "extrude 1px Point filter SpriteAtlas mipmaps off đường kẻ",
    "blurry": "Point filter Mip Maps Off Compression None bị mờ",
    "ppu": "Pixels Per Unit Point filter PixelPerfectCamera",
    "mixel": "mixed pixel resolution virtual resolution 320x180 integer scale",
    "selout": "selective outlining colored outline silhouette",
    "blob47": "47 tile blob bitmask autotile",
    "dualgrid": "dual grid 15 tile offset autotile",
    "only use one": "dominant strategy dominant build counterplay variety",
    "bullet sponge": "hits to kill scaling difficulty curve damage formula",
    "navmesh 2d": "NavMeshPlus NavMeshSurface -90 updateRotation false CollectSources2d",
    "canvasscaler": "Canvas Scaler Scale With Screen Size Reference Resolution",
    "textmeshprougui": "TextMeshPro UI Text TMP_Text SetText zero GC",
    "multi elevation": "Elevation_1 overpass underpass zHeight SortingGroup trigger layer swap",
    "overpass": "bridge overpass underpass Elevation_1 SortingGroup trigger layer swap",
    "z-height": "fake zHeight jump groundShadow VisualRoot collider fixed",
    "zheight": "fake zHeight jump groundShadow VisualRoot collider fixed",
    "ricochet": "Vector2.Reflect ContactFilter2D minBounces shield puzzle switch nảy tường normal",
    "parry": "perfect parry window WasPressedThisFrame stagger break gauge",
    "stagger": "stagger break gauge vulnerable multiplier parry counter",
    "2.5d": "UniversalRendererData texel snap RenderGraph pixelation billboard 3D mesh",
    "hd-2d": "UniversalRendererData texel snap RenderGraph pixelation billboard 3D mesh",
    "alabaster": "2.5D URP 3D UniversalRendererData texel snap 3D skeleton sprite",
    "crosscode": "multi elevation zHeight bridge overpass ricochet puzzle switch",
    "pillow shading": "directional light 11h 12h hue shifting cluster shading",
}


def _match_phrase(phrase: str, text: str) -> bool:
    return re.search(rf"(?<!\w){re.escape(phrase)}(?!\w)", text) is not None


def _dedupe_expansion_phrases(phrases: list[str]) -> str:
    seen_words: set[str] = set()
    kept: list[str] = []
    for phrase in phrases:
        for w in phrase.split():
            lw = w.lower()
            if lw not in seen_words:
                seen_words.add(lw)
                kept.append(w)
    return " ".join(kept)


def expand_bilingual_query(query: str) -> tuple[str, list[str], list[str], str]:
    """Expand Vietnamese/symptom queries into English Unity terms while preserving exact API symbols.

    Returns:
        (expanded_query, fts_tokens, exact_symbols, intent)
        intent is 'exact_api' or 'symptom_design'
    """
    low = query.lower()
    norm = strip_diacritics(query)
    exact_symbols = extract_code_symbols(query)

    additions: list[str] = []
    for phrase, exp in ACCENTED_VI_EXPANSIONS.items():
        if _match_phrase(phrase, low) and exp not in additions:
            additions.append(exp)
            if len(additions) >= 3:
                break

    if len(additions) < 3:
        for phrase, exp in UNACCENTED_VI_EXPANSIONS.items():
            if _match_phrase(phrase, norm) and exp not in additions:
                additions.append(exp)
                if len(additions) >= 3:
                    break

    for trigger, exp in SYMPTOM_AND_SHORTHAND_EXPANSIONS.items():
        if _match_phrase(trigger, low) or _match_phrase(trigger, norm):
            if exp not in additions:
                additions.append(exp)
            if len(additions) >= 4:
                break

    deduped_exp = _dedupe_expansion_phrases(additions)
    expanded = f"{query} {deduped_exp}".strip() if deduped_exp else query.strip()

    tokens = [
        t
        for t in dict.fromkeys(tokenize(expanded))
        if len(t) >= 2 and not is_fts_stopword(t)
    ][:24]

    # Classify intent: exact C# symbol lookup vs conceptual/symptom query
    word_count = len(query.split())
    intent = "exact_api" if (exact_symbols and word_count <= 7 and not additions) else "symptom_design"
    return expanded, tokens, exact_symbols, intent
