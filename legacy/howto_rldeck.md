# RLDeck: Porting Guide & Architecture

Welcome to the RLDeck transition! This document outlines the step-by-step plan to migrate from the Python Textual TUI to a modern, lightning-fast FastAPI + Web UI architecture.

## Core Philosophy
1. **Never Break the Engine:** `src/core`, `src/engine`, and `src/models` remain untouched.
2. **Strangler Fig Pattern:** Do not delete `apps/tui` until `apps/rldeck` is 100% functional.
3. **TensorBoard First:** Stop writing custom plots. Let TensorFlow log to disk, and let TensorBoard render the UI.
4. **Browser is King:** Terminals are bad at video and charts. Browsers excel at them.

## Phase 1: Backend Foundation (FastAPI)
**Goal:** Replace `apps.cli.main` and TUI process management with a robust REST API.
1. Implement `apps/rldeck/api/main.py` using FastAPI.
2. Build `TrainingManager` (`services/training_manager.py`). It should accept a Pydantic `RunConfig`, instantiate the `TrainingSessionBuilder`, and start the training loop in a background `multiprocessing.Process`.
3. Create the `/api/train/start` and `/api/train/stop` REST endpoints.
4. *Test:* You should be able to trigger a headless training run using Postman, curl, or Swagger UI (`http://localhost:8000/docs`).

## Phase 2: TensorBoard Integration
**Goal:** Eliminate custom metrics tracking and IPC UDP broadcasting.
1. Modify `BaseOffPolicyTrainer` and `BaseOnPolicyTrainer`. Replace the UDP `MetricsBroadcaster` with a standard `tf.summary.SummaryWriter`.
2. Ensure metrics like `Score`, `Loss`, `Epsilon`, and `Steps/Sec` are logged directly to the `output/run_name/logs` directory.
3. Implement `TensorBoardManager` in FastAPI to programmatically launch `tensorboard --logdir output` on a background port (e.g., 6006).

## Phase 3: The LLM Autopilot (WebSockets)
**Goal:** Move the LLM out of a TUI tab into a fluid, stateful WebSocket connection.
1. Create a WebSocket endpoint in FastAPI: `/ws/autopilot`.
2. Connect it to your existing `LLMConnector` and `LlamaCppAdapter`.
3. When the LLM issues a tool call (e.g., `update_live_hyperparameter`), the FastAPI server executes the tool against the active `TrainingManager` and sends the result back through the socket.

## Phase 4: Frontend Development (React/Vue)
**Goal:** Build the actual UI inside `apps/rldeck/ui`.
1. Initialize a Vite project (React/TypeScript or Vue).
2. **Experiment Builder:** Embed the Monaco Editor to allow direct YAML editing. Use a UI component library (like Tailwind/Shadcn) to fetch and display past runs from the SQLite database.
3. **Live Dashboard:** Create a split-pane layout. One half embeds the TensorBoard iframe (`<iframe src="http://localhost:6006">`). The other half contains your Autopilot Chat window.
4. **Arena/Video:** Use standard HTML5 `<video>` tags to play the `.mp4` files saved by `imageio`. For live Arena viewing, stream base64 JPEG strings over a WebSocket to an `<img>` tag.

## Phase 5: Sunset the TUI
**Goal:** Clean up the codebase.
1. Once RLDeck can do everything the TUI could do, delete `apps/tui`.
2. Delete `apps/cli` (if no longer needed).
3. Delete custom TUI tracking logic in the trainers (e.g., the complex IPC JSON payload builders).
4. Update `combine_codebase.py` to target the new `apps/rldeck` directories.
