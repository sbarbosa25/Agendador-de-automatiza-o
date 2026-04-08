import tkinter as tk
from tkinter import ttk, filedialog, messagebox
import json
import os
import subprocess
import threading
import time
import datetime
import schedule
import sys
from pathlib import Path

# ──────────────────────────────────────────────
# PERSISTÊNCIA
# ──────────────────────────────────────────────
DATA_FILE = os.path.join(os.path.dirname(os.path.abspath(__file__)), "agendamentos.json")
LOG_FILE  = os.path.join(os.path.dirname(os.path.abspath(__file__)), "execucoes.json")

def carregar_dados(arquivo):
    if os.path.exists(arquivo):
        with open(arquivo, "r", encoding="utf-8") as f:
            return json.load(f)
    return []

def salvar_dados(arquivo, dados):
    with open(arquivo, "w", encoding="utf-8") as f:
        json.dump(dados, f, ensure_ascii=False, indent=2)

# ──────────────────────────────────────────────
# CORES / ESTILO
# ──────────────────────────────────────────────
COR_BG        = "#0F1923"
COR_PANEL     = "#162333"
COR_BORDA     = "#1E3048"
COR_ACCENT    = "#F0A500"
COR_ACCENT2   = "#1A6EFF"
COR_TEXTO     = "#E8EEF5"
COR_TEXTO2    = "#7A94B0"
COR_ENTRADA   = "#0D1B2A"
COR_SUCESSO   = "#00C48C"
COR_ERRO      = "#FF4D6A"
COR_HOVER     = "#243750"

FONTE_TITULO  = ("Segoe UI", 13, "bold")
FONTE_LABEL   = ("Segoe UI", 9, "bold")
FONTE_NORMAL  = ("Segoe UI", 9)
FONTE_SMALL   = ("Segoe UI", 8)
FONTE_MONO    = ("Consolas", 9)

# ──────────────────────────────────────────────
# HELPERS DE ESTILO
# ──────────────────────────────────────────────
def _btn(parent, texto, cmd, cor_bg=COR_ACCENT, cor_fg="#0F1923", width=14):
    b = tk.Button(
        parent, text=texto, command=cmd,
        bg=cor_bg, fg=cor_fg,
        font=("Segoe UI", 9, "bold"),
        relief="flat", bd=0,
        padx=12, pady=6,
        cursor="hand2", width=width,
        activebackground=COR_HOVER, activeforeground=COR_TEXTO
    )
    b.bind("<Enter>", lambda e: b.config(bg=_lighten(cor_bg)))
    b.bind("<Leave>", lambda e: b.config(bg=cor_bg))
    return b

def _lighten(hex_color):
    try:
        r = min(255, int(hex_color[1:3], 16) + 25)
        g = min(255, int(hex_color[3:5], 16) + 25)
        b = min(255, int(hex_color[5:7], 16) + 25)
        return f"#{r:02x}{g:02x}{b:02x}"
    except Exception:
        return hex_color

def _separator(parent, pady=6):
    f = tk.Frame(parent, height=1, bg=COR_BORDA)
    f.pack(fill="x", padx=20, pady=pady)

# ──────────────────────────────────────────────
# MOTOR DE AGENDAMENTO (thread em background)
# ──────────────────────────────────────────────
class MotorAgendamento:
    DIAS_MAP = {
        "SEG": "monday", "TER": "tuesday", "QUA": "wednesday",
        "QUI": "thursday", "SEX": "friday", "SAB": "saturday", "DOM": "sunday"
    }

    def __init__(self):
        self._thread = None
        self._rodando = False
        self._jobs_ids = []

    def iniciar(self):
        if self._rodando:
            return
        self._rodando = True
        self._thread = threading.Thread(target=self._loop, daemon=True)
        self._thread.start()

    def _loop(self):
        while self._rodando:
            schedule.run_pending()
            time.sleep(10)

    def recarregar(self, agendamentos, callback_log):
        schedule.clear()
        for ag in agendamentos:
            if not ag.get("ativo", True):
                continue
            script = ag.get("script", "")
            for horario in ag.get("horarios", []):
                for dia in ag.get("dias", []):
                    dia_en = self.DIAS_MAP.get(dia)
                    if not dia_en:
                        continue
                    job_fn = self._criar_job(script, dia, horario, callback_log)
                    getattr(schedule.every(), dia_en).at(horario).do(job_fn)

    def _criar_job(self, script, dia, horario, callback_log):
        def job():
            inicio = datetime.datetime.now()
            try:
                resultado = subprocess.run(
                    [sys.executable, script],
                    capture_output=True, text=True, timeout=300
                )
                status = "Sucesso" if resultado.returncode == 0 else "Falha"
            except Exception as ex:
                status = f"Falha"
            fim = datetime.datetime.now()
            duracao = round((fim - inicio).total_seconds(), 2)
            entrada = {
                "script": os.path.basename(script),
                "dia_exec": inicio.strftime("%d/%m/%Y"),
                "horario": inicio.strftime("%H:%M"),
                "status": status,
                "duracao": f"{duracao}s"
            }
            logs = carregar_dados(LOG_FILE)
            logs.append(entrada)
            salvar_dados(LOG_FILE, logs)
            if callback_log:
                callback_log(entrada)
        return job

