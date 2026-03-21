# AI File Organiser — Project Specification

> **Version:** 1.0  
> **Last Updated:** 2026-03-03  
> **Runtime Model:** Fully offline. No internet access at any point.

---

## Table of Contents

1. [Project Overview](#1-project-overview)
2. [High-Level Architecture](#2-high-level-architecture)
3. [Core Modules](#3-core-modules)
   - 3.1 [File Scanner](#31-file-scanner)
   - 3.2 [File Registry](#32-file-registry)
   - 3.3 [LLM Engine](#33-llm-engine)
   - 3.4 [OCR Engine](#34-ocr-engine)
   - 3.5 [Image Description Engine](#35-image-description-engine)
   - 3.6 [Organiser / Grouping Engine](#36-organiser--grouping-engine)
   - 3.7 [Periodic Monitor](#37-periodic-monitor)
   - 3.8 [Search Engine](#38-search-engine)
   - 3.9 [Backup Tracker](#39-backup-tracker)
   - 3.10 [UI Layer](#310-ui-layer)
   - 3.11 [Scheduler](#311-scheduler)
4. [Data Models](#4-data-models)
5. [Inter-Module Interaction Flow](#5-inter-module-interaction-flow)
6. [API / Internal Interface Contracts](#6-api--internal-interface-contracts)
7. [Local AI Models](#7-local-ai-models)
8. [Security & Privacy Constraints](#8-security--privacy-constraints)
9. [File & Directory Structure](#9-file--directory-structure)

---

## 1. Project Overview

**AI File Organiser** is a fully offline, locally-running desktop tool that:

- Scans a user's computer for personal files (documents, images, PDFs, etc.) while ignoring system/software files.
- Understands the *content* of those files using local AI models (LLM, OCR, image captioning).
- Maintains a structured local registry (database) of all files and their semantic metadata.
- Automatically groups files by topic/type and **suggests** organisational moves to the user.
- Provides a UI where the user approves or rejects each suggested move before it is executed.
- Includes a natural-language search function to find files by description.
- Tracks backup status per file/folder and runs incremental backups on user command.

The tool runs:
- **On a weekly schedule** (automated background scan + grouping suggestions).
- **On demand** whenever the user opens the UI and requests a scan or search.

---

## 2. High-Level Architecture

```
┌──────────────────────────────────────────────────────────┐
│                        UI Layer                          │
│  (Suggestions · Approvals · Search · Backup Dashboard)   │
└───────────────┬──────────────────────────┬───────────────┘
                │                          │
     ┌──────────▼──────────┐   ┌───────────▼───────────┐
     │  Organiser / Group  │   │     Search Engine      │
     │       Engine        │   │  (NL query → results)  │
     └──────────┬──────────┘   └───────────┬───────────┘
                │                          │
     ┌──────────▼──────────────────────────▼───────────┐
     │                 File Registry (SQLite)            │
     │     (paths · metadata · embeddings · tags)        │
     └────────┬────────────────────┬────────────────────┘
              │                    │
   ┌──────────▼──────┐   ┌─────────▼──────────┐
   │  File Scanner   │   │    LLM Engine       │
   │  (crawls disk)  │   │  (local Ollama/     │
   └──────────┬──────┘   │   llama.cpp model)  │
              │           └────────┬────────────┘
   ┌──────────▼──────┐            │
   │  Content Reader │   ┌─────────▼──────────┐
   │  - OCR Engine   │   │  Image Description │
   │  - PDF parser   │   │  Engine (local VLM) │
   └─────────────────┘   └────────────────────┘

   ┌────────────────────────────────────────────┐
   │  Scheduler (weekly cron / on-demand trigger)│
   └────────────────────────────────────────────┘

   ┌────────────────────────────────────────────┐
   │  Backup Tracker (diff-based, local only)    │
   └────────────────────────────────────────────┘
```

---

## 3. Core Modules

---

### 3.1 File Scanner

**Responsibility:** Crawl the user's file system and identify *personal* files, excluding operating system files, installed software, and application directories.

**Logic:**
- Accepts a list of **root scan directories** (e.g., `C:\Users\<name>`, `D:\`) configurable by the user.
- Maintains an **exclusion list** of known system paths (e.g., `C:\Windows`, `C:\Program Files`, `AppData\Local\*`, `node_modules`, `.git`, etc.) that are never scanned.
- For each discovered file, records: absolute path, filename, extension, size, created date, modified date, and last-scanned date.
- Detects **new files** (not in registry), **modified files** (modified date changed), and **deleted files** (path no longer exists on disk).
- Skips files below a configurable minimum size (e.g., < 1 KB) and hidden system files.
- Emits a list of changed/new files to the **File Registry** and triggers content extraction for each.

**Supported Personal File Types (non-exhaustive):**
- Documents: `.pdf`, `.docx`, `.doc`, `.txt`, `.odt`, `.rtf`, `.md`
- Spreadsheets: `.xlsx`, `.xls`, `.csv`, `.ods`
- Presentations: `.pptx`, `.ppt`, `.odp`
- Images: `.jpg`, `.jpeg`, `.png`, `.gif`, `.bmp`, `.tiff`, `.webp`, `.heic`
- Audio: `.mp3`, `.wav`, `.flac`, `.m4a`, `.ogg`
- Video: `.mp4`, `.mkv`, `.avi`, `.mov`, `.wmv`
- Archives: `.zip`, `.rar`, `.7z`, `.tar`, `.gz`
- Code/Scripts (personal projects): `.py`, `.js`, `.html`, `.css`, `.ipynb`
- E-books: `.epub`, `.mobi`

---

### 3.2 File Registry

**Responsibility:** Act as the central persistent store for all file metadata, AI-generated descriptions, semantic tags, embeddings, grouping assignments, and backup status.

**Storage:** Local **SQLite** database. No cloud sync, no network access.

**Stored per file:**
- `file_id` (unique identifier)
- `absolute_path`
- `filename`, `extension`
- `size_bytes`, `created_at`, `modified_at`, `last_scanned_at`
- `raw_text_extract` — extracted plain text from the file (capped at a reasonable token limit)
- `ai_summary` — short LLM-generated summary of the file's content
- `ai_tags` — list of semantic tags (e.g., "finance", "tax 2024", "personal diary")
- `ai_embedding` — vector embedding of the file's content (stored as a serialised blob for local similarity search)
- `group_id` — ID of the topic group this file belongs to
- `suggested_folder` — the target folder suggested by the Organiser Engine
- `suggestion_status` — one of: `pending`, `approved`, `rejected`, `moved`
- `backup_status` — one of: `not_backed_up`, `backed_up`, `modified_since_backup`
- `last_backed_up_at`
- `backup_destination_path`

**Operations:**
- `upsert_file(file_metadata)` — insert or update a file record.
- `mark_deleted(file_id)` — flag a file as no longer present on disk.
- `get_pending_suggestions()` — return all files with `suggestion_status = pending`.
- `approve_move(file_id)` / `reject_move(file_id)` — update suggestion status.
- `search_by_embedding(query_vector, top_k)` — return the top-K most semantically similar files.
- `get_backup_report()` — return files grouped by backup status.
- `update_backup_status(file_id, status, timestamp, destination)`.

---

### 3.3 LLM Engine

**Responsibility:** All natural-language intelligence tasks — content summarisation, tagging, grouping logic, and search query understanding.

**Runtime:** Locally hosted model via **Ollama** (preferred) or **llama.cpp** as a fallback. No internet required after model download.

**Recommended models (user-configurable):**
- General summarisation/tagging: `llama3`, `mistral`, `phi3` (small, fast)
- Embedding generation: `nomic-embed-text` via Ollama, or `sentence-transformers` locally

**Functions:**

| Function | Input | Output | Description |
|---|---|---|---|
| `summarise_file(text)` | Raw extracted text of a file | 2–4 sentence summary | Generates a human-readable summary of the file's content |
| `generate_tags(text, summary)` | File text + summary | List of semantic tags | Produces topic/category tags (e.g., "resume", "invoice 2023") |
| `generate_embedding(text)` | Any text (file content, query) | Float vector | Dense vector for similarity-based search |
| `suggest_group(file_summaries_batch)` | Batch of file summaries + tags | Group label + rationale | Groups a set of files under a topic (e.g., "Work Documents 2024") |
| `parse_search_query(natural_language_query)` | User's search string | Structured query object (keywords, intent, file type hint) | Understands what the user is looking for before searching |
| `rank_search_results(query, candidates)` | Query + list of file summaries | Re-ranked list | Re-ranks candidate files by relevance to query |

**Behaviour:**
- All prompts are constructed locally (no external API calls).
- LLM is invoked with a strict local `base_url` pointing to Ollama's local server (`http://localhost:11434`).
- Falls back to llama.cpp HTTP server if Ollama is unavailable.
- Uses a **context window budget** — long files are chunked and summarised in passes.

---

### 3.4 OCR Engine

**Responsibility:** Extract readable text from PDFs and image-based documents that standard Python PDF parsers (e.g., `PyMuPDF`, `pdfplumber`) cannot parse well (scanned PDFs, photographed documents).

**Runtime:** Local OCR model. Candidates: **Tesseract OCR** (free, local) or a small **TrOCR** / **EasyOCR** model running on CPU.

**Functions:**

| Function | Input | Output |
|---|---|---|
| `extract_text_from_pdf(file_path)` | Path to a PDF file | Plain text string |
| `extract_text_from_image_doc(file_path)` | Path to an image file (jpg/png) of a document | Plain text string |

**Logic:**
- First attempts standard library parsing (`PyMuPDF`). If extracted text is below a minimum character threshold (e.g., < 50 characters), falls back to OCR.
- Pages of a PDF are rendered to images, then passed to the OCR model one page at a time.
- Output is concatenated and stored in the File Registry under `raw_text_extract`.
- All processing is CPU-bound and offline.

---

### 3.5 Image Description Engine

**Responsibility:** Generate natural-language captions/descriptions for image files so they can be indexed and searched semantically.

**Runtime:** A locally running **vision-language model (VLM)**. Candidates: `llava` via Ollama, `moondream` (very small, CPU-friendly), or `bakllava`.

**Functions:**

| Function | Input | Output |
|---|---|---|
| `describe_image(file_path)` | Absolute path to an image file | A 1–3 sentence description of what the image contains |
| `generate_image_tags(description)` | The generated description | List of tags (passed to LLM Engine's `generate_tags`) |

**Logic:**
- For each new/modified image file found by the File Scanner, the Image Description Engine generates a caption.
- The caption is stored in `raw_text_extract` and fed into the LLM Engine for tagging/summarisation.
- This enables natural-language search over images (e.g., "photo of my dog at the beach").
- Audio and video files are handled by metadata extraction only (duration, codec, tags embedded in file) in v1; full transcription is a future enhancement.

---

### 3.6 Organiser / Grouping Engine

**Responsibility:** Analyse the file registry to cluster files by topic/category and propose a clean folder structure.

**Functions:**

| Function | Input | Output |
|---|---|---|
| `cluster_files()` | All files from the registry (summaries + tags + embeddings) | A mapping of `group_label → [file_ids]` |
| `propose_folder_structure(groups)` | Clustering output | A list of proposed moves: `{file_id, current_path, suggested_path, reason}` |
| `diff_with_current_structure()` | Current registry state vs. disk state | List of files that are out-of-place relative to their assigned group folder |

**Logic:**
- Uses **embedding-based clustering** (e.g., k-means or agglomerative clustering on stored vectors) to find natural groupings without predefined categories.
- Asks the LLM Engine to name each cluster based on the files in it.
- Generates a suggested target folder path (e.g., `D:\Organised\Finance\Tax Documents 2024\invoice.pdf`).
- **Never moves files automatically.** All proposed moves are written to the registry with `suggestion_status = pending` and surfaced in the UI.
- Reclusters incrementally — only processes new/changed files where possible.

---

### 3.7 Periodic Monitor

**Responsibility:** Re-scan directories on a schedule to detect drift — files that have been moved by the user outside the tool, new files added, or files deleted — and flag anomalies.

**Logic:**
- Runs a lightweight scan (no LLM, no OCR) each week to check all registered file paths still exist.
- Compares `modified_at` on disk vs. the registry.
- For changed files: queues them for re-extraction and re-summarisation.
- For missing files: marks them as `deleted` in the registry; does not delete anything from disk.
- For new files in monitored directories: adds them to the registry and queues content extraction.
- Updates `last_scanned_at` for unchanged files.
- Reports a summary of changes to the UI on next launch.

---

### 3.8 Search Engine

**Responsibility:** Accept a natural-language query from the user and return the most relevant files from the registry.

**Functions:**

| Function | Input | Output |
|---|---|---|
| `search(query_string)` | Free-text user query | Ranked list of matching files with relevance scores and snippets |

**Logic:**
1. Pass the query to `LLM Engine.parse_search_query()` to extract intent and keywords.
2. Generate an embedding of the query via `LLM Engine.generate_embedding()`.
3. Perform **vector similarity search** against all file embeddings in the registry (`File Registry.search_by_embedding()`).
4. Optionally apply keyword/tag filters on top of vector results (hybrid search).
5. Re-rank the top candidates using `LLM Engine.rank_search_results()` for precision.
6. Return ranked results to the UI, showing: filename, path, AI summary, match reason, thumbnail (for images).

**Examples of supported queries:**
- *"Find my tax documents from last year"*
- *"Show me photos of my cat"*
- *"Where is the contract I signed with Acme Corp?"*
- *"Find spreadsheets with budget numbers"*

---

### 3.9 Backup Tracker

**Responsibility:** Track which files have been backed up, when, and where. Compute what still needs backing up and generate the incremental backup command.

**Functions:**

| Function | Input | Output |
|---|---|---|
| `get_backup_report()` | — | Categorised list: `backed_up`, `modified_since_backup`, `never_backed_up` |
| `get_incremental_backup_list()` | — | List of files that need backing up in this run |
| `generate_backup_command(destination_path)` | Target backup path | A ready-to-run shell command (e.g., `robocopy` on Windows, `rsync` on Linux/macOS) |
| `mark_backup_complete(file_ids, destination, timestamp)` | Post-backup confirmation | Updates registry backup status |

**Logic:**
- Backup destination is user-configured (local drive, external drive, NAS — never cloud without explicit user action).
- The generated backup command is shown in the UI for the user to copy-paste or approve for execution; the tool does **not** run it automatically.
- After backup runs, the user clicks "Mark as Backed Up" in the UI, which updates the registry.
- The UI highlights folders that have never been backed up or have files modified since last backup.

---

### 3.10 UI Layer

**Responsibility:** The single user-facing interface for reviewing suggestions, running searches, monitoring backup status, and triggering manual scans.

**Technology:** Desktop UI (e.g., built with **Tkinter**, **PyQt**, or a local **web UI via Flask/FastAPI + browser**). Exact framework TBD.

**Panels / Views:**

#### A. Dashboard / Home
- Last scan date and number of files tracked.
- Summary: new files found, files moved (approved), pending suggestions count.
- Quick-action buttons: "Scan Now", "Open Search", "View Backup Status".

#### B. Suggestions Panel
- Lists all pending move suggestions in a table:
  - Current path | Suggested path | Reason (LLM rationale) | Approve | Reject
- Bulk approve/reject actions.
- Clicking a file opens a preview (for text files) or details pane.
- Approved suggestions trigger the actual file-move operation immediately.

#### C. Search Panel
- A text input box for natural-language queries.
- Results shown as cards: filename, path, AI summary excerpt, file type icon, thumbnail (images).
- Click a result to open the file in the default system application.

#### D. Backup Dashboard
- Three-column view: "Never Backed Up" | "Modified Since Last Backup" | "Up to Date"
- Shows suggested backup folders (those with the most un-backed-up files).
- Displays last backup date and destination path.
- "Generate Backup Command" button → shows the command in a copy-able text box.
- "Mark as Backed Up" button → updates the registry after the user runs the command externally.

#### E. Settings Panel
- Configure scan root directories and exclusion paths.
- Configure backup destination path.
- Select local LLM model (list available Ollama models).
- Set scan schedule (weekly by default, configurable day/time).
- Reset/rebuild the registry from scratch.

#### F. Registry View
- A comprehensive table or list view of all personal files currently tracked in the local SQLite registry.
- Displays metadata such as filename, file path, extension, size, and current status.
- Allows the user to browse the entire recognized file system at a glance.

---

### 3.11 Scheduler

**Responsibility:** Trigger the weekly automated scan-and-group pipeline without requiring the user to open the UI.

**Logic:**
- Registers a **system-level scheduled task** (Task Scheduler on Windows, cron on Linux/macOS) on first run.
- On the scheduled trigger: runs File Scanner → content extraction pipeline → Organiser Engine → updates the registry.
- Does **not** show any UI; results are queued and presented the next time the user opens the application.
- Logs each scheduled run to a local log file with timestamp, files scanned, and any errors.
- Can also be triggered immediately via the UI's "Scan Now" button.

---

## 4. Data Models

### `files` table (SQLite)

| Column | Type | Description |
|---|---|---|
| `file_id` | TEXT (UUID) | Primary key |
| `absolute_path` | TEXT UNIQUE | Full path on disk |
| `filename` | TEXT | Basename |
| `extension` | TEXT | File extension (`.pdf`, `.jpg`, etc.) |
| `size_bytes` | INTEGER | |
| `created_at` | DATETIME | File system created timestamp |
| `modified_at` | DATETIME | File system modified timestamp |
| `last_scanned_at` | DATETIME | When the tool last processed this file |
| `is_deleted` | BOOLEAN | True if file no longer exists on disk |
| `raw_text_extract` | TEXT | Extracted/OCR'd text (nullable) |
| `ai_summary` | TEXT | LLM-generated summary (nullable) |
| `ai_tags` | TEXT (JSON array) | e.g. `["finance", "tax 2024"]` |
| `ai_embedding` | BLOB | Serialised float vector |
| `group_id` | TEXT (FK) | References `groups.group_id` |
| `suggested_folder` | TEXT | Proposed destination path |
| `suggestion_status` | TEXT | `pending` / `approved` / `rejected` / `moved` / `none` |
| `backup_status` | TEXT | `not_backed_up` / `backed_up` / `modified_since_backup` |
| `last_backed_up_at` | DATETIME | |
| `backup_destination_path` | TEXT | Where this file was backed up to |

### `groups` table (SQLite)

| Column | Type | Description |
|---|---|---|
| `group_id` | TEXT (UUID) | Primary key |
| `label` | TEXT | Human-readable group name (LLM-generated), e.g. "Tax Documents 2024" |
| `suggested_folder_path` | TEXT | e.g. `D:\Organised\Finance\Tax 2024` |
| `created_at` | DATETIME | |

### `scan_runs` table (SQLite)

| Column | Type | Description |
|---|---|---|
| `run_id` | TEXT (UUID) | Primary key |
| `started_at` | DATETIME | |
| `completed_at` | DATETIME | |
| `trigger` | TEXT | `scheduled` or `manual` |
| `files_added` | INTEGER | |
| `files_updated` | INTEGER | |
| `files_deleted` | INTEGER | |
| `errors` | TEXT (JSON) | Any non-fatal errors encountered |

---

## 5. Inter-Module Interaction Flow

### Flow A: Weekly Scheduled Scan

```
Scheduler
  → File Scanner (crawl disk, find new/changed/deleted files)
      → for each new/changed file:
          → OCR Engine or standard parser (extract raw text)
          → Image Description Engine (if image file)
          → LLM Engine.summarise_file() → store ai_summary
          → LLM Engine.generate_tags() → store ai_tags
          → LLM Engine.generate_embedding() → store ai_embedding
      → File Registry (upsert all records)
  → Organiser / Grouping Engine
      → cluster_files() using stored embeddings
      → propose_folder_structure()
      → write suggestions to File Registry (status = pending)
  → Periodic Monitor
      → diff_with_current_structure() — detect drift
      → flag additional out-of-place files
  → Log run to scan_runs table
  → (UI shows results on next user launch)
```

### Flow B: User Approves a Move Suggestion

```
UI (Suggestions Panel)
  → User clicks "Approve" on a file row
  → File Registry.approve_move(file_id) → status = approved
  → File System: execute move(current_path → suggested_path)
  → File Registry.upsert_file(new_path) — update absolute_path
  → File Registry: status = moved
  → UI refreshes suggestion list
```

### Flow C: User Searches for a File

```
UI (Search Panel)
  → User types natural language query
  → Search Engine.search(query)
      → LLM Engine.parse_search_query() → structured query
      → LLM Engine.generate_embedding(query) → query vector
      → File Registry.search_by_embedding(query_vector, top_k=20)
      → LLM Engine.rank_search_results(query, top_20_candidates)
  → UI renders ranked results as cards
  → User clicks result → OS opens file in default app
```

### Flow D: Backup Workflow

```
UI (Backup Dashboard)
  → UI calls Backup Tracker.get_backup_report()
  → Display three categories of files
  → User clicks "Generate Backup Command"
      → Backup Tracker.generate_backup_command(destination)
      → UI shows command in a text box
  → User copies and runs command in terminal
  → User clicks "Mark as Backed Up"
      → Backup Tracker.mark_backup_complete(file_ids, destination, now)
      → File Registry updates backup_status for all affected files
  → UI refreshes Backup Dashboard
```

---

## 6. API / Internal Interface Contracts

All modules communicate via **direct Python function calls** (no HTTP between internal modules). The only HTTP involved is the call from LLM Engine → Ollama's local REST API (`http://localhost:11434/api/...`).

### LLM Engine → Ollama (local only)

| Endpoint | Method | Purpose |
|---|---|---|
| `/api/generate` | POST | Text completion (summarise, tag, rank) |
| `/api/embeddings` | POST | Generate embedding vector |
| `/api/tags` | GET | List locally available models |
| `/api/show` | POST | Get model info |

All requests are made to `http://localhost:<port>` only. The port is user-configurable (default: 11434 for Ollama).

---

## 7. Hardware Constraints & Local AI Model Selection

### 7.1 Target Hardware Profile

This project is designed and sized for the following **mid-range desktop** specification:

| Resource | Amount | Notes |
|---|---|---|
| **GPU VRAM** | **8 GB** | Hard ceiling — models must fit without CPU offloading |
| **System RAM** | **16 GB** | Shared between OS, scanner, UI, and any CPU-resident buffers |
| **CPU** | Modern multi-core (6+ cores) | Used for OCR, file scanning, and CPU-side model layers |
| **Storage** | User-defined | Registry DB + extracted text will be small (< 2 GB for ~100k files) |

> **Design rule:** The total VRAM footprint of all *simultaneously loaded* models must stay under **7.5 GB** (leaving 0.5 GB headroom for OS VRAM use). Models are loaded on-demand via Ollama and unloaded after a configurable idle timeout (`keep_alive`).

---

### 7.2 VRAM Budget Analysis

The three model types that may be active during a scan pipeline are:

| Model Role | Chosen Model | Est. VRAM (Q4_K_M) | Concurrent? |
|---|---|---|---|
| LLM — text tasks (summarise / tag / group / rerank) | `qwen2.5:7b` Q4_K_M | ~4.3 GB | Yes — primary workhorse |
| Embedding model | `bge-m3` | ~0.6 GB | Yes — tiny, always resident |
| VLM — image captioning | `qwen2.5-vl:3b` Q4_K_M | ~2.3 GB | Hot-swapped with LLM |
| **Text pipeline peak** (LLM + embed) | | **~4.9 GB** | ✅ Comfortable |
| **Image pipeline peak** (VLM + embed) | | **~2.9 GB** | ✅ Very comfortable |
| **Absolute worst case** (all loaded) | | **~7.2 GB** | ✅ Within 7.5 GB budget |

> **Load strategy:** Ollama keeps `bge-m3` always resident (~0.6 GB). `qwen2.5:7b` is loaded for text tasks and `qwen2.5-vl:3b` for image batches — they are **never needed at the exact same millisecond**, so Ollama's `keep_alive` timer naturally handles the swap with zero manual management.

---

### 7.3 Selected Models — Final Choices

#### 🧠 Role 1: Text LLM — Summarisation, Tagging, Grouping, Re-ranking

| | Detail |
|---|---|
| **Chosen model** | `qwen2.5:7b` at `Q4_K_M` quantisation |
| **Ollama pull** | `ollama pull qwen2.5:7b` |
| **VRAM** | ~4.3 GB |
| **Speed** | ~40–65 tokens/sec on 8 GB VRAM GPU |
| **Why qwen2.5:7b** | Outperforms `llama3.1:8b` on summarisation and instruction-following benchmarks in 2025. Slightly lower VRAM footprint (~4.3 GB vs ~4.5 GB), freeing more headroom for the VLM. Handles 100+ languages natively, which is valuable for users with mixed-language documents. |
| **Lightweight fallback** | `qwen2.5:3b` (~2.0 GB) — same model family, fast on low-end machines, acceptable quality for basic summarisation and tagging |

---

#### 🔢 Role 2: Embedding Model — Semantic Search & Clustering

| | Detail |
|---|---|
| **Chosen model** | `bge-m3` (BAAI) |
| **Ollama pull** | `ollama pull bge-m3` |
| **VRAM** | ~0.6 GB |
| **Vector dimensions** | 1024 |
| **Max context** | 8192 tokens |
| **Why bge-m3 over nomic-embed-text** | In head-to-head RAG benchmarks (Dec 2024), `bge-m3` achieves **72% retrieval accuracy** vs `nomic-embed-text`'s 57.25%. It also excels at long-document retrieval (92.5% accuracy on long queries) — critical for summarising large files. `nomic-embed-text` is faster but significantly less accurate for this use case. |
| **Multilingual bonus** | `bge-m3` supports 100+ languages, useful if the user has documents in multiple languages |
| **Fallback** | `nomic-embed-text` (~0.27 GB) — much faster, acceptable if search precision is not critical |

---

#### 🖼️ Role 3: Vision-Language Model (VLM) — Image Description

**Can one model do both text summarisation AND image captioning?**

Yes — `qwen2.5-vl` is a full vision-language model that handles both text-only prompts **and** image+text prompts. The question is purely which size fits the hardware.

**Qwen2.5-VL Size Comparison:**

| Model | Weight VRAM | Ollama context VRAM spike | Fits 8 GB? | Image quality | Text quality |
|---|---|---|---|---|---|
| `qwen2.5-vl:7b` Q4_K_M | ~4.9 GB | ⚠️ Up to **15 GB at 8k ctx** (known Ollama bug) | 🔴 **No — too risky** | ⭐⭐⭐⭐⭐ | ⭐⭐⭐⭐⭐ |
| `qwen2.5-vl:3b` Q4_K_M | ~2.3 GB | ~3–4 GB at 8k ctx | 🟢 **Yes — comfortable** | ⭐⭐⭐⭐ | ⭐⭐⭐ |
| `moondream2` | ~1.2 GB | No spike | 🟢 Yes | ⭐⭐⭐ | ❌ text-only not capable |

> **Why qwen2.5-vl:7b is ruled out on 8 GB:** A confirmed Ollama bug causes the KV-cache to spike to ~15 GB VRAM at 8k context length, crashing inference on 8 GB cards. Even at shorter contexts it sits at ~6–7 GB, leaving no room for the embedding model. This may be resolved in a future Ollama release — it is noted as a future upgrade path.

| | Detail |
|---|---|
| **Chosen model** | `qwen2.5-vl:3b` Q4_K_M |
| **Ollama pull** | `ollama pull qwen2.5-vl:3b` |
| **VRAM** | ~2.3 GB (weight) + ~1 GB KV-cache = ~3.3 GB peaked |
| **Why qwen2.5-vl:3b over moondream2** | Significantly better image captioning quality (4⭐ vs 3⭐). Can also handle simple text tasks, reducing the number of LLM hops for image-adjacent summarisation. Same model family as the text LLM means consistent prompt format. |
| **Why not qwen2.5-vl:7b** | Known Ollama VRAM spike bug makes it unsafe on 8 GB cards — can consume up to 15 GB. Revisit when the bug is patched or on a 12 GB+ GPU. |
| **Why not moondream2** | Lower caption quality; cannot handle any text-only reasoning; superseded by qwen2.5-vl:3b for similar or lower effective VRAM when hot-swapped properly. |
| **Unified model strategy** | `qwen2.5-vl:3b` handles all image captioning tasks. For pure-text summarisation and search re-ranking, `qwen2.5:7b` is still preferred (7B vs 3B text quality difference is meaningful for complex grouping). The two are hot-swapped by Ollama automatically — they are never needed simultaneously. |
| **Upgrade path** | `qwen2.5-vl:7b` when running on a 12 GB+ VRAM GPU or once the Ollama VRAM bug is resolved |

---

#### 📄 Role 4: OCR Engine — Scanned PDFs & Image Documents

| | Detail |
|---|---|
| **Chosen model** | **Tesseract 5.x** (primary) |
| **VRAM** | 0 GB — CPU only |
| **Why Tesseract** | Battle-tested, zero VRAM cost, handles typed/printed text extremely well. Runs as a local system binary with a Python wrapper (`pytesseract`). |
| **Workflow** | `PyMuPDF` attempts text extraction first. If output < 50 characters, page is rasterised to image and passed to Tesseract |
| **Secondary / handwriting** | `EasyOCR` (CPU, no install friction) for complex multi-column layouts. `microsoft/trocr-base-handwritten` via HuggingFace for handwritten notes (optional, slower) |

---

### 7.4 Model Download & Setup

All models are pulled **once** at initial setup. After that, zero network calls are ever made.

```
# Primary LLM (text: summarise, tag, group, re-rank)
ollama pull qwen2.5:7b

# VLM (image captioning — also handles simple text tasks)
ollama pull qwen2.5-vl:3b

# Embedding model (always resident, tiny footprint)
ollama pull bge-m3

# OCR — install Tesseract binary separately
# Windows:  https://github.com/UB-Mannheim/tesseract/wiki
# pip install pytesseract easyocr

# Optional: lightweight text fallback for low-VRAM machines
ollama pull qwen2.5:3b
```

---

### 7.5 Model Comparison Summary

| Role | Chosen | Alternatives Considered | Why Chosen Wins |
|---|---|---|---|
| **LLM (text)** | `qwen2.5:7b` Q4_K_M | llama3.1:8b, mistral:7b | Best summarisation at 7B scale; native multilingual; slightly less VRAM than llama3.1:8b |
| **VLM (images + light text)** | `qwen2.5-vl:3b` Q4_K_M | moondream2, qwen2.5-vl:7b, llava:7b | Better image quality than moondream2; 7B variant has confirmed VRAM spike bug in Ollama on 8 GB cards |
| **Embedding** | `bge-m3` | nomic-embed-text, mxbai-embed-large | +14 pp RAG accuracy vs nomic; best long-document retrieval in class |
| **OCR** | `Tesseract 5.x` | EasyOCR, TrOCR | Zero VRAM, CPU-only, stable; EasyOCR as secondary for complex layouts |
| **LLM fallback** | `qwen2.5:3b` | phi3:mini | Same family as primary; consistent prompt behaviour on low-VRAM systems |

**Model download:** All models are downloaded once at setup time. After setup, **zero network calls** are made by the application.

---

## 8. Security & Privacy Constraints

- **No internet access.** The application must never open an outbound connection to any remote server. This is enforced at the application level by using only localhost endpoints.
- **No remote model APIs.** OpenAI, Anthropic, Google, or any cloud LLM APIs are strictly prohibited.
- **Local database only.** All metadata, summaries, tags, and embeddings are stored in a local SQLite file on the user's machine.
- **File contents never leave the machine.** Text extraction, OCR, and AI inference all happen locally.
- **User controls all moves.** The tool never modifies, deletes, or moves any file without explicit user approval through the UI.
- **Registry is encrypted (optional).** An optional SQLite encryption layer (e.g., SQLCipher) can be used to protect the metadata database.
- **Logs are local.** All scan logs are written to a local log file, never transmitted anywhere.

---

## 9. File & Directory Structure

```
AI_file_organiser/
│
├── project.md                  ← This file
├── README.md                   ← Setup and usage guide
├── requirements.txt            ← Python dependencies
├── config.yaml                 ← User configuration (scan dirs, exclusions, model choices)
│
├── core/
│   ├── scanner.py              ← File Scanner module
│   ├── registry.py             ← File Registry (SQLite interface)
│   ├── organiser.py            ← Organiser / Grouping Engine
│   ├── monitor.py              ← Periodic Monitor
│   ├── scheduler.py            ← Scheduler integration
│   └── backup.py               ← Backup Tracker
│
├── ai/
│   ├── llm_engine.py           ← LLM Engine (Ollama wrapper)
│   ├── ocr_engine.py           ← OCR Engine (Tesseract / TrOCR)
│   └── image_engine.py         ← Image Description Engine (VLM)
│
├── search/
│   └── search_engine.py        ← Search Engine (embedding + rerank)
│
├── ui/
│   ├── app.py                  ← Main UI entry point
│   ├── dashboard.py            ← Dashboard / Home view
│   ├── suggestions.py          ← Suggestions panel
│   ├── search_panel.py         ← Search panel
│   └── backup_panel.py         ← Backup Dashboard
│
├── data/
│   ├── registry.db             ← SQLite database (git-ignored)
│   └── logs/
│       └── scan_runs.log       ← Scheduler run logs
│
└── tests/
    ├── test_scanner.py
    ├── test_registry.py
    ├── test_llm_engine.py
    └── test_search.py
```

---

*This document describes the intended design and logic of the AI File Organiser. No implementation code is included here. All module boundaries, data models, and interaction flows defined above serve as the authoritative reference for development.*
