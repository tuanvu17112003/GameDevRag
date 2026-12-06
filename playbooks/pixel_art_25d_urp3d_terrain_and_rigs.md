---
doc_id: pb_pixel_art_25d_urp3d_terrain_and_rigs
title: "2.5D Pixel Art in URP 3D: Pixel-Snapped Terrain, Texel Lock & Sprite Rigs (Unity 6000.3)"
domain: pixel_art_pipeline
subtopics: [urp_3d, hd_2d, 2_5d, texel_snapping, billboard_sprites, 3d_skeleton_pixel, render_graph]
engine_scope: unity
unity_version: "6000.3"
render_pipeline: URP_3D
scale_context: small_team
trust_tier: 1
evidence_ids: [cur_pd_00_master_pixel_art_pipeline_and_resolution, cur_ul_07_urp_2d_lighting_shaders_vfx]
sources:
  - "Unity 6000.3 Manual: UniversalRendererData, ScriptableRenderPass.RecordRenderGraph, BillboardRenderer"
  - "Alabaster Dawn / Octopath / A Short Hike 2.5D Pixel-in-3D Pipeline Notes"
starting_numbers:
  base_texels_per_unit: 16
  camera_tilt_deg: 40.0
  camera_fov_deg: 28.0
  virtual_height_px: 270
---

## Bài toán & Bối cảnh
Nhánh thiết kế **2.5D (kiểu *Alabaster Dawn* hoặc *HD-2D*)** dùng địa hình **3D thật** kết hợp nhân vật pixel art (sprite billboard hoặc gắn mảnh pixel lên xương 3D). Rất nhiều team nhầm lẫn đưa `Renderer2DData`, `Tilemap` hay `Physics2D` của game 2D thuần vào đây, hoặc xoay camera 3D tự do khiến pixel trên mặt đất bị nhấp nháy rách lưới (*pixel crawling / shimmering*).

> **Lưu ý tách kiến trúc:** Playbook này chỉ áp dụng khi bạn chủ đích chọn **Unity 3D URP (`UniversalRendererData`)**. Nếu làm 2D Top-Down `Tilemap`, hãy dùng nhánh `Renderer2DData` chuẩn trong các playbook 2D khác.

## Mẫu thiết kế chuẩn (Pattern: UniversalRendererData + Texel-Locked Meshes + Pixelation RenderGraph)
- **Tách Render Pipeline & Physics 3D rõ ràng:**
  - Dùng **URP `UniversalRendererData`** (không dùng `Renderer2DData`) để tận dụng Shadow Map 3D, `MeshRenderer` bậc thềm/dốc nghiêng và chiều sâu Z thật.
  - Chuyển động nhân vật dùng **`CharacterController` hoặc `Rigidbody` 3D (`rb.linearVelocity`, `rb.linearDamping`)** — không trộn `Rigidbody2D`.
- **Khóa Texel Density & Chống nhấp nháy Pixel trên 3D:**
  - Toàn bộ texture phủ lên địa hình 3D phải đặt `Filter Mode = Point`, `Mip Maps = Off`, `Compression = None` và căn UV đúng bội số **`16` hoặc `32` texels / 1 Unity unit**.
  - Dùng **Pixelation Pass qua URP 17 Render Graph** (`RecordRenderGraph(RenderGraph, ContextContainer)`) render world xuống buffer độ phân giải nguyên (`480×270` hoặc `640×360`) rồi blit lên màn hình bằng `FilterMode.Point`, kết hợp **Texel-Snapping Camera** theo bước `1f / texelsPerUnit` trên mặt phẳng chiếu để loại bỏ răng cưa chuyển động (*sub-pixel shimmer*).
- **Xử lý nhân vật Sprite trong không gian 3D:**
  - Giữ các tấm sprite ở góc nghiêng bù trừ pitch camera (vd camera nghiêng `40°` thì sprite quad giữ góc thẳng hoặc nghiêng ngược nhẹ để không bị lùn dẹt) và đồng bộ hướng theo **8 hướng rời rạc** thay vì xoay trục tự do nếu muốn giữ nguyên độ sắc của pixel art.

```csharp
// Unity 6000.3 URP 3D: Texel-Snapping Follower + Unity 6 Rigidbody.linearVelocity check
using UnityEngine;

public sealed class Pixel3DCameraSnap : MonoBehaviour
{
    [SerializeField] private Transform followTarget;
    [SerializeField] private Vector3 cameraOffset = new Vector3(0f, 10f, -12f);
    [SerializeField] private float texelsPerUnit = 16f;

    public void SnapToTargetTexelGrid()
    {
        if (followTarget == null || texelsPerUnit <= 0f) return;
        float texelSize = 1f / texelsPerUnit;
        Vector3 desired = followTarget.position + cameraOffset;
        desired.x = Mathf.Round(desired.x / texelSize) * texelSize;
        desired.y = Mathf.Round(desired.y / texelSize) * texelSize;
        desired.z = Mathf.Round(desired.z / texelSize) * texelSize;
        transform.position = desired;
    }
}
```

## Cạm bẫy của người đi trước (Pitfalls & Anti-patterns)
| Triệu chứng | Nguyên nhân gốc | Cách sửa chuẩn |
| :--- | :--- | :--- |
| Pixel trên mặt đất và cạnh bậc 3D rung lắc nhấp nháy khi camera di chuyển | Camera 3D trượt theo số thực tự do hoặc bật Bilinear/MipMaps làm mờ cạnh texel | Khóa UV theo texels/unit, đặt `Point + Mip Maps Off` và snap bước di chuyển camera/render target theo lưới texel |
| Code custom render pass Pixelation cũ (`OnRenderImage` / `Execute`) báo lỗi compile ở Unity 6 | URP 17 trên Unity 6 chuyển sang **Render Graph** (`RecordRenderGraph`) | Override `ScriptableRenderPass.RecordRenderGraph(RenderGraph, ContextContainer)` khi blit target pixel hóa |
| Gắn `SpriteRenderer` thẳng đứng trong scene camera nghiêng `45°` làm nhân vật bị dẹt ngắn | Phép chiếu nghiêng co chiều cao hình chiếu theo `cos(45°) ~ 0.707` | Giãn nhẹ scale Y sprite hoặc đặt billboard nghiêng hướng mặt về camera (`~15–20°`) và test trực tiếp ở game view |
| Dùng `Mesh` 3D quá mịn hoặc `BoxCollider` 3D song song với `Collider2D` gây không va chạm | Trộn lẫn nhánh Physics 3D và Physics 2D trong cùng 1 scene | Chuẩn hóa 100% về `Physics` 3D (`Rigidbody.linearVelocity`, `Collider`) khi scene chạy trên `UniversalRendererData` |

## Thông số khởi điểm & Kiểm chứng
- Đọc thêm `src/gamedevrag/references.py` và `assets/references/ref_adventure_32x48_and_480x270.png` để đối chiếu tỷ lệ sprite 2D thuần vs 2.5D URP 3D.
- **Tiêu chí test:** Kéo camera đi chéo 45° liên tục ở độ phân giải `1080p` — không thấy cạnh tường hay hạt cỏ pixel bị nhấp nháy răng cưa (*shimmer*) và nhân vật không lún chân vào bậc dốc 3D.
