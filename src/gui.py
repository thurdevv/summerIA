from __future__ import annotations

import queue
import threading
from pathlib import Path
from tkinter import filedialog

import customtkinter as ctk

from src.core.runtime import PortRuntime


ctk.set_appearance_mode("dark")
ctk.set_default_color_theme("blue")


def _short_workdir(workdir: Path) -> str:
    home = Path.home()
    try:
        if workdir == home or home in workdir.parents:
            return "~/" + str(workdir.relative_to(home)).replace("\\", "/")
    except ValueError:
        pass
    return str(workdir)


class SummerApp:
    def __init__(self):
        self.runtime = PortRuntime()
        self._busy = False
        self._result_queue: queue.Queue[tuple[str, bool]] = queue.Queue()

        self.window = ctk.CTk()
        self.window.title("Summer")
        self.window.geometry("900x680")
        self.window.minsize(640, 420)

        self._build_ui()
        self._append_system(
            "Summer pronta. Digite sua mensagem e pressione Enter para enviar."
            " Use Shift+Enter para nova linha."
        )
        self.window.after(100, self._poll_results)

    def _build_ui(self) -> None:
        # Header
        header = ctk.CTkFrame(self.window, height=56, corner_radius=0)
        header.pack(fill="x", side="top")
        header.pack_propagate(False)

        ctk.CTkLabel(
            header, text="Summer", font=ctk.CTkFont(size=20, weight="bold")
        ).pack(side="left", padx=(20, 12))

        self.workdir_label = ctk.CTkLabel(
            header,
            text=self._workdir_text(),
            font=ctk.CTkFont(size=12),
            text_color="#9aa5b1",
        )
        self.workdir_label.pack(side="left", padx=(0, 8))

        ctk.CTkButton(
            header, text="Mudar", width=70, height=28, command=self._on_change_workdir
        ).pack(side="left")

        ctk.CTkButton(
            header,
            text="Resetar conversa",
            width=150,
            height=28,
            fg_color="#3b3b3b",
            hover_color="#4a4a4a",
            command=self._on_reset,
        ).pack(side="right", padx=20)

        # Chat
        self.chat = ctk.CTkTextbox(
            self.window,
            font=ctk.CTkFont(size=13),
            wrap="word",
            state="disabled",
            corner_radius=10,
        )
        self.chat.pack(fill="both", expand=True, padx=12, pady=(12, 6))
        self.chat._textbox.tag_config("user", foreground="#7dd3c0", spacing1=6, spacing3=6)
        self.chat._textbox.tag_config("summer", foreground="#e6e6e6", spacing1=6, spacing3=6)
        self.chat._textbox.tag_config("error", foreground="#f28b82", spacing1=6, spacing3=6)
        self.chat._textbox.tag_config(
            "system",
            foreground="#7a7a7a",
            spacing1=4,
            spacing3=4,
            font=("Segoe UI", 10, "italic"),
        )
        self.chat._textbox.tag_config("label_user", foreground="#7dd3c0", font=("Segoe UI", 12, "bold"))
        self.chat._textbox.tag_config("label_summer", foreground="#a0c4ff", font=("Segoe UI", 12, "bold"))
        self.chat._textbox.tag_config("label_error", foreground="#f28b82", font=("Segoe UI", 12, "bold"))

        # Status
        self.status_label = ctk.CTkLabel(
            self.window,
            text="Pronta.",
            font=ctk.CTkFont(size=11),
            text_color="#9aa5b1",
            anchor="w",
        )
        self.status_label.pack(fill="x", padx=18, pady=(0, 4))

        # Input area
        input_frame = ctk.CTkFrame(self.window, height=110, corner_radius=10)
        input_frame.pack(fill="x", padx=12, pady=(0, 12))
        input_frame.pack_propagate(False)

        self.input_box = ctk.CTkTextbox(
            input_frame, height=80, font=ctk.CTkFont(size=13), wrap="word", corner_radius=8
        )
        self.input_box.pack(side="left", fill="both", expand=True, padx=10, pady=10)
        self.input_box.bind("<Return>", self._on_enter)

        self.send_button = ctk.CTkButton(
            input_frame, text="Enviar", width=110, height=80, command=self._on_send
        )
        self.send_button.pack(side="right", padx=(0, 10), pady=10)

        self.input_box.focus_set()

    def _workdir_text(self) -> str:
        return f"Diretório:  {_short_workdir(self.runtime.workdir)}"

    def _on_enter(self, event):
        if event.state & 0x1:  # Shift
            return None
        self._on_send()
        return "break"

    def _on_send(self) -> None:
        if self._busy:
            return
        msg = self.input_box.get("1.0", "end").strip()
        if not msg:
            return
        self.input_box.delete("1.0", "end")
        self._append_message("Você", msg, "label_user", "user")
        self._set_busy(True)
        threading.Thread(target=self._worker, args=(msg,), daemon=True).start()

    def _worker(self, msg: str) -> None:
        try:
            response = self.runtime.run(msg)
            self._result_queue.put((response, False))
        except Exception as e:
            self._result_queue.put((f"Erro inesperado: {e}", True))

    def _poll_results(self) -> None:
        try:
            while True:
                response, is_error = self._result_queue.get_nowait()
                self._on_response(response, is_error)
        except queue.Empty:
            pass
        self.window.after(100, self._poll_results)

    def _on_response(self, response: str, is_error: bool) -> None:
        label_tag = "label_error" if is_error else "label_summer"
        body_tag = "error" if is_error else "summer"
        role = "Erro" if is_error else "Summer"
        self._append_message(role, response, label_tag, body_tag)
        self._set_busy(False)

    def _set_busy(self, busy: bool) -> None:
        self._busy = busy
        if busy:
            self.status_label.configure(text="Pensando...")
            self.send_button.configure(state="disabled", text="...")
        else:
            self.status_label.configure(text="Pronta.")
            self.send_button.configure(state="normal", text="Enviar")

    def _append_message(self, role: str, content: str, label_tag: str, body_tag: str) -> None:
        self.chat.configure(state="normal")
        self.chat._textbox.insert("end", f"{role}\n", (label_tag,))
        self.chat._textbox.insert("end", f"{content}\n\n", (body_tag,))
        self.chat._textbox.see("end")
        self.chat.configure(state="disabled")

    def _append_system(self, text: str) -> None:
        self.chat.configure(state="normal")
        self.chat._textbox.insert("end", f"{text}\n\n", ("system",))
        self.chat._textbox.see("end")
        self.chat.configure(state="disabled")

    def _on_change_workdir(self) -> None:
        new = filedialog.askdirectory(
            initialdir=str(self.runtime.workdir), title="Escolha o diretório de trabalho"
        )
        if new:
            self.runtime.set_workdir(new)
            self.workdir_label.configure(text=self._workdir_text())
            self._append_system(f"Diretório de trabalho alterado para: {_short_workdir(self.runtime.workdir)}")

    def _on_reset(self) -> None:
        self.runtime.reset_history()
        self._append_system("Histórico da conversa limpo.")

    def run(self) -> None:
        self.window.mainloop()


def main() -> None:
    SummerApp().run()


if __name__ == "__main__":
    main()