motor = MotorAgendamento()

# ──────────────────────────────────────────────
# APP PRINCIPAL
# ──────────────────────────────────────────────
class AgendadorApp(tk.Tk):
    def __init__(self):
        super().__init__()
        self.title("Agendador de Automatização  •  by Samuel Santos")
        self.geometry("820x620")
        self.minsize(780, 560)
        self.configure(bg=COR_BG)
        self.resizable(True, True)

        self.agendamentos = carregar_dados(DATA_FILE)

        self._construir_ui()
        motor.iniciar()
        motor.recarregar(self.agendamentos, self._novo_log_externo)
        self._atualizar_lista_agendamentos()

    # ── UI PRINCIPAL ─────────────────────────
    def _construir_ui(self):
        self.container = tk.Frame(self, bg=COR_BG)
        self.container.pack(fill="both", expand=True)

        self.tela1 = self._tela_principal(self.container)
        self.tela2 = self._tela_log(self.container)

        self.tela1.pack(fill="both", expand=True)

    # ── TELA 1 ───────────────────────────────
    def _tela_principal(self, parent):
        frame = tk.Frame(parent, bg=COR_BG)

        # ── Cabeçalho ──
        cabecalho = tk.Frame(frame, bg=COR_PANEL, pady=14)
        cabecalho.pack(fill="x")
        tk.Label(cabecalho, text="⚙  AGENDADOR DE AUTOMATIZAÇÃO",
                 font=("Segoe UI", 14, "bold"), bg=COR_PANEL, fg=COR_ACCENT).pack()
        tk.Label(cabecalho, text="Desenvolvimento: Samuel Santos",
                 font=FONTE_SMALL, bg=COR_PANEL, fg=COR_TEXTO2).pack()

        # ── Conteúdo ──
        corpo = tk.Frame(frame, bg=COR_BG)
        corpo.pack(fill="both", expand=True, padx=20, pady=10)

        # coluna esq / dir
        col_esq = tk.Frame(corpo, bg=COR_BG)
        col_esq.pack(side="left", fill="both", expand=True, padx=(0, 8))
        col_dir = tk.Frame(corpo, bg=COR_BG)
        col_dir.pack(side="right", fill="both", expand=True, padx=(8, 0))

        # ── SCRIPT ──
        card_script = self._card(col_esq, "📄  SCRIPT PYTHON")
        linha_script = tk.Frame(card_script, bg=COR_PANEL)
        linha_script.pack(fill="x", pady=(0, 4))
        self.var_script = tk.StringVar()
        entry_script = tk.Entry(linha_script, textvariable=self.var_script,
                                bg=COR_ENTRADA, fg=COR_TEXTO, insertbackground=COR_TEXTO,
                                relief="flat", font=FONTE_NORMAL, bd=0)
        entry_script.pack(side="left", fill="x", expand=True, ipady=6, padx=(0, 4))
        tk.Button(linha_script, text="...", command=self._selecionar_script,
                  bg=COR_ACCENT2, fg="white", relief="flat", font=("Segoe UI", 9, "bold"),
                  padx=10, pady=4, cursor="hand2").pack(side="right")

        # ── DIAS ──
        card_dias = self._card(col_esq, "📅  DIAS DA SEMANA")
        dias_frame = tk.Frame(card_dias, bg=COR_PANEL)
        dias_frame.pack(fill="x", pady=(0, 2))
        self.vars_dias = {}
        self._btns_dias = {}
        dias = ["SEG", "TER", "QUA", "QUI", "SEX", "SAB", "DOM"]

        def _fazer_toggle(dia, btn, var):
            def _toggle():
                novo = not var.get()
                var.set(novo)
                if novo:
                    btn.config(bg=COR_ACCENT, fg="#0F1923",
                               font=("Segoe UI", 8, "bold"))
                else:
                    btn.config(bg=COR_ENTRADA, fg=COR_TEXTO2,
                               font=("Segoe UI", 8, "normal"))
            return _toggle

        for i, dia in enumerate(dias):
            v = tk.BooleanVar(value=False)
            self.vars_dias[dia] = v
            btn = tk.Button(
                dias_frame, text=dia,
                bg=COR_ENTRADA, fg=COR_TEXTO2,
                font=("Segoe UI", 8, "normal"),
                relief="flat", bd=0,
                width=4, pady=6,
                cursor="hand2",
                activebackground=COR_ACCENT,
                activeforeground="#0F1923"
            )
            btn.config(command=_fazer_toggle(dia, btn, v))
            btn.grid(row=0, column=i, padx=3, pady=2)
            self._btns_dias[dia] = btn

        # ── HORÁRIOS ──
        card_hor = self._card(col_esq, "🕐  HORÁRIOS DE EXECUÇÃO  (HH:MM)")
        self.entries_horarios = []
        grid_hor = tk.Frame(card_hor, bg=COR_PANEL)
        grid_hor.pack(fill="x")
        for i in range(8):
            e = tk.Entry(grid_hor, width=8, bg=COR_ENTRADA, fg=COR_TEXTO,
                         insertbackground=COR_TEXTO, relief="flat",
                         font=FONTE_MONO, justify="center")
            e.insert(0, "")
            row, col = divmod(i, 4)
            e.grid(row=row, column=col, padx=4, pady=3, ipady=5)
            self.entries_horarios.append(e)

        # ── BOTÕES ──
        btn_frame = tk.Frame(col_esq, bg=COR_BG, pady=8)
        btn_frame.pack(fill="x")
        _btn(btn_frame, "✔  AGENDAR", self._agendar, cor_bg=COR_ACCENT, width=12).pack(side="left", padx=4)
        _btn(btn_frame, "📋  LOG", self._abrir_log, cor_bg=COR_ACCENT2, cor_fg="white", width=10).pack(side="left", padx=4)
        _btn(btn_frame, "✕  CANCELAR", self._cancelar, cor_bg="#2A3848", cor_fg=COR_TEXTO, width=12).pack(side="left", padx=4)

        # ── LISTA AGENDAMENTOS (coluna dir) ──
        card_lista = self._card(col_dir, "📌  AGENDAMENTOS CONFIRMADOS")
        self.tree_ag = self._treeview(
            card_lista,
            cols=["Script", "Dias", "Horários", "Ativo"],
            widths=[120, 130, 110, 44],
            altura=14
        )
        self.tree_ag.column("c3", anchor="center")

        # checkbox simulado via tag
        self.tree_ag.bind("<ButtonRelease-1>", self._toggle_ativo)

        btn_excluir = _btn(col_dir, "🗑  EXCLUIR SELECIONADO", self._excluir_agendamento,
                           cor_bg="#2A3848", cor_fg=COR_ERRO, width=22)
        btn_excluir.pack(pady=(4, 0), anchor="e", padx=4)

        return frame

    # ── TELA 2 (LOG) ─────────────────────────
    def _tela_log(self, parent):
        frame = tk.Frame(parent, bg=COR_BG)

        cabecalho = tk.Frame(frame, bg=COR_PANEL, pady=14)
        cabecalho.pack(fill="x")
        tk.Label(cabecalho, text="📊  VISUALIZADOR DE EVENTOS",
                 font=("Segoe UI", 14, "bold"), bg=COR_PANEL, fg=COR_ACCENT).pack()
        tk.Label(cabecalho, text="Desenvolvimento: Samuel Santos",
                 font=FONTE_SMALL, bg=COR_PANEL, fg=COR_TEXTO2).pack()

        corpo = tk.Frame(frame, bg=COR_BG, padx=20, pady=10)
        corpo.pack(fill="both", expand=True)

        tk.Label(corpo, text="HISTÓRICO DE EXECUÇÕES",
                 font=FONTE_LABEL, bg=COR_BG, fg=COR_ACCENT).pack(anchor="w", pady=(0, 4))

        self.tree_log = self._treeview(
            corpo,
            cols=["Script", "Data", "Horário", "Status", "Duração", "Remover"],
            widths=[160, 90, 70, 80, 80, 60],
            altura=16
        )
        self.tree_log.column("c5", anchor="center")

        self.tree_log.tag_configure("sucesso", foreground=COR_SUCESSO)
        self.tree_log.tag_configure("falha",   foreground=COR_ERRO)

        btn_frame = tk.Frame(corpo, bg=COR_BG, pady=8)
        btn_frame.pack(fill="x")
        _btn(btn_frame, "🗑  REMOVER MARCADOS", self._remover_logs,
             cor_bg="#2A3848", cor_fg=COR_ERRO, width=20).pack(side="left", padx=4)
        _btn(btn_frame, "🔄  ATUALIZAR", self._atualizar_log,
             cor_bg=COR_ACCENT2, cor_fg="white", width=14).pack(side="left", padx=4)
        _btn(btn_frame, "⬅  TELA INICIAL", self._voltar_tela1,
             cor_bg=COR_ACCENT, width=14).pack(side="right", padx=4)

        return frame

    # ── COMPONENTES ──────────────────────────
    def _card(self, parent, titulo):
        outer = tk.Frame(parent, bg=COR_BORDA, pady=1, padx=1)
        outer.pack(fill="x", pady=5)
        inner = tk.Frame(outer, bg=COR_PANEL, padx=12, pady=10)
        inner.pack(fill="x")
        tk.Label(inner, text=titulo, font=FONTE_LABEL,
                 bg=COR_PANEL, fg=COR_ACCENT).pack(anchor="w", pady=(0, 6))
        return inner

    def _treeview(self, parent, cols, widths, altura=10):
        style = ttk.Style()
        style.theme_use("clam")
        style.configure("Custom.Treeview",
                        background=COR_ENTRADA, foreground=COR_TEXTO,
                        fieldbackground=COR_ENTRADA, rowheight=26,
                        borderwidth=0, font=FONTE_NORMAL)
        style.configure("Custom.Treeview.Heading",
                        background=COR_BORDA, foreground=COR_ACCENT,
                        font=FONTE_LABEL, relief="flat")
        style.map("Custom.Treeview",
                  background=[("selected", COR_HOVER)],
                  foreground=[("selected", COR_TEXTO)])

        frame = tk.Frame(parent, bg=COR_ENTRADA)
        frame.pack(fill="both", expand=True)

        # Nomes internos das colunas (strings simples, sem #)
        cols_id = [f"c{i}" for i in range(len(cols))]
        tv = ttk.Treeview(frame, columns=cols_id, show="headings",
                          height=altura, style="Custom.Treeview")

        for cid, col, w in zip(cols_id, cols, widths):
            tv.heading(cid, text=col)
            tv.column(cid, width=w, minwidth=w, anchor="w")

        sb = ttk.Scrollbar(frame, orient="vertical", command=tv.yview)
        tv.configure(yscrollcommand=sb.set)
        tv.pack(side="left", fill="both", expand=True)
        sb.pack(side="right", fill="y")

        return tv

    # ── LÓGICA TELA 1 ─────────────────────────
    def _selecionar_script(self):
        path = filedialog.askopenfilename(
            title="Selecione o Script Python",
            filetypes=[("Python files", "*.py"), ("All files", "*.*")]
        )
        if path:
            self.var_script.set(path)

    def _agendar(self):
        script = self.var_script.get().strip()
        if not script:
            messagebox.showwarning("Atenção", "Selecione um script Python primeiro.")
            return
        if not os.path.exists(script):
            messagebox.showwarning("Atenção", "O arquivo de script não foi encontrado.")
            return

        dias_sel = [d for d, v in self.vars_dias.items() if v.get()]
        if not dias_sel:
            messagebox.showwarning("Atenção", "Selecione ao menos um dia da semana.")
            return

        horarios_raw = [e.get().strip() for e in self.entries_horarios if e.get().strip()]
        horarios_val = []
        for h in horarios_raw:
            try:
                datetime.datetime.strptime(h, "%H:%M")
                horarios_val.append(h)
            except ValueError:
                messagebox.showwarning("Atenção", f"Horário inválido: '{h}'. Use o formato HH:MM.")
                return

        if not horarios_val:
            messagebox.showwarning("Atenção", "Informe ao menos um horário de execução.")
            return

        resumo = (
            f"Script : {os.path.basename(script)}\n"
            f"Dias   : {', '.join(dias_sel)}\n"
            f"Horários: {', '.join(horarios_val)}\n\n"
            "Confirmar agendamento?"
        )
        if not messagebox.askyesno("Confirmar Agendamento", resumo):
            return

        novo = {
            "id": int(time.time() * 1000),
            "script": script,
            "dias": dias_sel,
            "horarios": horarios_val,
            "ativo": True
        }
        self.agendamentos.append(novo)
        salvar_dados(DATA_FILE, self.agendamentos)
        motor.recarregar(self.agendamentos, self._novo_log_externo)
        self._atualizar_lista_agendamentos()
        self._cancelar()
        messagebox.showinfo("Sucesso", "✅ Agendamento salvo com sucesso!")

    def _cancelar(self):
        self.var_script.set("")
        for dia, v in self.vars_dias.items():
            v.set(False)
            if dia in self._btns_dias:
                self._btns_dias[dia].config(
                    bg=COR_ENTRADA, fg=COR_TEXTO2,
                    font=("Segoe UI", 8, "normal")
                )
        for e in self.entries_horarios:
            e.delete(0, tk.END)

    def _atualizar_lista_agendamentos(self):
        for item in self.tree_ag.get_children():
            self.tree_ag.delete(item)
        for ag in self.agendamentos:
            nome = os.path.basename(ag.get("script", ""))
            dias = ", ".join(ag.get("dias", []))
            hors = ", ".join(ag.get("horarios", []))
            ativo = "✔" if ag.get("ativo", True) else "✘"
            iid = str(ag["id"])
            tag = "ativo" if ag.get("ativo", True) else "inativo"
            self.tree_ag.insert("", "end", iid=iid,
                                values=(nome, dias, hors, ativo),
                                tags=(tag,))
        self.tree_ag.tag_configure("ativo",   foreground=COR_TEXTO)
        self.tree_ag.tag_configure("inativo", foreground=COR_TEXTO2)

    def _toggle_ativo(self, event):
        region = self.tree_ag.identify("region", event.x, event.y)
        col    = self.tree_ag.identify_column(event.x)
        # identify_column returns #1,#2,... based on display order; c3 is 4th col → #4
        if region != "cell" or col != "#4":  # tkinter still returns #N for identify_column
            return
        item = self.tree_ag.identify_row(event.y)
        if not item:
            return
        for ag in self.agendamentos:
            if str(ag["id"]) == item:
                ag["ativo"] = not ag.get("ativo", True)
                break
        salvar_dados(DATA_FILE, self.agendamentos)
        motor.recarregar(self.agendamentos, self._novo_log_externo)
        self._atualizar_lista_agendamentos()

    def _excluir_agendamento(self):
        sel = self.tree_ag.selection()
        if not sel:
            messagebox.showwarning("Atenção", "Selecione um agendamento para excluir.")
            return
        if not messagebox.askyesno("Confirmar", "Excluir o agendamento selecionado?"):
            return
        ids_rem = {int(s) for s in sel}
        self.agendamentos = [a for a in self.agendamentos if a["id"] not in ids_rem]
        salvar_dados(DATA_FILE, self.agendamentos)
        motor.recarregar(self.agendamentos, self._novo_log_externo)
        self._atualizar_lista_agendamentos()

    # ── LÓGICA TELA 2 ─────────────────────────
    def _abrir_log(self):
        self.tela1.pack_forget()
        self.tela2.pack(fill="both", expand=True)
        self._atualizar_log()

    def _voltar_tela1(self):
        self.tela2.pack_forget()
        self.tela1.pack(fill="both", expand=True)

    def _atualizar_log(self):
        for item in self.tree_log.get_children():
            self.tree_log.delete(item)
        logs = carregar_dados(LOG_FILE)
        for i, lg in enumerate(logs):
            status  = lg.get("status", "")
            tag     = "sucesso" if status == "Sucesso" else "falha"
            self.tree_log.insert("", "end", iid=str(i),
                                 values=(
                                     lg.get("script", ""),
                                     lg.get("dia_exec", ""),
                                     lg.get("horario", ""),
                                     status,
                                     lg.get("duracao", ""),
                                     "☐"
                                 ), tags=(tag,))

    def _remover_logs(self):
        sel = self.tree_log.selection()
        if not sel:
            messagebox.showwarning("Atenção", "Selecione registros para remover.")
            return
        indices_rem = {int(s) for s in sel}
        logs = carregar_dados(LOG_FILE)
        logs = [lg for i, lg in enumerate(logs) if i not in indices_rem]
        salvar_dados(LOG_FILE, logs)
        self._atualizar_log()

    def _novo_log_externo(self, entrada):
        # chamado pela thread do motor – agenda atualização na UI thread
        self.after(100, self._atualizar_log)


# ──────────────────────────────────────────────
# ENTRY POINT
# ──────────────────────────────────────────────
if __name__ == "__main__":
    # Instala schedule se não tiver
    try:
        import schedule
    except ImportError:
        import subprocess as _sp
        _sp.check_call([sys.executable, "-m", "pip", "install", "schedule", "-q"])
        import schedule

    app = AgendadorApp()
    app.mainloop()