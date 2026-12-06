# GameDevRag — Playbook-First 3-Tier Game Dev RAG MCP (Unity 6000.3 2D Top-Down)

Hệ thống RAG + MCP chạy **local-first (Zero-Docker)** chuyên sâu cho phát triển game **2D Top-Down trên Unity 6 (`6000.3`)**, thiết kế theo kiến trúc **3 Tầng tách bạch** để chống ô nhiễm cú pháp Unity đời cũ:

1. **Tầng 1 — Feature Playbook Cards (`playbooks/`):** `37` Playbook Cards chuẩn hóa theo mẫu *Bài toán → Pattern (`Thin MonoBehaviour + ScriptableObject + Plain C#`) → Pitfalls (`136` mục) → Thông số khởi điểm & Kiểm chứng* (bao gồm cả nhánh **2D Multi-Elevation / Ricochet / Perfect Parry** kiểu *CrossCode* và 1 Playbook tách biệt **2.5D URP 3D** kiểu *Alabaster Dawn*). Sạch 100% API Unity cũ (kiểm tra tự động bởi `GuardrailValidator`, `37/37 [PASS]` với `0 errors, 0 warnings`).
2. **Tầng 2 — Unity `6000.3` Authoritative API & Manual (Federated Read-Only):** Kết nối chỉ đọc (`?mode=ro`) tới cơ sở dữ liệu `UnityDocs` (`1.113.465` trang qua các nhánh `api`, `manual`, `package`, `portal`) với mặc định `version="6000.3"` (hỗ trợ lọc không làm rơi kết quả `6000.3` Manual khi fallback `OR`).
3. **Tầng 3 — Primary Evidence Vault & Curated Guides:** `69` tài liệu tổng hợp + `1.238` tài liệu nguồn gốc (`GDC`/`YouTube` transcripts có timestamp, postmortems, Red Blob Games, Aseprite docs, clean C# refs, và subset Unity 6.3 Manual). Tự động gắn cờ `deprecated_warn` cho `39` tài liệu chứa API Unity cũ và tách biệt hoàn toàn khỏi truy vấn mặc định `get_playbook`.

---

## Số liệu kho tri thức & Kết quả kiểm chứng

- **Tổng kho index:** `1.344` documents (`37` playbooks, `69` curated, `1.238` evidence), `12.838` chunks (`100%` parity giữa SQLite, FTS5 và LanceDB; `0` code fence bị gãy), `310` pitfalls có cấu trúc (`136` trong Playbooks), `9` ảnh tham chiếu Pixel Art & Adventure RPG (2024–2026) tại `assets/references/`.
- **Embedding & Retrieval local:** `BAAI/bge-m3` ONNX (`FP16` trên `CUDAExecutionProvider` với `kSameAsRequested` giúp giữ parity `>=0.99999` so với FP32 và tiết kiệm `~2.1 GiB` VRAM, hoặc `INT8` trên `CPU` chỉ `0 MB` VRAM), kết hợp `SQLite FTS5 BM25` + `Bilingual VI/EN Expander` + ưu tiên token gốc trong `get_pitfalls` + cô lập nhánh `URP_3D` (`2.5D`) khỏi truy vấn `2D` mặc định + **Hybrid RRF** + cảnh báo ngoài phạm vi (`low_confidence`, `confidence_warning`, `vector_similarity`).
- **Bộ kiểm thử tự động (`pytest -v`):** **`24 passed`** (bao gồm guardrail `RenderGraph`/`IgnoreLayerCollision`, bilingual expander, FTS5 fuzz, cân bằng code fence, `UnityDocs` 6000.3, bounds `read_document`, thread-safe MCP warm-up, FP16/FP32 cosine parity, `9` PNGs + `elevation_layers`/`adventure_combat_metrics`, và cô lập `2.5D` vs `2D`).
- **Kết quả benchmark (`eval/run_eval.py`, 61 câu):**
  - `playbook` (`n=40` câu tiếng Việt triệu chứng/kiến trúc): **hit@1 `40/40 (100%)`**, **hit@3 `40/40 (100%)`**, **MRR `1.000`**
  - `unity_api` (`n=8` câu `6000.3` API & Package): **hit@1 `8/8 (100%)`**, **MRR `1.000`**
  - `pitfall` (`n=9` câu lỗi kinh điển): **hit@1 `9/9 (100%)`**, **hit@3 `9/9 (100%)`**, **MRR `1.000`**
  - `evidence` (`n=4` câu case study / raw source): **hit@1 `4/4 (100%)`**, **MRR `1.000`**
- **Quyết định Reranker (`eval/rerank_ab.py`):** Giữ `enable_conditional_rerank: false` trong `config/settings.yaml` vì Hybrid RRF (`bge-m3` + `SQLite FTS5` + Bilingual Expander) đạt `33/33` nhanh hơn `bge-reranker-base-onnx` (`32/33` kèm độ trễ `+1.1s`).

---

## Cài đặt nhanh (Quick Start)

> **Lưu ý:** Các file runtime nặng (`data/`, `models/`, `.venv/`) được ignore khỏi Git. Repo chỉ chứa mã nguồn, `37` Playbooks, `9` ảnh tham chiếu PNG, cấu hình, bộ eval và unit tests.

### 1. Tạo môi trường & cài gói (Python `>= 3.11`)

```powershell
git clone https://github.com/tuanvu17112003/GameDevRag.git
cd GameDevRag

python -m venv .venv
.\.venv\Scripts\Activate.ps1
pip install -e ".[dev]"
# Tùy chọn thêm công cụ ingest web/YouTube/PDF/image:
# pip install -e ".[ingest,dev]"
```

*(Nếu dùng GPU NVIDIA CUDA, cài thêm `onnxruntime-gpu` tương thích phiên bản CUDA của máy.)*

### 2. Chuẩn bị model embedding & dựng chỉ mục

- Đặt model `BAAI/bge-m3` định dạng ONNX vào `models/bge-m3-onnx/` (`tokenizer.json` + ưu tiên `onnx/model_fp16.onnx` cho GPU nhẹ VRAM hoặc `onnx/model.onnx` / `onnx/model_int8.onnx`). Nếu chạy nhẹ không cần tải model, dùng `--embedder hash` (CLI) hoặc đặt `GAMEDEV_EMBEDDER=hash`.
- Tùy chọn trỏ tới cơ sở dữ liệu `UnityDocs` (`unity.sqlite3`) nếu đặt ngoài vị trí mặc định:

```powershell
$env:GAMEDEV_UNITY_DOCS_DB = "D:\path\to\UnityDocs\data\unity.sqlite3"
```

- Nạp `34` Playbook Cards vào SQLite + LanceDB:

```powershell
.\.venv\Scripts\gamedev-rag.exe validate-playbooks
.\.venv\Scripts\gamedev-rag.exe ingest-playbooks
```

### Biến môi trường hỗ trợ (`config.py`)

| Biến môi trường | Mặc định (`config/settings.yaml`) | Mô tả |
| :--- | :--- | :--- |
| `GAMEDEV_UNITY_VERSION` | `6000.3` | Phiên bản Unity mặc định khi tra cứu |
| `GAMEDEV_SQLITE_DB` | `data/gamedev.sqlite3` | Đường dẫn SQLite index |
| `GAMEDEV_LANCEDB_DIR` | `data/lancedb` | Thư mục LanceDB vector store |
| `GAMEDEV_PLAYBOOKS_DIR` | `playbooks` | Thư mục chứa Playbook Cards |
| `GAMEDEV_VAULT_DIR` | `data/vault` | Thư mục cache tài liệu thu thập mới |
| `GAMEDEV_MODELS_DIR` | `models` | Thư mục chứa model ONNX local |
| `GAMEDEV_UNITY_DOCS_DB` | `H:/TestAI/UnityDocs/data/unity.sqlite3` | Đường dẫn file `unity.sqlite3` (chỉ đọc) |
| `GAMEDEV_EMBEDDER` | `bge-m3-onnx` | Ghi đè embedder (`bge-m3-onnx` \| `hash`) |
| `GAMEDEV_ORT_DEVICE` | `auto` | Chọn thiết bị ONNX (`auto` \| `cpu` — `cpu` dùng `model_int8.onnx`, `0 MB` VRAM) |
| `GAMEDEV_ORT_PRECISION` | `auto` | Độ chính xác GPU (`auto` ưu tiên `FP16` nhẹ VRAM \| `fp32`) |

---

## MCP Tools (`gamedev-rag`)

Server sử dụng giao thức `stdio` (`python -m gamedevrag.mcp_server.server`), warm-up `_get_engine()` an toàn đa luồng trước khi nhận request:

- `get_playbook(query, domain=None, unity_version=None, limit=3)` — Truy vấn mặc định Tầng 1 (Playbook + Parent Section + Starting Numbers), kèm `vector_similarity`, `low_confidence`, `confidence_warning`.
- `lookup_unity_api(query, version="6000.3", kind=None, product=None, limit=5)` — Tra cứu cú pháp C# & Component chính xác từ `UnityDocs`.
- `read_unity_doc(url, start=0, limit=4)` — Đọc tiếp các chunk của trang Unity Docs.
- `get_pitfalls(symptom_or_topic, domain=None, limit=8)` — Tra cứu `310` anti-patterns đã cấu trúc hóa (ưu tiên khớp từ khóa gốc & tầng Playbook).
- `search_evidence(query, domain=None, unity_version=None, limit=5)` — Đào sâu GDC, Postmortem, thuật toán, Aseprite docs khi cần kiểm chứng; có cờ `low_confidence`.
- `read_document(doc_id, section_id=None, offset=0, limit=8000)` — Đọc trọn vẹn Playbook Card hoặc tài liệu Evidence (báo `ValueError` nếu `section_id` không tồn tại, kẹp biên `offset`/`limit`).
- `get_design_reference(topic="all")` — Trả nhanh hex palettes, spatial metrics top-down, `adventure_combat_metrics`, Layer 6–18 Day-0, `elevation_layers`, và đường dẫn `9` PNG tham chiếu.
- `knowledge_audit(action="stats" | "review_queue", limit=25)` — Kiểm tra thống kê, parity và hàng đợi cảnh báo deprecation (`total_flagged`, `returned`, `truncated`, `review_queue`).

---

## Lệnh CLI thường dùng

```powershell
# Chạy toàn bộ test suite (24 tests)
.\.venv\Scripts\pytest.exe -v

# Kiểm tra guardrails Unity 6000.3 trên Playbooks (37/37)
.\.venv\Scripts\gamedev-rag.exe validate-playbooks

# Nạp lại / cập nhật Playbooks (idempotent)
.\.venv\Scripts\gamedev-rag.exe ingest-playbooks

# Nạp thêm nguồn mới từ YAML manifest (YouTube / Web / Docs / PDF)
.\.venv\Scripts\gamedev-rag.exe ingest-manifest sources\unity63_2d_topdown.yaml

# Tìm kiếm Playbooks / Pitfalls / Unity API / Thống kê
.\.venv\Scripts\gamedev-rag.exe search "lam sao de nhan vat dash qua ho sau ma khong ket"
.\.venv\Scripts\gamedev-rag.exe pitfalls "tilemap seam"
.\.venv\Scripts\gamedev-rag.exe lookup-api "Rigidbody2D.linearVelocity" --version 6000.3
.\.venv\Scripts\gamedev-rag.exe stats

# Chạy đánh giá benchmark
.\.venv\Scripts\python.exe eval\run_eval.py
```

---

## Cấu hình kết nối MCP

*(Thay `<path-to-GameDevRag>` bằng đường dẫn tuyệt đối tới thư mục repo trên máy của bạn.)*

### Antigravity / Cursor / Claude Desktop

```json
{
  "mcpServers": {
    "gamedev-rag": {
      "command": "<path-to-GameDevRag>/.venv/Scripts/python.exe",
      "args": ["-m", "gamedevrag.mcp_server.server"],
      "cwd": "<path-to-GameDevRag>"
    }
  }
}
```

### OpenCode (`opencode.jsonc`)

Cập nhật đường dẫn `command` và `cwd` trong `opencode.jsonc` theo thư mục repo trên máy của bạn rồi mở OpenCode tại gốc dự án.

### Claude Code

```powershell
claude mcp add --scope user --transport stdio gamedev-rag -- <path-to-GameDevRag>/.venv/Scripts/python.exe -m gamedevrag.mcp_server.server
```

---

## Cấu trúc dự án

```text
config/           settings.yaml, taxonomy.yaml, guardrails.yaml
playbooks/        37 Feature Playbook Cards chuẩn Unity 6000.3 (Git-tracked)
sources/          Manifest YAML để nạp thêm nguồn mới
assets/           9 PNG tham chiếu Pixel Art & Adventure RPG chuẩn 2024-2026 (Mistria, Core Keeper, Sea of Stars, Animal Well, Drova, CrossCode, Alabaster Dawn)
scripts/          generate_references.py (tái tạo bộ PNG tham chiếu pixel-exact)
src/gamedevrag/   Core storage (SQLite FTS5 + LanceDB), guardrails, bilingual, federated UnityDocs, retrieval, ingest, MCP, CLI
eval/             benchmark.jsonl (61 câu), run_eval.py, rerank_ab.py
tests/            Unit, integration & QA regression tests (pytest)
data/             gamedev.sqlite3, lancedb/, vault/ (gitignored)
models/           bge-m3-onnx, bge-reranker-base-onnx (gitignored)
```
