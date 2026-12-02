
# -*- coding: utf-8 -*-
"""Графический калькулятор моносервисной модели Эрланга (Tkinter)."""

import csv
import datetime as dt
import sys
import tkinter as tk
from tkinter import ttk, messagebox, filedialog

import erlang_core as core

TASK_TITLES = {
    1: "1. Оценка характеристик (v, a → p, m)",
    2: "2. Допустимый трафик (v, p → a, m)",
    3: "3. Оценка нагрузки (v, m → a, p)",
    4: "4. Планирование ресурса (a, p → v, m)",
    5: "5. Ресурс по занятости (a, m → v, p)",
    6: "6. Ресурс и трафик (p, m → v, a)",
}


class ErlangApp(tk.Tk):
    def __init__(self):
        super().__init__()
        self.title("Калькулятор моносервисной модели Эрланга")
        self.geometry("980x720")
        self.minsize(900, 660)
        self.configure(bg="#F4F6FA")
        self.history = []
        self.counter = 0
        self._build_style()
        self._build_ui()
        self._on_task_change()

    # ---------- оформление ----------
    def _build_style(self):
        style = ttk.Style(self)
        try:
            style.theme_use("clam")
        except tk.TclError:
            pass
        style.configure("TFrame", background="#F4F6FA")
        style.configure("Card.TFrame", background="#FFFFFF", relief="flat")
        style.configure("TLabel", background="#F4F6FA", foreground="#1F2937",
                        font=("Segoe UI", 10))
        style.configure("Card.TLabel", background="#FFFFFF", foreground="#1F2937",
                        font=("Segoe UI", 10))
        style.configure("H1.TLabel", background="#F4F6FA", foreground="#152A5A",
                        font=("Segoe UI Semibold", 17))
        style.configure("H2.TLabel", background="#FFFFFF", foreground="#152A5A",
                        font=("Segoe UI Semibold", 12))
        style.configure("Hint.TLabel", background="#F4F6FA", foreground="#6B7280",
                        font=("Segoe UI", 9))
        style.configure("Result.TLabel", background="#FFFFFF", foreground="#152A5A",
                        font=("Segoe UI Semibold", 15))
        style.configure("TButton", font=("Segoe UI", 10), padding=6)
        style.configure("Accent.TButton", font=("Segoe UI Semibold", 10), padding=7,
                        background="#2F5DA8", foreground="white")
        style.map("Accent.TButton", background=[("active", "#244B8A")])
        style.configure("TCombobox", padding=4)
        style.configure("Treeview", font=("Segoe UI", 9), rowheight=34)
        style.configure("Treeview.Heading", font=("Segoe UI Semibold", 9))

    # ---------- интерфейс ----------
    def _build_ui(self):
        header = ttk.Frame(self, style="TFrame", padding=(18, 14, 18, 6))
        header.pack(fill="x")
        ttk.Label(header, text="Калькулятор моносервисной модели Эрланга",
                  style="H1.TLabel").pack(anchor="w")
        ttk.Label(header,
                  text="Модель M/M/v/0 с явными потерями · шесть типовых задач",
                  style="Hint.TLabel").pack(anchor="w", pady=(2, 0))

        body = ttk.Frame(self, style="TFrame", padding=(18, 6, 18, 6))
        body.pack(fill="both", expand=False)

        # --- карточка ввода ---
        card = ttk.Frame(body, style="Card.TFrame", padding=14)
        card.pack(fill="x")
        ttk.Label(card, text="Исходные данные", style="H2.TLabel").grid(
            row=0, column=0, columnspan=4, sticky="w")

        ttk.Label(card, text="Тип задачи", style="Card.TLabel").grid(
            row=1, column=0, sticky="w", pady=(10, 2))
        self.task_var = tk.StringVar(value=TASK_TITLES[1])
        self.task_box = ttk.Combobox(card, textvariable=self.task_var, state="readonly",
                                     values=[TASK_TITLES[i] for i in range(1, 7)], width=42)
        self.task_box.grid(row=1, column=1, columnspan=3, sticky="w", pady=(10, 2))
        self.task_box.bind("<<ComboboxSelected>>", lambda e: self._on_task_change())

        self.lbl1 = ttk.Label(card, text="Число каналов v", style="Card.TLabel")
        self.lbl2 = ttk.Label(card, text="Трафик a, Эрл", style="Card.TLabel")
        self.lbl1.grid(row=2, column=0, sticky="w", pady=(8, 2))
        self.lbl2.grid(row=2, column=2, sticky="w", pady=(8, 2), padx=(20, 0))
        self.entry1 = ttk.Entry(card, font=("Segoe UI", 11), width=18)
        self.entry2 = ttk.Entry(card, font=("Segoe UI", 11), width=18)
        self.entry1.grid(row=3, column=0, columnspan=2, sticky="w")
        self.entry2.grid(row=3, column=2, columnspan=2, sticky="w", padx=(20, 0))
        self.entry1.bind("<Return>", lambda e: self.calculate())
        self.entry2.bind("<Return>", lambda e: self.calculate())

        btns = ttk.Frame(card, style="Card.TFrame")
        btns.grid(row=4, column=0, columnspan=4, sticky="w", pady=(14, 0))
        ttk.Button(btns, text="Рассчитать", style="Accent.TButton",
                   command=self.calculate).pack(side="left")
        ttk.Button(btns, text="Очистить поля", command=self.clear_fields).pack(
            side="left", padx=(8, 0))
        ttk.Button(btns, text="Экспорт истории", command=self.export_history).pack(
            side="left", padx=(8, 0))

        self.status = ttk.Label(card, text="", style="Card.TLabel", foreground="#B42318")
        self.status.grid(row=5, column=0, columnspan=4, sticky="w", pady=(8, 0))

        # --- карточка результатов ---
        res = ttk.Frame(body, style="Card.TFrame", padding=14)
        res.pack(fill="x", pady=(10, 0))
        ttk.Label(res, text="Результаты расчёта", style="H2.TLabel").grid(
            row=0, column=0, columnspan=5, sticky="w")
        self.res_vars = {}
        names = [("v", "Каналы v"), ("a", "Трафик a, Эрл"),
                 ("p", "Потери p, %"), ("m", "Занято m"), ("d", "Загрузка δ, %")]
        for i, (key, title) in enumerate(names):
            ttk.Label(res, text=title, style="Card.TLabel").grid(
                row=1, column=i, sticky="w", padx=(0, 18), pady=(8, 0))
            var = tk.StringVar(value="—")
            self.res_vars[key] = var
            ttk.Label(res, textvariable=var, style="Result.TLabel").grid(
                row=2, column=i, sticky="w", padx=(0, 18))

        # --- история ---
        hist = ttk.Frame(self, style="TFrame", padding=(18, 8, 18, 12))
        hist.pack(fill="both", expand=True)
        top = ttk.Frame(hist, style="TFrame")
        top.pack(fill="x")
        ttk.Label(top, text="История расчётов", style="H2.TLabel",
                  background="#F4F6FA").pack(side="left")
        ttk.Button(top, text="Очистить историю", command=self.clear_history).pack(side="right")

        cols = ("id", "task", "given", "v", "a", "p", "m", "d", "time")
        heads = ("№", "Задача", "Исходные данные", "v", "a, Эрл", "p, %",
                 "m", "δ, %", "Время")
        widths = (44, 230, 170, 60, 80, 70, 70, 70, 70)
        self.tree = ttk.Treeview(hist, columns=cols, show="headings", height=10)
        for c, h, w in zip(cols, heads, widths):
            self.tree.heading(c, text=h)
            self.tree.column(c, width=w, anchor="center" if c != "task" else "w")
        self.tree.pack(fill="both", expand=True, pady=(6, 0))

    # ---------- логика ----------
    def _current_task(self) -> int:
        return int(self.task_var.get().split(".")[0])

    def _on_task_change(self):
        task = self._current_task()
        known = core.TASKS[task][1]
        self.lbl1.configure(text=core.PARAM_NAMES[known[0]])
        self.lbl2.configure(text=core.PARAM_NAMES[known[1]])
        self.entry1.delete(0, "end")
        self.entry2.delete(0, "end")
        self.status.configure(text="")
        self._reset_results()
        self.entry1.focus_set()

    def _reset_results(self):
        for var in self.res_vars.values():
            var.set("—")

    @staticmethod
    def _parse(text: str) -> float:
        text = text.strip().replace(",", ".").replace(" ", "")
        if not text:
            raise ValueError("Поле не заполнено")
        return float(text)

    def calculate(self):
        task = self._current_task()
        known = core.TASKS[task][1]
        try:
            val1 = self._parse(self.entry1.get())
            val2 = self._parse(self.entry2.get())
            params = {known[0]: val1, known[1]: val2}
            if known[0] == "v" or known[1] == "v":
                v_val = params.get("v")
                if v_val is None or not float(v_val).is_integer():
                    raise ValueError("Число каналов v должно быть целым")
                params["v"] = int(v_val)
            core.validate(task, **params)
            res = core.solve(task, **params)
        except ValueError as exc:
            self.status.configure(text="Ошибка: " + str(exc))
            messagebox.showerror("Некорректные данные", str(exc))
            return
        self.status.configure(text="")
        self._show(res)
        self._add_history(task, params, res)

    def _show(self, res: core.Result):
        self.res_vars["v"].set(str(res.v))
        self.res_vars["a"].set(f"{res.a:.4f}")
        self.res_vars["p"].set(f"{res.p * 100:.3f}")
        self.res_vars["m"].set(f"{res.m:.4f}")
        self.res_vars["d"].set(f"{res.delta * 100:.2f}")

    def _add_history(self, task, params, res):
        self.counter += 1
        given = ", ".join(f"{k}={params[k]:g}" for k in core.TASKS[task][1])
        self.history.append({
            "id": self.counter, "task": task, "given": given,
            "v": res.v, "a": res.a, "p": res.p, "m": res.m,
            "delta": res.delta, "time": dt.datetime.now().strftime("%H:%M:%S"),
        })
        self.tree.insert("", "end", values=(
            self.counter, core.TASKS[task][0], given, res.v,
            f"{res.a:.3f}", f"{res.p * 100:.2f}", f"{res.m:.3f}",
            f"{res.delta * 100:.1f}", dt.datetime.now().strftime("%H:%M:%S")))

    def clear_fields(self):
        self.entry1.delete(0, "end")
        self.entry2.delete(0, "end")
        self.status.configure(text="")
        self._reset_results()
        self.entry1.focus_set()

    def clear_history(self):
        self.history.clear()
        self.counter = 0
        for item in self.tree.get_children():
            self.tree.delete(item)

    def export_history(self):
        if not self.history:
            messagebox.showinfo("Экспорт", "История пуста")
            return
        path = filedialog.asksaveasfilename(defaultextension=".csv",
                                            filetypes=[("CSV", "*.csv")])
        if not path:
            return
        with open(path, "w", newline="", encoding="utf-8-sig") as f:
            writer = csv.writer(f, delimiter=";")
            writer.writerow(["№", "Задача", "Исходные", "v", "a", "p", "m", "delta", "Время"])
            for row in self.history:
                writer.writerow([row["id"], row["task"], row["given"], row["v"],
                                 row["a"], row["p"], row["m"], row["delta"], row["time"]])
        messagebox.showinfo("Экспорт", "История сохранена:\n" + path)


def enable_dpi_awareness() -> None:
    """Согласование логических и физических пикселей в Windows."""
    if sys.platform == "win32":
        try:
            import ctypes
            ctypes.windll.shcore.SetProcessDpiAwareness(1)
        except Exception:
            pass


if __name__ == "__main__":
    enable_dpi_awareness()
    ErlangApp().mainloop()