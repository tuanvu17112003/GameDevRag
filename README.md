# GameDevRag — Playbook-First 3-Tier Game Dev RAG MCP (Unity 6000.3 2D Top-Down)

Hệ thống RAG + MCP chạy **local-first (Zero-Docker)** chuyên sâu cho phát triển game **2D Top-Down trên Unity 6 (`6000.3`)**, thiết kế theo kiến trúc **3 Tầng tách bạch** để chống ô nhiễm cú pháp Unity đời cũ:

1. **Tầng 1 — Feature Playbook Cards (`playbooks/`):** `33` Playbook Cards chuẩn hóa theo mẫu *Bài toán → Pattern (`Thin MonoBehaviour + ScriptableObject + Plain C#`) → Pitfalls (`120` mục) → Thông số khởi điểm & Kiểm chứng*. Sạch 100% API Unity cũ (kiểm tra tự động bởi `GuardrailValidator`).
2. **Tầng 2 — Unity `6000.3` Authoritative API & Manual (Federated Read-Only):** Kết nối trực tiếp (`?mode=ro`) tới `H:/TestAI/UnityDocs/data/unity.sqlite3` (`1.113.465` trang across `api`, `manual`, `package`, `portal`) với mặc định `version="6000.3"`.
3. **Tầng 3 — Primary Evidence Vault & Curated Guides:** `69` tài liệu tổng hợp cũ + `1.238` tài liệu nguồn gốc (GDC/YouTube transcripts có timestamp, postmortems, Red Blob Games, Aseprite docs, clean C# refs từ SunnyValley/NavMeshPlus, và subset Unity 6.3 Manual). Tự động gắn cờ `deprecated_warn` cho `39` tài liệu chứa API Unity cũ và tách biệt hoàn toàn khỏi truy vấn mặc định `get_playbook`.

## Số liệu kho tri thức & Benchmark hiện tại

- **Tổng kho index:** `1.340` documents (`33` playbooks, `69` curated, `1.238` evidence), `12.807` chunks (100% parity giữa SQLite FTS5 và LanceDB), `294` pitfalls có cấu trúc, `7` ảnh tham chiếu Pixel Art tại `assets/references/`.
- **Embedding local:** `BAAI/bge-m3` ONNX FP32 (`CUDAExecutionProvider` trên `RTX 3080`, fallback tự động `int8` CPU).
- **Kết quả đo (`eval/run_eval.py`, 49 câu):**
  - `playbook` (33 câu tiếng Việt triệu chứng/kiến trúc): **hit@1 100% (`33/33`), MRR `1.000`, `66.7ms/query`**
  - `unity_api` (6 câu `6000.3` API & Package): **hit@1 100% (`6/6`), MRR `1.000`**
  - `pitfall` (6 câu lỗi kinh điển): **hit@3 100% (`6/6`), MRR `0.833`, `0.8ms/query`**
  - `evidence` (4 câu case study / raw source): **hit@1 100% (`4/4`), MRR `1.000`, `85.2ms/query`**
- **Quyết định Reranker (`eval/rerank_ab.py`):** Giữ `enable_conditional_rerank: false` vì Hybrid RRF (`bge-m3` + `SQLite FTS5` + Bilingual Expander) đạt `hit@1 100%` nhanh hơn `bge-reranker-base-onnx` (`97%` @ `+1.1s`).

## MCP Tools (`gamedev-rag`)

- `get_playbook(query, domain=None, unity_version=None, limit=3)` — Truy vấn mặc định Tầng 1 (Playbook + Parent Section + Starting Numbers).
- `lookup_unity_api(query, version="6000.3", kind=None, product=None, limit=5)` — Tra cứu cú pháp C# & Component chính xác từ `UnityDocs`.
- `read_unity_doc(url, start=0, limit=4)` — Đọc tiếp các đoạn của trang Unity Docs.
- `get_pitfalls(symptom_or_topic, domain=None, limit=8)` — Tra cứu `294` anti-patterns đã cấu trúc hóa.
- `search_evidence(query, domain=None, unity_version=None, limit=5)` — Đào sâu GDC, Postmortem, thuật toán, Aseprite docs khi cần kiểm chứng.
- `read_document(doc_id, section_id=None, offset=0, limit=8000)` — Đọc trọn vẹn Playbook Card hoặc tài liệu Evidence.
- `get_design_reference(topic="all")` — Trả nhanh hex palettes, spatial metrics top-down, Layer 6–18 Day-0 và đường dẫn PNG tham chiếu.
- `knowledge_audit(action="stats" | "review_queue")` — Kiểm tra thống kê, parity và hàng đợi cảnh báo deprecation.

## Lệnh CLI thường dùng

```powershell
# Kiểm tra toàn bộ test suite
H:\TestAI\GameDevRag\.venv\Scripts\pytest.exe -v

# Kiểm tra guardrails Unity 6000.3 trên Playbooks
H:\TestAI\GameDevRag\.venv\Scripts\gamedev-rag.exe validate-playbooks

# Nạp lại / cập nhật Playbooks (idempotent)
H:\TestAI\GameDevRag\.venv\Scripts\gamedev-rag.exe ingest-playbooks

# Nạp thêm nguồn mới từ YAML manifest (YouTube / Web / Docs / PDF)
H:\TestAI\GameDevRag\.venv\Scripts\gamedev-rag.exe ingest-manifest sources\unity63_2d_topdown.yaml

# Chạy đánh giá benchmark
H:\TestAI\GameDevRag\.venv\Scripts\python.exe eval\run_eval.py
```

## Cấu hình kết nối MCP

### Antigravity (`%USERPROFILE%\.gemini\config\mcp_config.json`)
```json
{
  "mcpServers": {
    "gamedev-rag": {
      "command": "H:/TestAI/GameDevRag/.venv/Scripts/python.exe",
      "args": ["-m", "gamedevrag.mcp_server.server"],
      "cwd": "H:/TestAI/GameDevRag"
    }
  }
}
```
*(Sau khi gắn `gamedev-rag`, bạn có thể tắt các MCP cũ trùng lặp như `game-design-lessons`, `pixel-art-topdown-lessons`, `unity-2d-topdown-lessons`, `unity-docs`, `gamebuildrag` để gọn danh sách tool — lưu ý giữ nguyên file `H:/TestAI/UnityDocs/data/unity.sqlite3` vì `gamedev-rag` đọc trực tiếp từ đó.)*

### OpenCode (`opencode.jsonc` đã có sẵn ở thư mục gốc)
Mở OpenCode tại `H:\TestAI\GameDevRag` hoặc copy block trong `opencode.jsonc` vào cấu hình global.

### Claude Code
```powershell
claude mcp add --scope user --transport stdio gamedev-rag -- H:/TestAI/GameDevRag/.venv/Scripts/python.exe -m gamedevrag.mcp_server.server
```

## Cấu trúc dự án

```text
config/           settings.yaml, taxonomy.yaml, guardrails.yaml
playbooks/        33 Feature Playbook Cards chuẩn Unity 6000.3 (Git-tracked)
sources/          Manifest YAML để nạp thêm nguồn mới
assets/           7 PNG tham chiếu Pixel Art từ PixelDrawDocs
src/gamedevrag/   Core storage (SQLite FTS5 + LanceDB), guardrails, bilingual, federated UnityDocs, retrieval, ingest, MCP, CLI
eval/             benchmark.jsonl (49 câu), run_eval.py, rerank_ab.py
tests/            Unit & integration tests (pytest)
data/             gamedev.sqlite3, lancedb/ (gitignored, dựng lại được từ script)
models/           bge-m3-onnx, bge-reranker-base-onnx (gitignored)
```
