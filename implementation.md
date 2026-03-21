# Implementation Log

This document tracks how functions and modules are implemented for the AI File Organiser project.

## 1. Foundation
- `config.yaml`: Defines directories, valid/invalid paths, minimum file sizes, model identifiers.
- `requirements.txt`: Contains PyQt-replacement `customtkinter`, `PyMuPDF`, `pytesseract`, `ollama` client, etc.

## 2. Core Data Layer
- `core/registry.py`: Native `sqlite3` driver. Handles standard tables `files`, `groups`, `scan_runs`. Embedding searches are done offline using `numpy` cosine similarity directly against the deserialized blobs instead of vector extensions to stay lightweight and secure.

## 3. AI Engines
- `ai/llm_engine.py`: Uses `ollama` Python client to query local Base URL (`localhost:11434`) for completions, JSON extraction, and generating text embeddings.
- `ai/ocr_engine.py`: PyMuPDF wrapper. Falls back to `pytesseract` and `PIL` if the PDF contains little to no text, handling scanned document images.
- `ai/image_engine.py`: Directly streams image paths via Ollama using the Vision Language prompt to generate natural descriptions.

## 4. Core Business Logic
- `core/scanner.py`: Custom OS directory walker. Skips excluded directories dynamically. Identifies `.exe` files to skip LLM text extraction and hardcodes them as "installation_files". Evaluates `os.stat` to identify modified vs untracked files. Initiates AI content capture sequentially and upserts to Registry.
- `core/organiser.py`: Triggers Semantic AI grouping. Parses embedded texts using K-Means (`sklearn`) clustering to assign logical chunks to topic buckets, generating custom UUID folders.
- `search/search_engine.py`: Matches natural language strings by vectorizing user query and running `numpy` Cosine matching against tracked documents. Uses multi-stage hybrid querying.
- `core/monitor.py` / `core/scheduler.py` / `core/backup.py`: Background maintenance. Windows-native `schtasks` integration runs Python scripts silently.

## 5. UI Layer
- `ui/app.py`: Utilizes `customtkinter`. Left-aligned menu panel switching between frames. Supports Dashboard metrics, Suggestion Move approvals, Semantic searches, Registry View (to see all tracked files), and explicit Backup copy generation for external drives via `robocopy`.
- `ui/registry_panel.py`: Displays a complete list of all files present in the SQLite registry using a scrollable frame.
