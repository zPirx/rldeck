# /apps/tui/tabs/llm_autopilot_tab.py
import os
import json
import asyncio
from datetime import datetime
from typing import List, Optional, Dict, Any

from textual.app import ComposeResult
from textual.widgets import Static, Input, Button, Markdown, TextArea
from textual.containers import Vertical, Horizontal, VerticalScroll
from textual.binding import Binding
from textual.message import Message
from textual import events, on
from rich.text import Text

from ..ui.view_models import ConfigViewModel
from src.services.llm.llm_connector import LLMConnector, LLMError
from ..widgets.modal_dialogs import FileSelectionDialog, InputDialog

class LLMAutopilotTab(Vertical):
    BINDINGS =[
        Binding("ctrl+l", "submit_prompt", "Submit Prompt"),
        Binding("ctrl+s", "save_session", "Save Session"),
        Binding("ctrl+o", "load_session", "Load Session"),
        Binding("ctrl+y", "copy_chat", "Copy Chat"),
        Binding("ctrl+u", "copy_tools", "Copy Tool Log"),
    ]

    # 100% SAFE CSS
    DEFAULT_CSS = """
    LLMAutopilotTab {
        padding: 1;
        height: 100%;
        overflow: hidden;
    }

    #llm_header {
        height: 1;
        margin-bottom: 1;
    }

    #llm_output_title {
        width: 1fr;
        text-align: left;
    }

    #llm_token_counter {
        width: auto;
        text-align: right;
        color: $warning;
    }

    #llm_chat_log {
        height: 2fr;
        border: round $primary;
        background: $surface;
        margin-bottom: 1;
    }

    #llm_tool_log {
        height: 1fr;
        border: round $primary;
        background: $surface;
        padding: 0 1;
    }

    #llm_chat_input {
        height: 5;
        margin-top: 1;
        border: tall $secondary;
    }

    #llm_button_bar {
        height: 3;
        margin-top: 1;
        layout: grid;
        grid-size: 4 1;
        grid-gutter: 1;
    }

    .llm-btn {
        width: 100%;
        height: 100%;
    }

    .prompt-container, .response-container {
        height: auto;
        padding: 0 1;
    }

    .prompt-prefix, .response-prefix {
        width: 2;
        margin-right: 1;
    }
    """

    def __init__(self, view_model: ConfigViewModel):
        super().__init__()
        self.view_model = view_model
        self.conversation_history: List[Dict[str, Any]] =[]
        self.session_save_dir = "./workspace/sessions"
        os.makedirs(self.session_save_dir, exist_ok=True)

    def compose(self) -> ComposeResult:
        with Horizontal(id="llm_header"):
            yield Static("Chat Output", id="llm_output_title", classes="sub-title")
            yield Static("Sys: ~0 | Chat: ~0", id="llm_token_counter")

        chat_log = VerticalScroll(id="llm_chat_log")
        chat_log.border_title = "Conversation"
        yield chat_log

        tool_log = VerticalScroll(id="llm_tool_log")
        tool_log.border_title = "Tool Activity Log"
        yield tool_log

        text_input = TextArea(
            id="llm_chat_input",
            soft_wrap=True,
            theme="monokai"
        )
        text_input.placeholder = "Enter your command... (Ctrl+L to send)"
        yield text_input

        with Horizontal(id="llm_button_bar"):
            yield Button("💾 Save", id="btn_save_session", variant="success", classes="llm-btn", tooltip="Ctrl+S")
            yield Button("📂 Load", id="btn_load_session", variant="primary", classes="llm-btn", tooltip="Ctrl+O")
            yield Button("📋 Chat", id="btn_copy_chat", variant="default", classes="llm-btn", tooltip="Ctrl+Y")
            yield Button("🛠️ Tools", id="btn_copy_tools", variant="default", classes="llm-btn", tooltip="Ctrl+U")

    def on_mount(self) -> None:
        self.query_one("#llm_chat_log").mount(Markdown("*LLM Autopilot ready.*"))
        self.query_one("#llm_tool_log").mount(Markdown("*Detailed tool logs appear here...*"))
        self._update_token_counter()

    def _update_token_counter(self):
        try:
            sys_prompt = self.app.autopilot_service.get_active_system_prompt()
            sys_tokens = len(sys_prompt) // 4

            chat_chars = sum(len(str(msg.get("content", ""))) for msg in self.conversation_history)
            chat_tokens = chat_chars // 4

            self.query_one("#llm_token_counter").update(f"Sys: ~{sys_tokens:,} | Chat: ~{chat_tokens:,}")
        except Exception:
            pass

    def _add_chat_entry(self, text: str, role: str, is_markdown: bool = False):
        chat_log = self.query_one("#llm_chat_log")
        prefix, color = (">", "blue") if role == "user" else ("<", "green") if role == "assistant" else ("!", "yellow")

        content_widget = Markdown(text) if is_markdown else Static(text)
        container = Horizontal(
            Static(Text.from_markup(f"[bold {color}]{prefix}[/]"), classes="prompt-prefix"),
            content_widget,
            classes="response-container"
        )
        chat_log.mount(container)
        chat_log.scroll_end(animate=False)
        self._update_token_counter()

    def inject_autonomous_prompt(self, run_id: str, remaining: int, goal: str):
        prompt_text = (
            f"SYSTEM: Autonomous run `{run_id}` has completed.\n"
            f"Experiments remaining in loop: {remaining}.\n"
            f"Current Goal: {goal}\n\n"
            "Please use `get_run_details` to analyze this run, then suggest next steps."
        )
        self._add_chat_entry(prompt_text, "user")
        self.conversation_history.append({"role": "user", "content": prompt_text})
        self.query_one("#llm_chat_input").disabled = True
        self.run_worker(self._handle_llm_command(), exclusive=True)

    def action_submit_prompt(self) -> None:
        text_area = self.query_one("#llm_chat_input")
        user_message = text_area.text.strip()
        if not user_message or text_area.disabled:
            return
        self._add_chat_entry(user_message, "user")
        self.conversation_history.append({"role": "user", "content": user_message})
        text_area.clear()
        text_area.disabled = True
        self.run_worker(self._handle_llm_command(), exclusive=True)

    async def _handle_llm_command(self, is_follow_up: bool = False):
        chat_log = self.query_one("#llm_chat_log")
        response_content_widget = Markdown("*Thinking...*", classes="response-text")
        response_container = Horizontal(
            Static(Text.from_markup("[bold green]<[/]"), classes="response-prefix"),
            response_content_widget,
            classes="response-container"
        )
        chat_log.mount(response_container)
        chat_log.scroll_end(animate=False)

        system_prompt = self.app.autopilot_service.get_active_system_prompt()
        tools = self.app.autopilot_service.get_active_tools()
        history = list(self.app.autopilot_service.get_conversation_history_slice(self.conversation_history))

        if is_follow_up and history and history[-1]["role"] == "tool":
            history[-1]["content"] += "\n(Note: Data displayed. Do not repeat tables.)"

        try:
            stream = self.app.llm_connector.stream_completion_async(messages=[{"role": "system", "content": system_prompt}] + history, tools=tools)
            full_response_text = ""
            tool_calls_raw = {}
            async for delta in stream:
                if delta.get("content"):
                    full_response_text += delta["content"]
                    response_content_widget.update(full_response_text.strip())
                    chat_log.scroll_end(animate=False)
                if delta.get("tool_calls"):
                    for chunk in delta["tool_calls"]:
                        idx = chunk["index"]
                        if idx not in tool_calls_raw:
                            tool_calls_raw[idx] = {"id": chunk.get("id"), "function": {"name": "", "arguments": ""}, "type": "function"}
                        f_info = tool_calls_raw[idx]["function"]
                        if "name" in chunk["function"]: f_info["name"] += chunk["function"]["name"]
                        if "arguments" in chunk["function"]: f_info["arguments"] += chunk["function"]["arguments"]

            assistant_msg = {"role": "assistant", "content": full_response_text}
            if tool_calls_raw:
                self.conversation_history.append(assistant_msg)
                for _, tc in sorted(tool_calls_raw.items()):
                    fname = tc["function"]["name"]
                    fargs = json.loads(tc["function"]["arguments"])
                    self.log_tool_activity(f"**CALL:** `{fname}`")
                    result = await self.app.autopilot_service.execute_tool(fname, fargs)
                    self._add_chat_entry(f"**Tool Result ({fname}):**\n\n{result}", "tool", is_markdown=True)
                    self.conversation_history.append({"role": "tool", "tool_call_id": tc.get("id"), "name": fname, "content": result})
                await self._handle_llm_command(is_follow_up=True)
            else:
                self.conversation_history.append(assistant_msg)
        except Exception as e:
            response_content_widget.update(f"**Error:** {str(e)}")
        finally:
            self.query_one("#llm_chat_input").disabled = False
            self.query_one("#llm_chat_input").focus()
            chat_log.scroll_end(animate=False)
            self._update_token_counter()

    def log_tool_activity(self, message: str):
        self.query_one("#llm_tool_log").mount(Markdown(message))
        self.query_one("#llm_tool_log").scroll_end(animate=False)

    @on(Button.Pressed)
    def on_button_pressed(self, event: Button.Pressed) -> None:
        if event.button.id == "btn_save_session": self.action_save_session()
        elif event.button.id == "btn_load_session": self.run_worker(self.action_load_session())
        elif event.button.id == "btn_copy_chat": self.action_copy_chat()
        elif event.button.id == "btn_copy_tools": self.action_copy_tools()

    async def action_save_session(self) -> None:
        filename = await self.app.push_screen_wait(InputDialog("Save Session As (filename only):", "session_1"))
        if filename:
            path = os.path.join(self.session_save_dir, f"{filename}.json")
            with open(path, "w") as f: json.dump(self.conversation_history, f, indent=2)
            self.app.notify(f"Session Saved: {filename}.json")

    async def action_load_session(self) -> None:
        filepath = await self.app.push_screen_wait(FileSelectionDialog("Load Session", self.session_save_dir, ".json"))
        if filepath:
            try:
                with open(filepath, "r") as f: self.conversation_history = json.load(f)
                self.query_one("#llm_chat_log").remove_children()
                for e in self.conversation_history:
                    self._add_chat_entry(e["content"], e["role"], is_markdown=(e["role"] != "user"))
                self.app.notify(f"Session Loaded: {os.path.basename(filepath)}")
                self._update_token_counter()
            except Exception as e:
                self.app.notify(f"Load failed: {e}", severity="error")

    def action_copy_chat(self) -> None:
        text = "\n".join([f"[{e['role'].upper()}]: {e['content']}" for e in self.conversation_history])
        if text:
            self.app.copy_to_clipboard(text)
            self.app.notify("Chat history copied to clipboard.")

    def action_copy_tools(self) -> None:
        md_widgets = self.query_one("#llm_tool_log").query(Markdown)
        text = "\n\n---\n\n".join([m.markdown for m in md_widgets])
        if text:
            self.app.copy_to_clipboard(text)
            self.app.notify("Tool activity log copied to clipboard.")
