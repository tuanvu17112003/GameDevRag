---
doc_id: pb_save_load_json_atomic_persistence
title: "Atomic JSON Save/Load, Schema Migration & Safe Checkpoints (Unity 6000.3)"
domain: rpg_systems
subtopics: [save_load, jsonutility, persistentdatapath, atomic_write, schema_version]
engine_scope: unity
unity_version: "6000.3"
render_pipeline: URP
scale_context: solo_indie
trust_tier: 1
evidence_ids: [cur_ul_08_rpg_systems_inventory_dialogue_quests_save]
sources:
  - "Unity 6000.3 Manual: JsonUtility, Application.persistentDataPath; UnityLessonDocs 08"
starting_numbers:
  save_schema_version: 1
  max_backup_slots: 3
---

## Bài toán & Bối cảnh
Nhiều tutorial cũ dạy dùng `BinaryFormatter` (không an toàn và lỗi thời), `JsonUtility` trực tiếp trên `Dictionary` (rơi mất toàn bộ dữ liệu map), hoặc ghi thẳng đè lên file save chính khiến người chơi mất trắng file save nếu mất điện/crash giữa lúc ghi hoặc khi bấm Save giữa chuyển cảnh/combat.

## Mẫu thiết kế chuẩn (Pattern: Plain C# SaveDataDTO + Atomic Write + Registry Lookup)
- **DTO phẳng `[Serializable]` + `schemaVersion`:** Chứa nguyên thủy (`int`, `float`, `string`, `List<SlotDto>`, `List<StringPairDto>` thay cho `Dictionary` nếu dùng `JsonUtility`, hoặc dùng `Newtonsoft.Json`). Mọi thực thể lưu theo **ID chuỗi** (`itemId`, `questId`, `sceneName`, `spawnPointId`) chứ **không** lưu reference tới Unity `Object` hay `ScriptableObject` instanceID.
- **Ghi nguyên tử (`Atomic Write`) + Rotating Backup:** Ghi ra `save_slot1.json.tmp`, flush xong thì đổi tên/replace sang `save_slot1.json` (và giữ `save_slot1.json.bak` của bản trước đó) trong `Application.persistentDataPath`.
- **Khóa Save theo điểm an toàn hoặc snapshot giữa khung:** Chặn bấm Save thủ công khi nhân vật đang giữa trạng thái chết (`isDead`) hoặc đang chạy `LoadSceneAsync` chuyển màn (`isTransitioning`). Khi nạp save, chạy `ItemDatabase` ở `Awake()` và áp dữ liệu save ở `Start()` / `GameBootstrap` có thứ tự rõ ràng.

```csharp
// Plain C# atomic file write pattern
using System.IO;

public static class AtomicFilePersistence
{
    public static void WriteAllTextAtomic(string targetPath, string content)
    {
        string dir = Path.GetDirectoryName(targetPath)!;
        Directory.CreateDirectory(dir);
        string tmpPath = targetPath + ".tmp";
        string bakPath = targetPath + ".bak";
        File.WriteAllText(tmpPath, content);
        if (File.Exists(targetPath))
        {
            File.Replace(tmpPath, targetPath, bakPath, ignoreMetadataErrors: true);
        }
        else
        {
            File.Move(tmpPath, targetPath);
        }
    }
}
```

## Cạm bẫy của người đi trước (Pitfalls & Anti-patterns)
| Triệu chứng | Nguyên nhân gốc | Cách sửa chuẩn |
| :--- | :--- | :--- |
| Lỗi biên dịch/bảo mật hoặc mất tương thích khi nâng cấp .NET | Dùng `BinaryFormatter` từ tutorial 2018–2020 | Cấm `BinaryFormatter`; chuyển sang `JsonUtility` (với `List<Entry>` thay `Dictionary`) hoặc `Newtonsoft.Json` |
| Lưu xong mở file JSON thấy `{}` rỗng ở phần Quest/Inventory | Truyền trực tiếp `Dictionary<string, int>` vào `JsonUtility.ToJson()` | Đổi `Dictionary` thành `List<KeyValueDto>` có `[Serializable]` hoặc dùng `Newtonsoft.Json` |
| `NullReferenceException` khi đọc file save lúc vừa vào game | `SaveController.Awake()` chạy trước `ItemDatabase.Awake()` | Dựng database trong `Awake()`, load dữ liệu save trong `Start()` hoặc qua `GameBootstrap` tuần tự |
| Hỏng toàn bộ file save nếu game crash đúng lúc đang lưu | Ghi trực tiếp vào file đích đang mở (`File.WriteAllText(savePath, ...)`) | Ghi ra `.tmp` rồi dùng `File.Replace` sang file đích kèm bản `.bak` |

## Thông số khởi điểm & Kiểm chứng
- Đường dẫn chuẩn: `Path.Combine(Application.persistentDataPath, "saves", $"slot_{slot}.json")`.
- **Tiêu chí test:** Unit test serialize → deserialize `SaveDataDTO` vòng khép kín bảo toàn `schemaVersion`, túi đồ, quest flags; giả lập crash trước `File.Replace` vẫn giữ nguyên file save cũ hợp lệ.
