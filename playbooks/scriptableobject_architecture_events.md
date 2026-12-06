---
doc_id: pb_scriptableobject_architecture_events
title: "ScriptableObject Architecture & Event Channels (Unity 6000.3)"
domain: foundation
subtopics: [scriptableobject, event_channel, runtime_set, architecture]
engine_scope: unity
unity_version: "6000.3"
render_pipeline: URP
scale_context: solo_indie
trust_tier: 1
evidence_ids: [p0_skill_unity_so_arch, p0_skill_hipple_unite]
sources:
  - "Unity Official Guide: Architect Game Code with ScriptableObjects (Ryan Hipple)"
  - "Unity 6000.3 Manual: ScriptableObject"
starting_numbers:
  max_listeners_warning: 64
---

## Bài toán & Bối cảnh
Trong game 2D Top-Down RPG nhiều hệ thống (Combat, HUD, Audio, Quest, Save), việc dùng `Singleton` toàn cục hay kéo reference chéo giữa các scene khiến code dính chặt (`tight coupling`), khó test độc lập và vỡ khi chuyển scene Additive.

## Mẫu thiết kế chuẩn (Pattern: Thin MonoBehaviour + ScriptableObject + Plain C#)
- **Read-Only Data Templates (`*ConfigSO`):** Chứa chỉ số tĩnh (máu gốc, tốc độ, bảng loot, audio cue). Mọi `MonoBehaviour` phải copy hoặc đọc chỉ đọc từ SO, **không bao giờ ghi đè state runtime** vào asset SO.
- **SO Event Channels (`VoidEventChannelSO`, `IntEventChannelSO`):** Giao tiếp decouple giữa `Game.Gameplay` và `Game.UI` / `Game.Audio` mà không cần tham chiếu trực tiếp giữa các Prefab hoặc Scene.
- **Plain C# Runtime State (`PlayerRuntimeState`):** State biến thiên (máu hiện tại, stamina, inventory) nằm trong Plain C# object hoặc component sống cùng vòng đời gameplay, có thể reset sạch khi restart run.

```csharp
using System;
using UnityEngine;

[CreateAssetMenu(menuName = "Game/Events/Int Event Channel")]
public sealed class IntEventChannelSO : ScriptableObject
{
    public event Action<int> OnRaised;

    public void Raise(int value) => OnRaised?.Invoke(value);
}
```

## Cạm bẫy của người đi trước (Pitfalls & Anti-patterns)
| Triệu chứng | Nguyên nhân gốc | Cách sửa chuẩn |
| :--- | :--- | :--- |
| Máu hoặc đạn về 0 vĩnh viễn sau khi tắt Play Mode trong Editor | Ghi trực tiếp giá trị runtime (`currentHP -= dmg`) lên field của `ScriptableObject` asset | Giữ SO là template chỉ đọc (`ConfigSO`); lưu `currentHP` trong Plain C# hoặc `MonoBehaviour` khởi tạo lúc `Awake()` |
| Tốn thời gian tìm bug khi event bị gọi sai thứ tự | Bắn event chéo tầng qua lại thành vòng lặp vô hạn (A gọi B gọi A) | Ép luồng một chiều: `Gameplay -> SO Event Channel -> UI/Audio`; không cho UI phát event ngược làm thay đổi state Gameplay trực tiếp |
| Memory leak hoặc `MissingReferenceException` khi chuyển scene | Đăng ký `+=` vào `ScriptableObject` event trong `OnEnable` nhưng quên `-=` trong `OnDisable` | Luôn hủy đăng ký (`-=`) đối xứng trong `OnDisable()` |

## Thông số khởi điểm & Kiểm chứng
- Chia thư mục `Assets/_Project/ScriptableObjects/{Configs,Events,Items,Quests}` và `Assets/_Project/Scripts/Core/`.
- **Tiêu chí test:** Chơi thử 1 run khiến HP về 0, thoát Play Mode, kiểm tra asset `PlayerConfigSO` vẫn giữ nguyên `maxHP` ban đầu; chuyển scene Additive không còn `MissingReferenceException`.
