"""FitSana AI desktop client. Run with Python 3.9+ and Tk."""
import sqlite3
import sys
import tkinter as tk
from datetime import date, timedelta
from tkinter import messagebox, ttk

from backend import accounts, database
from backend.recommend import recommend_rates

from backend import reporting
from desktop_more import (DesktopTools, BACKGROUND, WHITE, DARK, INK, MUTED, GREEN,
                          PALE, LINE, ERROR, FONT, money, label, button, field)


class FitSanaApp(DesktopTools):
    def __init__(self, root):
        self.root = root
        self.root.title("FitSana AI")
        self.root.geometry("1040x700")
        self.root.minsize(780, 630)
        self.root.configure(bg=BACKGROUND)
        self.root.option_add("*Font", (FONT, 10))
        style = ttk.Style(self.root)
        style.theme_use("clam")
        style.configure("Treeview", font=(FONT, 10), rowheight=36, background=WHITE,
                        fieldbackground=WHITE, foreground=INK, borderwidth=0)
        style.configure("Treeview.Heading", font=(FONT, 10, "bold"), background=PALE,
                        foreground=DARK, relief="flat", padding=(8, 9))
        style.map("Treeview", background=[("selected", "#d0eadd")],
                  foreground=[("selected", DARK)])
        style.configure("TEntry", fieldbackground=WHITE, bordercolor=LINE, padding=5)
        style.configure("TCombobox", padding=4)
        self.root.protocol("WM_DELETE_WINDOW", self.close)
        database.initialize()
        self.db = database.connect()
        self.user = None
        self.show_login()

    def close(self):
        if hasattr(self, "preview_dir"):
            self.preview_dir.cleanup()
        self.db.close()
        self.root.destroy()

    def _clear(self):
        self.root.unbind("<Return>")
        for child in self.root.winfo_children():
            child.destroy()

    def _header(self):
        top = tk.Frame(self.root, bg=DARK)
        top.pack(fill="x")
        label(top, "FitSana AI", 20, True, WHITE).pack(side="left", padx=25, pady=13)
        if self.user is not None:
            tk.Button(top, text="Шығу", command=self.logout, bg=DARK, fg=WHITE,
                      activebackground=GREEN, activeforeground=WHITE, relief="flat",
                      bd=0, padx=12, pady=6, cursor="hand2").pack(side="right", padx=(0, 15))
            label(top, self.user["name"], 10, color="#d5e7df").pack(side="right", padx=8)

    def show_login(self, email="", notice=""):
        self.user = None
        self._clear()
        self._header()
        panel = tk.Frame(self.root, bg=WHITE, padx=28, pady=22,
                         highlightthickness=1, highlightbackground=LINE)
        panel.pack(pady=52, ipadx=10)
        label(panel, "Қызметкердің кіруі", 22, True).pack(anchor="w")
        self.auth_fields = {"email": tk.StringVar(value=email), "password": tk.StringVar()}
        field(panel, "Электрондық пошта", self.auth_fields["email"]).focus_set()
        field(panel, "Құпиясөз", self.auth_fields["password"], show="•")
        self.auth_notice = tk.StringVar(value=notice)
        tk.Label(panel, textvariable=self.auth_notice, bg=WHITE, fg=GREEN if notice else ERROR,
                 wraplength=365, justify="left").pack(anchor="w", pady=(7, 0))
        actions = tk.Frame(panel, bg=WHITE)
        actions.pack(fill="x", pady=(10, 2))
        button(actions, "Кіру", self.submit_login, True).pack(side="left")
        button(actions, "Тіркелу", self.show_register).pack(side="left", padx=8)
        button(panel, "Құпиясөзді ұмыттым", self.show_recovery).pack(anchor="w", pady=(10, 0))
        self.root.bind("<Return>", lambda event: self.submit_login())

    def submit_login(self):
        try:
            user = accounts.login(self.db, {k:v.get() for k,v in self.auth_fields.items()})
            with self.db:
                reporting.record(self.db, user["id"], "account", "Десктопқа кіру")
            self.user = user
        except (ValueError, sqlite3.Error) as exc:
            self.auth_notice.set(str(exc))
            return
        self.show_clients()

    def logout(self):
        try:
            with self.db:
                reporting.record(self.db, self.user["id"], "account", "Десктоптан шығу")
        finally:
            self.show_login()

    def show_register(self):
        self._clear()
        self._header()
        panel = tk.Frame(self.root, bg=WHITE, padx=26, pady=13,
                         highlightthickness=1, highlightbackground=LINE)
        panel.pack(pady=16)
        label(panel, "Қызметкерді тіркеу", 19, True).pack(anchor="w", pady=(0, 4))
        form = tk.Frame(panel, bg=WHITE)
        form.pack(fill="x")
        fields = {}
        rows = (("name", "Аты-жөні"), ("email", "Электрондық пошта"),
                ("phone", "Телефон"), ("role", "Рөл"), ("password", "Құпиясөз"),
                ("repeat", "Құпиясөзді қайталау"))
        for index,(key,title) in enumerate(rows):
            group = tk.Frame(form, bg=WHITE)
            group.grid(row=index//2, column=index%2, sticky="ew", padx=5, pady=4)
            fields[key] = tk.StringVar(value=accounts.ROLES[0] if key == "role" else "")
            field(group, title, fields[key], show="•" if key in ("password", "repeat") else "",
                  choices=accounts.ROLES if key == "role" else None)
        consent = tk.BooleanVar()
        tk.Checkbutton(panel, text="Деректерімді өңдеуге келісемін", variable=consent,
                       bg=WHITE, activebackground=WHITE).pack(anchor="w", pady=(8, 0))
        notice = tk.StringVar()
        tk.Label(panel, textvariable=notice, bg=WHITE, fg=ERROR).pack(anchor="w")
        def save():
            data = {k:v.get() for k,v in fields.items()}
            try:
                with self.db:
                    accounts.create_account(self.db, {**data, "agree":consent.get()})
            except (ValueError, sqlite3.Error) as exc:
                notice.set(str(exc))
                return
            self.show_login(data["email"], "Аккаунт ашылды. Құпиясөзіңізді енгізіңіз.")
        actions = tk.Frame(panel,bg=WHITE)
        actions.pack(fill="x", pady=8)
        button(actions, "Аккаунт ашу", save, True).pack(side="left")
        button(actions, "Кіруге оралу", self.show_login).pack(side="left", padx=8)

    def _page(self, name, heading):
        self._clear()
        self._header()
        tabs = tk.Frame(self.root, bg=WHITE, padx=22)
        tabs.pack(fill="x")
        for title,callback in (("Клиенттер", self.show_clients), ("Тарифтер", self.show_rates),
                               ("AI-көмекші", self.show_ai), ("Талдау", self.show_statistics),
                               ("Тарих", self.show_history), ("Есеп", self.show_reports),
                               ("Профиль", self.show_profile)):
            nav = tk.Frame(tabs,bg=WHITE)
            nav.pack(side="left",padx=(0, 12))
            b = tk.Button(nav,text=title,command=callback,background=WHITE,
                          activebackground=PALE,foreground=GREEN if title == name else MUTED,
                          font=(FONT,11,"bold"), relief="flat",borderwidth=0, cursor="hand2",
                          padx=9,pady=9)
            b.pack()
            tk.Frame(nav,height=3,bg=GREEN if title == name else WHITE).pack(fill="x")
        button(tabs, "Веб-сайт", self.launch_site).pack(side="right", padx=2, pady=3)
        body = tk.Frame(self.root, bg=BACKGROUND, padx=26, pady=18)
        body.pack(fill="both", expand=True)
        label(body, heading, 22, True).pack(anchor="w", pady=(0, 12))
        return body

    def _rates(self):
        return [dict(r) for r in self.db.execute("SELECT * FROM rates ORDER BY price,id")]

    def show_clients(self):
        body = self._page("Клиенттер", "Клиенттер мен абонементтер")
        all_rows = database.all_clients(self.db)
        active = sum(r["status"]==database.ACTIVE for r in all_rows)
        metrics = tk.Frame(body,bg=BACKGROUND)
        metrics.pack(fill="x", pady=(0,13))
        for index,(title,val) in enumerate((("Клиент саны",len(all_rows)),("Белсенді",active),
                                            ("Мерзімі біткен",len(all_rows)-active))):
            tile = tk.Frame(metrics, bg=WHITE, padx=14, pady=8,
                            highlightthickness=1, highlightbackground=LINE)
            tile.grid(row=0,column=index,sticky="ew",padx=(0,8))
            metrics.columnconfigure(index,weight=1,uniform="kpi")
            label(tile,title,9,color=MUTED).pack(anchor="w")
            label(tile,str(val),17,True,DARK).pack(anchor="w")
        toolbar = tk.Frame(body,bg=BACKGROUND)
        toolbar.pack(fill="x",pady=(0, 8))
        label(toolbar, "Аты-жөнімен іздеу", 10).pack(side="left", padx=(0,8))
        search = tk.StringVar()
        ttk.Entry(toolbar,textvariable=search,width=25).pack(side="left")
        choices = ["Барлық тариф"] + [r["name"] for r in self._rates()]
        filter_rate = tk.StringVar(value=choices[0])
        filter_status = tk.StringVar(value="Барлық күй")
        for variable, options in ((filter_rate, choices),
                                  (filter_status, ["Барлық күй", database.ACTIVE, database.EXPIRED])):
            ttk.Combobox(toolbar, textvariable=variable, values=options, width=14,
                         state="readonly").pack(side="left", padx=4)
        button(toolbar,"Клиент қосу",self.edit_client,True).pack(side="right")
        pane = tk.Frame(body,bg=WHITE)
        pane.pack(fill="both", expand=True)
        columns = ("name","rate","start","end","status")
        tree = ttk.Treeview(pane, columns=columns, show="headings", selectmode="browse", height=7)
        titles = ("Клиент","Тариф","Басталуы","Аяқталуы","Күйі")
        for i,(key,title) in enumerate(zip(columns,titles)):
            tree.heading(key,text=title,anchor="w")
            tree.column(key,width=180 if i==0 else 135,minwidth=80,anchor="w")
        scroll = ttk.Scrollbar(pane,orient="vertical",command=tree.yview)
        scroll.pack(side="right",fill="y")
        tree.configure(yscrollcommand=scroll.set)
        tree.pack(fill="both",expand=True)
        order = {"column": "id", "reverse": False}

        def filter_rows(*_):
            tree.delete(*tree.get_children())
            key = order["column"]
            rows = sorted(all_rows, key=lambda row: row[key] if key == "id"
                          else str(row[key]).casefold(), reverse=order["reverse"])
            for row in rows:
                if search.get().strip().casefold() not in row["name"].casefold():
                    continue
                if filter_rate.get() != choices[0] and filter_rate.get() != row["rate"]:
                    continue
                if filter_status.get() != "Барлық күй" and filter_status.get() != row["status"]:
                    continue
                tree.insert("", "end", iid=str(row["id"]), values=[row[k] for k in columns])

        def sort_by(key):
            order["reverse"] = key == order["column"] and not order["reverse"]
            order["column"] = key
            for col, title in zip(columns, titles):
                arrow = (" ↓" if order["reverse"] else " ↑") if col == key else ""
                tree.heading(col, text=title + arrow)
            filter_rows()

        for key in columns:
            tree.heading(key, command=lambda key=key: sort_by(key))
        for variable in (search, filter_rate, filter_status):
            variable.trace_add("write", filter_rows)
        filter_rows()
        def selected(action):
            item = tree.selection()
            if item:
                action(int(item[0]))
            else:
                messagebox.showinfo("Клиентті таңдау","Алдымен тізімнен клиентті таңдаңыз.",parent=self.root)
        tree.bind("<Double-1>",lambda event: selected(self.edit_client))
        actions = tk.Frame(body,bg=BACKGROUND)
        actions.pack(fill="x",pady=(9,0))
        button(actions,"Өңдеу",lambda:selected(self.edit_client)).pack(side="left")
        button(actions,"Абонементті ұзарту",lambda:selected(self.renew)).pack(side="left",padx=8)
        button(actions, "Жою", lambda: selected(self.delete_client)).pack(side="left")
        button(actions, "Күнтізбе", lambda: self.launch_site("/calendar")).pack(side="right")

    def renew(self, client_id):
        try:
            with self.db:
                database.renew_client(self.db, client_id)
                updated = database.must_row(self.db, "clients", client_id)
                new_end = updated["end"]
                reporting.record(self.db, self.user["id"], "client", "Абонемент ұзартылды: " + updated["name"], new_end)
        except (ValueError, sqlite3.Error) as exc:
            messagebox.showerror("Абонемент",str(exc),parent=self.root)
            return
        self.show_clients()
        messagebox.showinfo("Абонемент ұзартылды","Жаңа аяқталу күні — "+new_end,parent=self.root)

    def edit_client(self, client_id=None):
        rates = self._rates()
        if not rates:
            messagebox.showerror("Тарифтер","Алдымен тариф қосыңыз.",parent=self.root)
            return
        dlg = tk.Toplevel(self.root)
        dlg.title("Клиентті өңдеу" if client_id else "Клиент қосу")
        dlg.transient(self.root)
        dlg.grab_set()
        form = tk.Frame(dlg, bg=WHITE, padx=24, pady=14)
        form.pack(fill="both",expand=True)
        label(form,dlg.title(),18,True).pack(anchor="w")
        if client_id:
            row = database.must_row(self.db, "clients", client_id)
            current_rate = next(r for r in rates if r["id"] == row["rate_id"])
        else:
            current_rate = rates[0]
            today = date.today()
            row = {"name":"","start":str(today),"end":str(today+timedelta(days=current_rate["days"]-1)),
                   "status":database.ACTIVE}
        values = {k:tk.StringVar(value=row[k]) for k in ("name","start","end","status")}
        tariff = tk.StringVar(value=current_rate["name"])
        field(form,"Аты-жөні",values["name"]).focus_set()
        ratebox = field(form,"Тариф",tariff,choices=[r["name"] for r in rates])
        field(form,"Басталу күні (YYYY-MM-DD)",values["start"])
        field(form,"Аяқталу күні (YYYY-MM-DD)",values["end"])
        field(form,"Күйі",values["status"],choices=(database.ACTIVE,database.EXPIRED))
        def fill_end(*_):
            if client_id:
                return
            try:
                start = date.fromisoformat(values["start"].get())
                rate = next(r for r in rates if r["name"]==tariff.get())
                values["end"].set(str(start+timedelta(days=rate["days"]-1)))
            except ValueError:
                pass
        ratebox.bind("<<ComboboxSelected>>",fill_end)
        values["start"].trace_add("write",fill_end)
        def save():
            data = {k:v.get() for k,v in values.items()}
            data.update(id=client_id,rate=next(r["id"] for r in rates if r["name"]==tariff.get()))
            try:
                with self.db:
                    database.save_client(self.db,data)
                    action = "Клиент өзгертілді" if client_id else "Клиент қосылды"
                    reporting.record(self.db, self.user["id"], "client", action, data["name"])
            except (ValueError,sqlite3.Error) as exc:
                messagebox.showerror("Деректерді тексеріңіз",str(exc),parent=dlg)
                return
            dlg.destroy()
            self.show_clients()
            messagebox.showinfo("Клиент", "Мәліметтер сақталды.", parent=self.root)
        bar=tk.Frame(form,bg=WHITE)
        bar.pack(fill="x",pady=12)
        button(bar,"Сақтау",save,True).pack(side="left")
        button(bar,"Бас тарту",dlg.destroy).pack(side="left",padx=8)

    def show_rates(self):
        body=self._page("Тарифтер","Абонемент тарифтері")
        columns=("name","price","days","coaching","description")
        tree=ttk.Treeview(body,columns=columns,show="headings",height=8)
        for key,title,width in zip(columns,("Тариф","Баға","Мерзім","Жеке сабақ","Сипаттама"),(120,100,80,90,340)):
            tree.heading(key,text=title,anchor="w")
            tree.column(key,width=width,minwidth=55,anchor="w")
        for rate in self._rates():
            tree.insert("","end",values=(rate["name"],money(rate["price"]),str(rate["days"])+" күн",
                                         rate["coaching"],rate["description"]))
        tree.pack(fill="x")
        button(body,"AI арқылы тариф таңдау",self.show_ai,True).pack(anchor="w",pady=15)

    def show_ai(self):
        body=self._page("AI-көмекші","AI тариф көмекшісі")
        label(body,"Клиент қалай жаттыққысы келетінін және абонементке қанша қаржы бөлетінін енгізіңіз.",
              11,color=MUTED,wraplength=700).pack(anchor="w",pady=(0,16))
        entry = tk.Frame(body,bg=WHITE,highlightthickness=1,highlightbackground=LINE,padx=19,pady=13)
        entry.pack(fill="x")
        self.goal=tk.StringVar()
        self.budget=tk.StringVar()
        field(entry,"Клиенттің мақсаты",self.goal).focus_set()
        label(entry,"Мысалы, «Жаттықтырушымен жеке дайындалғым келеді».",9,color=MUTED).pack(anchor="w",pady=(3,0))
        budget_area=tk.Frame(entry,bg=WHITE)
        budget_area.pack(anchor="w")
        field(budget_area,"Абонементке бөлінген бюджет (₸)",self.budget)
        button(entry,"Ұсыныс алу",self.request_recommendation,True).pack(anchor="w",pady=(13,2))
        result=tk.Frame(body,bg=PALE,padx=18,pady=13,highlightthickness=1,highlightbackground="#bedcc9")
        result.pack(fill="x",pady=(14,0))
        self.result_title=tk.StringVar(value="Ұсыныс")
        self.result_message=tk.StringVar(value="Мақсат пен бюджетті енгізген соң ұсыныс осы жерде көрінеді.")
        label(result,"",14,True,DARK,textvariable=self.result_title).pack(anchor="w")
        self.result_label=label(result,"",11,color=INK,textvariable=self.result_message,
                                wraplength=820)
        self.result_label.pack(anchor="w",pady=(4,0))
        result.bind("<Configure>",lambda e: self.result_label.configure(wraplength=max(180,e.width-40)))
        self.root.bind("<Return>",lambda event:self.request_recommendation())

    def request_recommendation(self):
        try:
            result=recommend_rates(self._rates(),self.goal.get(),self.budget.get())
            with self.db:
                reporting.record(self.db, self.user["id"], "ai",
                                 self.goal.get() + " • " + self.budget.get() + " ₸",
                                 result["message"])
        except (ValueError,sqlite3.Error) as exc:
            self.result_title.set("Енгізілген деректерді тексеріңіз")
            self.result_message.set(str(exc))
            return
        if result["plan"]:
            plan=result["plan"]
            heading=f'{plan["name"]}  ·  {money(plan["price"])}'
        else:
            heading={"clarify":"Мақсатты нақтылау","over_budget":"Мақсат пен бюджетке сай тариф жоқ",
                     "no_plans":"Сұранысқа сай тариф жоқ"}.get(result["status"],"Ұсыныс")
        self.result_title.set(heading)
        self.result_message.set(result["message"])


if __name__ == "__main__":
    window = tk.Tk()
    FitSanaApp(window)
    window.mainloop()
