---
doc_id: pb_tilemap_ysort_camera_pixel_perfect
title: "Tilemaps, Y-Sorting & Cinemachine 3 Pixel-Perfect Camera (Unity 6000.3)"
domain: camera_tilemap_sorting
subtopics: [tilemap, composite_collider, y_sort, sorting_group, pixel_perfect_camera, cinemachine3]
engine_scope: unity
unity_version: "6000.3"
render_pipeline: URP
scale_context: solo_indie
trust_tier: 1
evidence_ids: [ev_ul_tilemap_camera, ev_pd_topdown_autotile]
sources:
  - "Unity 6000.3 Manual: Tilemap, URP 2D Renderer, PixelPerfectCamera"
  - "Unity Cinemachine 3.x Manual: CinemachineCamera, CinemachinePositionComposer, CinemachineConfiner2D"
  - "UnityLessonDocs & PixelDrawDocs: Y-Sorting & 1px Tile Bleed Prevention"
starting_numbers:
  pixels_per_unit: 16
  reference_resolution_w: 320
  reference_resolution_h: 180
  camera_damping: 0.6
  tile_extrusion_px: 1
---

## Bài toán & Bối cảnh
Game 2D Top-Down 3/4 cần nhân vật đi qua trước hoặc sau gốc cây/tường/đồ vật một cách tự nhiên theo trục Y, mặt sàn Tilemap không xuất hiện đường kẻ nhấp nháy 1px khi camera di chuyển, và camera bám mượt trong giới hạn bản đồ mà không chặn đạn hay tia raycast.

## Mẫu thiết kế chuẩn (Pattern: Render Pipeline Config + Thin Camera Controller)
- **Sorting theo trục Y toàn cục (URP `Renderer2DData`):** Đặt `Transparency Sort Mode = Custom Axis` với vector `(0, 1, 0)`. Mọi prop/nhân vật Y-sorted phải đặt `SpriteRenderer.spriteSortPoint = Pivot` và khóa Sprite Pivot ở **chân (bottom-center `(0.5, 0.0)`)** ngay từ `TextureImporter` Preset.
- **Nhân vật nhiều lớp (`SortingGroup`):** Gắn component `SortingGroup` lên GameObject gốc của nhân vật/kẻ địch để mũ, áo choàng, vũ khí và bóng chân luôn sort thành một khối nguyên vẹn với cây/tường.
- **Tilemap Collider liền khối:** Trên Tilemap tường/vách, gắn `TilemapCollider2D` (bật `Composite Operation = Merge`), `CompositeCollider2D`, và `Rigidbody2D` (`Body Type = Static`).
- **Camera Unity 6 + Cinemachine 3 (`using Unity.Cinemachine;`):**
  - Dùng `CinemachineCamera` + `CinemachinePositionComposer` + `CinemachineConfiner2D` (và `CinemachineImpulseSource` khi cần rung màn hình có kiểm soát).
  - Bật `UnityEngine.Rendering.Universal.PixelPerfectCamera` để khóa lưới pixel nguyên khi xuất ra màn hình 1080p/4K.

```csharp
// Unity 6000.3 + Cinemachine 3 level-swap confiner refresh adapter
using Unity.Cinemachine;
using UnityEngine;

public sealed class RoomCameraBoundsAdapter : MonoBehaviour
{
    [SerializeField] private CinemachineConfiner2D confiner;

    public void BindRoomBounds(PolygonCollider2D roomPolygon)
    {
        confiner.BoundingShape2D = roomPolygon;
        confiner.InvalidateBoundingShapeCache();
    }
}
```

## Cạm bẫy của người đi trước (Pitfalls & Anti-patterns)
| Triệu chứng | Nguyên nhân gốc | Cách sửa chuẩn |
| :--- | :--- | :--- |
| Đầu nhân vật lúc chìm lúc nổi trước thân cây | Pivot sprite ở giữa `(0.5, 0.5)` hoặc URP sort theo Camera Z | Đổi `Transparency Sort Mode = Custom Axis (0, 1, 0)`, đặt Pivot tại chân `(0.5, 0.0)` và gắn `SortingGroup` cho nhân vật nhiều sprite |
| Đường kẻ hở 1px nhấp nháy giữa các ô Tilemap | Dùng Bilinear filter, bật MSAA hoặc SpriteAtlas không extrude viền | Đặt `Filter Mode = Point`, `Mip Maps = Off`, `Compression = None`; tắt MSAA trên URP; pack vào `SpriteAtlas` có Padding + Alpha Dilation (`Allow Rotation = Off`) |
| `CinemachineConfiner2D` chặn đạn hoặc đẩy nhân vật văng khỏi map | Polygon giới hạn camera không tick `Is Trigger` hoặc nằm trên layer `Default` | Tick `Is Trigger = true`, đặt vào layer `CameraBounds` đã bỏ chọn toàn bộ trong Layer Collision Matrix |
| Lỗi biên dịch Cinemachine hoặc `PixelPerfectCamera` ở Unity 6 | Dùng API CM2 (`CinemachineVirtualCamera`, `InvalidateCache()`) hoặc namespace cũ `UnityEngine.U2D` | Chuyển sang `using Unity.Cinemachine; CinemachineCamera` (`InvalidateBoundingShapeCache()`) và `UnityEngine.Rendering.Universal.PixelPerfectCamera` |

## Thông số khởi điểm & Kiểm chứng
- `PPU`: `16` (hoặc `32`), virtual resolution `320x180` / `480x270` chia chẵn cho `1080p` (`6x` / `4x`).
- Tầng Sorting Layers gợi ý: `Ground` → `GroundDecal` → `YSortedEntities` → `OverheadCanopy` → `VFX_Overlay` → `WorldUI`.
- **Tiêu chí test Play Mode:** (1) Đi vòng quanh gốc cây kiểm tra chuyển layer trước/sau mượt tại đúng chân pivot; (2) Di chuyển camera chéo chậm khắp bản đồ không có vệt hở 1px giữa tile; (3) Bắn đạn qua biên `CameraBounds` không bị cản.
