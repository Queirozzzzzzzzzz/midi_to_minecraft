"""Janela do app: escolhe o MIDI e o mundo e gera mapa, sons e música com um clique."""
import queue
import threading
import tkinter as tk
from tkinter import filedialog, messagebox, ttk
from tkinter.scrolledtext import ScrolledText

from world_builder.gui.commands import FORM_FIELDS, PIPELINE, Form, build_argv, validate
from world_builder.gui.runner import run_command

POLL_MS = 100
WINDOW_SIZE = "980x720"
MIDI_TYPES = [("Arquivos MIDI", "*.mid *.midi"), ("Todos os arquivos", "*.*")]

STEP_BUTTONS = (
    ("Analisar MIDI", ("analyze",)),
    ("Ver plano", ("plan",)),
    ("Preparar mundo", ("setup-pack",)),
    ("Gerar mapa", ("build-map",)),
    ("Gerar sons", ("build-sounds",)),
    ("Gerar música", ("build-datapack",)),
)
GAME_COMMANDS = (
    ("/function notes:all", "Para, limpa, recarrega, constrói e inicia"),
    ("/function notes:camera", "Vai para a câmera"),
    ("/function notes:camera_save", "Salva sua posição como câmera"),
    ("/reload", "Recarrega o datapack"),
    ("/function notes:build", "Constrói o mapa"),
    ("/function notes:start", "Inicia a música"),
    ("/function notes:stop", "Para e remove os carrinhos"),
    ("/function notes:clear", "Desfaz o mapa"),
    ("/function notes:camera_reset", "Volta à câmera padrão"),
)


class App(tk.Tk):
    def __init__(self) -> None:
        super().__init__()
        self.title("World Builder")
        self.geometry(WINDOW_SIZE)
        self.minsize(820, 600)
        self._vars = {name: tk.StringVar(value=getattr(Form(), name)) for name in FORM_FIELDS}
        self._log_queue: queue.Queue[str | None] = queue.Queue()
        self._buttons: list[ttk.Button] = []
        self._running = False

        self._build_layout()
        self.after(POLL_MS, self._drain_log)

    def form(self) -> Form:
        return Form(**{name: var.get() for name, var in self._vars.items()})

    def start_job(self, commands: tuple[str, ...]) -> None:
        if self._running:
            return
        form = self.form()
        error = validate(commands, form)
        if error:
            messagebox.showwarning("World Builder", error)
            return
        jobs = [(command, build_argv(command, form)) for command in commands]
        self._set_running(True)
        threading.Thread(target=self._run_jobs, args=(jobs,), daemon=True).start()

    def _run_jobs(self, jobs: list[tuple[str, list[str]]]) -> None:
        for command, argv in jobs:
            self._log_queue.put(f"\n▶ {command}\n")
            if not run_command(command, argv, self._log_queue.put):
                self._log_queue.put(f"✖ {command} falhou\n")
                break
        else:
            self._log_queue.put("\n✔ Concluído\n")
        self._log_queue.put(None)

    def _drain_log(self) -> None:
        while not self._log_queue.empty():
            item = self._log_queue.get_nowait()
            if item is None:
                self._set_running(False)
            else:
                self._append_log(item)
        self.after(POLL_MS, self._drain_log)

    def _append_log(self, text: str) -> None:
        self._log.configure(state="normal")
        self._log.insert("end", text)
        self._log.see("end")
        self._log.configure(state="disabled")

    def _set_running(self, running: bool) -> None:
        self._running = running
        state = "disabled" if running else "normal"
        for button in self._buttons:
            button.configure(state=state)
        self._status.set("Executando..." if running else "Pronto")

    def _build_layout(self) -> None:
        main = ttk.Frame(self, padding=12)
        main.pack(fill="both", expand=True)
        main.columnconfigure(0, weight=1)
        main.rowconfigure(3, weight=1)

        self._build_music_section(main).grid(row=0, column=0, sticky="ew")
        self._build_world_section(main).grid(row=1, column=0, sticky="ew", pady=8)
        self._build_actions(main).grid(row=2, column=0, sticky="ew")
        self._build_log(main).grid(row=3, column=0, sticky="nsew", pady=8)
        self._build_game_commands(main).grid(row=4, column=0, sticky="ew")

    def _build_music_section(self, parent: ttk.Frame) -> ttk.LabelFrame:
        frame = ttk.LabelFrame(parent, text="Música", padding=8)
        frame.columnconfigure(1, weight=1)
        self._path_row(frame, 0, "Arquivo MIDI", "midi", self._choose_midi)
        self._entry_row(frame, 1, "Trilhas (ex.: 0,1)", "tracks", width=14)
        self._entry_row(frame, 2, "Limitar a (segundos)", "seconds", width=14)
        return frame

    def _build_world_section(self, parent: ttk.Frame) -> ttk.LabelFrame:
        frame = ttk.LabelFrame(parent, text="Mundo e mapa", padding=8)
        frame.columnconfigure(1, weight=1)
        self._path_row(frame, 0, "Pasta do mundo", "world", self._choose_world)

        options = ttk.Frame(frame)
        options.grid(row=1, column=0, columnspan=3, sticky="w", pady=(6, 0))
        labeled = (
            ("Origem X", "origin_x"), ("Y", "origin_y"), ("Z", "origin_z"),
            ("Espaçamento", "spacing"), ("Trilho (blocos)", "runway"),
            ("Extensão", "extension"), ("Nota (ms)", "length_ms"),
        )
        for index, (label, key) in enumerate(labeled):
            row, column = divmod(index, 4)
            ttk.Label(options, text=label).grid(row=row, column=column * 2, sticky="e", padx=(8, 4), pady=2)
            ttk.Entry(options, textvariable=self._vars[key], width=8).grid(row=row, column=column * 2 + 1)
        ttk.Label(frame, text="Vazio = saves/tiktok_test na pasta do Minecraft", foreground="gray").grid(
            row=2, column=0, columnspan=3, sticky="w", pady=(4, 0))
        return frame

    def _build_actions(self, parent: ttk.Frame) -> ttk.Frame:
        frame = ttk.Frame(parent)
        self._add_button(frame, "Gerar tudo", PIPELINE, side="left", padx=(0, 12))
        for label, commands in STEP_BUTTONS:
            self._add_button(frame, label, commands, side="left", padx=2)
        self._status = tk.StringVar(value="Pronto")
        ttk.Label(frame, textvariable=self._status).pack(side="right")
        return frame

    def _build_log(self, parent: ttk.Frame) -> ttk.LabelFrame:
        frame = ttk.LabelFrame(parent, text="Saída", padding=4)
        self._log = ScrolledText(frame, height=10, state="disabled", font=("Consolas", 10))
        self._log.pack(fill="both", expand=True)
        return frame

    def _build_game_commands(self, parent: ttk.Frame) -> ttk.LabelFrame:
        frame = ttk.LabelFrame(parent, text="No jogo (clique para copiar)", padding=8)
        for index, (command, description) in enumerate(GAME_COMMANDS):
            row, column = divmod(index, 3)
            button = ttk.Button(frame, text=command, command=lambda text=command: self._copy(text))
            button.grid(row=row * 2, column=column, sticky="ew", padx=4, pady=(4, 0))
            ttk.Label(frame, text=description, foreground="gray").grid(row=row * 2 + 1, column=column)
            frame.columnconfigure(column, weight=1)
        return frame

    def _add_button(self, parent: ttk.Frame, label: str, commands: tuple[str, ...], **pack: object) -> None:
        button = ttk.Button(parent, text=label, command=lambda: self.start_job(commands))
        button.pack(**pack)
        self._buttons.append(button)

    def _path_row(self, parent: ttk.Frame, row: int, label: str, key: str, chooser) -> None:
        ttk.Label(parent, text=label).grid(row=row, column=0, sticky="w", pady=2)
        ttk.Entry(parent, textvariable=self._vars[key]).grid(row=row, column=1, sticky="ew", padx=6)
        ttk.Button(parent, text="Procurar...", command=chooser).grid(row=row, column=2)

    def _entry_row(self, parent: ttk.Frame, row: int, label: str, key: str, width: int) -> None:
        ttk.Label(parent, text=label).grid(row=row, column=0, sticky="w", pady=2)
        ttk.Entry(parent, textvariable=self._vars[key], width=width).grid(row=row, column=1, sticky="w", padx=6)

    def _choose_midi(self) -> None:
        path = filedialog.askopenfilename(title="Escolha o MIDI", filetypes=MIDI_TYPES)
        if path:
            self._vars["midi"].set(path)

    def _choose_world(self) -> None:
        path = filedialog.askdirectory(title="Escolha a pasta do mundo")
        if path:
            self._vars["world"].set(path)

    def _copy(self, text: str) -> None:
        self.clipboard_clear()
        self.clipboard_append(text)
        self._status.set(f"Copiado: {text}")


def main() -> None:
    App().mainloop()


if __name__ == "__main__":
    main()
