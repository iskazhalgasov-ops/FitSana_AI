"""Additional FitSana desktop views and shared Tk controls."""
import sqlite3
import sys
import tkinter as tk
import webbrowser
from pathlib import Path
from tempfile import TemporaryDirectory
from tkinter import filedialog, messagebox, ttk

from backend import accounts, analysis, database, mail, reporting

BACKGROUND = "#f4f7f5"
WHITE = "#ffffff"
DARK = "#183c34"
INK = "#1c302b"
MUTED = "#50675e"
GREEN = "#176e53"
PALE = "#e5f2ea"
LINE = "#d3dfd8"
ERROR = "#983e33"
FONT = "Segoe UI" if sys.platform == "win32" else "DejaVu Sans"


def money(value):
    return f"{value:,}".replace(",", " ") + " ₸"


def label(parent, text, size=11, bold=False, color=INK, **kwargs):
    return tk.Label(parent, text=text, font=(FONT, size, "bold" if bold else "normal"),
                    fg=color, bg=parent.cget("bg"), justify="left", anchor="w", **kwargs)


def button(parent, text, command, primary=False):
    return tk.Button(parent, text=text, command=command, font=(FONT, 10, "bold"),
                     fg=WHITE if primary else DARK, bg=GREEN if primary else PALE,
                     activebackground=DARK if primary else LINE,
                     activeforeground=WHITE if primary else DARK,
                     relief="flat", bd=0, highlightthickness=0, padx=14, pady=8,
                     cursor="hand2")


def field(parent, text, variable, show=None, choices=None):
    label(parent, text, 10, True).pack(anchor="w", pady=(6, 3))
    if choices is None:
        widget = ttk.Entry(parent, textvariable=variable, show=show or "", font=(FONT, 11))
    else:
        widget = ttk.Combobox(parent, textvariable=variable, values=choices,
                              state="readonly", font=(FONT, 11))
    widget.pack(fill="x", ipady=3)
    return widget



EVENT_NAMES = {
    "ai": "AI ұсынысы", "client": "Клиент", "rate": "Тариф",
    "account": "Аккаунт", "report": "Есеп",
}


def form_error(root, exc):
    messagebox.showerror("Операция орындалмады", str(exc), parent=root)


def dialog(root, title):
    window = tk.Toplevel(root, bg=WHITE)
    window.title(title)
    window.transient(root)
    window.grab_set()
    panel = tk.Frame(window, bg=WHITE, padx=22, pady=18)
    panel.pack(fill="both", expand=True)
    label(panel, title, 16, True).pack(anchor="w", pady=(0, 8))
    return window, panel


class DesktopTools:
    def launch_site(self, path="/"):
        from site_launcher import open_website
        try:
            open_website(path)
        except (OSError, RuntimeError, ValueError) as exc:
            form_error(self.root, exc)

    def delete_client(self, client_id):
        try:
            client = database.must_row(self.db, "clients", client_id)
            if not messagebox.askyesno("Клиентті жою", f'«{client["name"]}» жазбасын жоясыз ба?',
                                       parent=self.root):
                return
            with self.db:
                changed = self.db.execute("DELETE FROM clients WHERE id=?", (client_id,)).rowcount
                if changed != 1:
                    raise ValueError("Жазбаны басқа пайдаланушы жойды.")
                reporting.record(self.db, self.user["id"], "client", "Клиент жойылды", client["name"])
            self.show_clients()
            messagebox.showinfo("Клиент", "Жазба жойылды.", parent=self.root)
        except (ValueError, sqlite3.Error) as exc:
            form_error(self.root, exc)

    def show_profile(self):
        self.user = self.db.execute("SELECT * FROM accounts WHERE id=?", (self.user["id"],)).fetchone()
        body = self._page("Профиль", "Жеке профиль")
        panel = tk.Frame(body, bg=WHITE, padx=19, pady=12)
        panel.pack(fill="x")
        self.profile_fields = {}
        for i, (key, title) in enumerate((("name","Аты-жөні"), ("email","Электрондық пошта"),
                                          ("phone","Телефон"), ("role","Рөл"))):
            group = tk.Frame(panel, bg=WHITE)
            group.grid(row=i//2, column=i%2, padx=8, pady=3, sticky="ew")
            panel.columnconfigure(i%2, weight=1)
            value = self.profile_fields[key] = tk.StringVar(value=self.user[key])
            field(group, title, value, choices=accounts.ROLES if key == "role" else None)
        old_group = tk.Frame(panel,bg=WHITE)
        old_group.grid(row=2,column=0,sticky="ew",padx=8,pady=4)
        self.profile_fields["old"] = tk.StringVar()
        field(old_group, "Поштаны өзгерту үшін ағымдағы құпиясөз", self.profile_fields["old"], show="•")
        controls = tk.Frame(body,bg=BACKGROUND)
        controls.pack(fill="x",pady=12)
        button(controls,"Профильді сақтау",self.save_profile,True).pack(side="left")
        button(controls,"Құпиясөзді өзгерту",self.show_change_password).pack(side="left",padx=8)

    def save_profile(self):
        try:
            with self.db:
                accounts.update_profile(self.db, self.user, {k:v.get() for k,v in self.profile_fields.items()})
                reporting.record(self.db, self.user["id"], "account", "Профиль жаңартылды")
        except (ValueError, sqlite3.Error) as exc:
            return form_error(self.root, exc)
        self.show_profile()
        messagebox.showinfo("Профиль", "Өзгерістер сақталды.", parent=self.root)

    def show_change_password(self):
        window, panel = dialog(self.root, "Құпиясөзді өзгерту")
        values = {}
        for key, title in (("old","Қазіргі құпиясөз"), ("password","Жаңа құпиясөз"),
                           ("repeat","Жаңа құпиясөзді қайталау")):
            values[key] = tk.StringVar()
            field(panel, title, values[key], show="•")
        def change():
            try:
                with self.db:
                    accounts.change_password(self.db,self.user,{k:v.get() for k,v in values.items()})
                    reporting.record(self.db,self.user["id"],"account","Құпиясөз өзгертілді")
            except (ValueError, sqlite3.Error) as exc:
                return form_error(window, exc)
            window.destroy()
            self.show_login(self.user["email"], "Құпиясөз өзгертілді. Қайта кіріңіз.")
        button(panel,"Сақтау",change,True).pack(anchor="w",pady=10)

    def show_recovery(self):
        window,panel = dialog(self.root, "Құпиясөзді қалпына келтіру")
        email = tk.StringVar(value=self.auth_fields["email"].get())
        field(panel,"Тіркелген электрондық пошта",email).focus_set()
        code = tk.StringVar()
        password = tk.StringVar()
        repeat = tk.StringVar()
        notice = tk.StringVar()
        def request():
            try:
                with self.db:
                    accounts.request_reset(self.db, {"email":email.get()})
                info = "Мекенжай тіркелген болса, код жіберілді. Код 10 минут жарамды."
                if mail.is_demo():
                    info += " Демо режимдегі хат demo_mail бумасында."
                notice.set(info)
            except (ValueError, sqlite3.Error, OSError) as exc:
                form_error(window, exc)
        button(panel,"Растау кодын сұрау",request).pack(anchor="w",pady=(6,4))
        label(panel,"",10,textvariable=notice,wraplength=385).pack(anchor="w")
        field(panel,"Алты таңбалы код",code)
        field(panel,"Жаңа құпиясөз",password,show="•")
        field(panel,"Құпиясөзді қайталау",repeat,show="•")
        def save():
            try:
                with self.db:
                    accepted = accounts.reset_password(self.db,{"email":email.get(),"code":code.get(),
                                                                "password":password.get(),"repeat":repeat.get()})
                if not accepted:
                    raise ValueError("Код қате немесе оның мерзімі аяқталған.")
            except (ValueError,sqlite3.Error) as exc:
                return form_error(window, exc)
            window.destroy()
            self.show_login(email.get(),"Құпиясөз жаңартылды. Жүйеге кіріңіз.")
        button(panel,"Құпиясөзді сақтау",save,True).pack(anchor="w",pady=10)

    def show_statistics(self):
        body = self._page("Талдау","Статистика және тарифтерді салыстыру")
        stats = analysis.statistics(self.db)
        all_clients = sum(r["total"] for r in stats)
        amount = sum(r["amount"] for r in stats)
        label(body,f"Клиенттер: {all_clients}    •    Шарттардың жалпы сомасы: {money(amount)}",
              12,True).pack(anchor="w",pady=(0,8))
        bars = tk.Frame(body,bg=WHITE,padx=15,pady=10)
        bars.pack(fill="x")
        listed = [r for r in stats if r["total"]][:5]
        label(bars, "Клиенттердің тарифтер бойынша үлесі", 12, True).pack(anchor="w",pady=(0,6))
        for r in listed:
            row = tk.Frame(bars,bg=WHITE)
            row.pack(fill="x",pady=2)
            label(row,r["name"],11,width=16).pack(side="left")
            share = 100*r["total"]/all_clients if all_clients else 0
            ttk.Progressbar(row,maximum=100,value=share).pack(side="left",fill="x",expand=True,padx=8)
            label(row,f'{r["total"]} клиент  ·  {share:.0f}%',10,width=17).pack(side="left")
        if not listed:
            label(bars,"Клиенттер тізімі бос.").pack(anchor="w")
        plans = self._rates()
        names = [r["name"] for r in plans]
        label(body,"Екі тарифті салыстыру",15,True).pack(anchor="w",pady=(14,2))
        if len(plans)<2:
            label(body,"Салыстыру үшін екі тариф қажет.").pack(anchor="w")
            return
        selectors = tk.Frame(body,bg=BACKGROUND)
        selectors.pack(fill="x")
        selected = [tk.StringVar(value=n) for n in names[:2]]
        for i,variable in enumerate(selected):
            sub=tk.Frame(selectors,bg=BACKGROUND)
            sub.pack(side="left",padx=(0,10))
            field(sub, f"{i+1}-тариф",variable,choices=names)
        weights=[]
        for title, default in (("Баға",50),("Мерзім",20),("Жеке сабақ",30)):
            sub=tk.Frame(selectors,bg=BACKGROUND)
            sub.pack(side="left",padx=(0,10))
            val=tk.StringVar(value=str(default));weights.append(val)
            label(sub,title+" салмағы",10,True).pack(anchor="w",pady=(6,3))
            ttk.Spinbox(sub,from_=0,to=100,width=5,textvariable=val).pack(ipady=3)
        self.comparison_message=tk.StringVar()
        def compare():
            try:
                a,b = (v.get() for v in selected)
                if a==b:
                    raise ValueError("Екі түрлі тариф таңдаңыз.")
                try:
                    values=[int(v.get()) for v in weights]
                except ValueError:
                    raise ValueError("Әр салмақты 0–100 аралығындағы бүтін санмен енгізіңіз.")
                result=analysis.compare([r for r in plans if r["name"] in (a,b)],values)
                namescores="  ·  ".join(f'{r["name"]}: {score:.1f}' for r,score in result)
                outcome="Екі тариф тең." if abs(result[0][1]-result[1][1])<1e-8 else "Ұсыныс: "+result[0][0]["name"]+"."
                self.comparison_message.set(namescores+"    "+outcome)
            except ValueError as exc:
                self.comparison_message.set(str(exc))
        button(body,"Салыстыру",compare,True).pack(anchor="w",pady=(10,4))
        label(body,"",12,True,textvariable=self.comparison_message).pack(anchor="w")
        compare()

    def show_history(self):
        body = self._page("Тарих","Әрекеттер мен AI ұсыныстарының тарихы")
        tools=tk.Frame(body,bg=BACKGROUND)
        tools.pack(fill="x",pady=(0,10))
        search=tk.StringVar();kind=tk.StringVar(value="Барлық әрекет")
        label(tools,"Іздеу",10,True).pack(side="left")
        ttk.Entry(tools,textvariable=search,width=32).pack(side="left",padx=8)
        ttk.Combobox(tools,textvariable=kind,values=["Барлық әрекет",*EVENT_NAMES.values()],
                     state="readonly",width=16).pack(side="left")
        tree=ttk.Treeview(body,columns=("date","kind","detail","result"),show="headings",height=7)
        scroll=ttk.Scrollbar(body,orient="vertical",command=tree.yview)
        tree.configure(yscrollcommand=scroll.set)
        for key,title,width in (("date","Уақыты",145),("kind","Әрекет",110),("detail","Сұраныс",230),("result","Нәтиже",280)):
            tree.heading(key,text=title);tree.column(key,width=width,minwidth=70)
        area=tk.Frame(body,bg=BACKGROUND)
        area.pack(side="bottom",fill="x",pady=8)
        selected=tk.StringVar(value="Толық мәлімет алу үшін жазбаны таңдаңыз.")
        label(area,"",11,textvariable=selected,wraplength=800).pack(anchor="w")
        scroll.pack(side="right",fill="y");tree.pack(fill="both",expand=True)
        items={}
        def refresh(*_):
            items.clear()
            tree.delete(*tree.get_children())
            event=next((k for k,v in EVENT_NAMES.items() if v==kind.get()),"")
            for row in reporting.history(self.db,self.user["id"],search.get(),event):
                rid=str(row["id"]);items[rid]=row
                tree.insert("","end",iid=rid,values=(row["created_at"],EVENT_NAMES.get(row["kind"],row["kind"]),
                                                     row["detail"],row["result"].replace("\n"," ")))
            selected.set("Толық мәлімет алу үшін жазбаны таңдаңыз." if items else "Сәйкес жазба табылмады.")
        def display(_event):
            if tree.selection():
                row=items.get(tree.selection()[0])
                if row:selected.set(row["detail"]+"\n"+row["result"])
        tree.bind("<<TreeviewSelect>>",display)
        search.trace_add("write",refresh);kind.trace_add("write",refresh)
        refresh()

    def show_reports(self):
        body=self._page("Есеп","Есепті сақтау және жіберу")
        panel=tk.Frame(body,bg=WHITE,padx=20,pady=15)
        panel.pack(fill="x")
        label(panel,"Клуб көрсеткіштері және өз әрекеттеріңіз",14,True).pack(anchor="w")
        label(panel,"Алдын ала қарау браузерде ашылады. Файлды HTML немесе CSV түрінде сақтауға болады.",
              wraplength=820).pack(anchor="w",pady=(3,9))
        prefs=tk.Frame(panel,bg=WHITE)
        prefs.pack(anchor="w")
        fmt=tk.StringVar(value="HTML")
        field(prefs,"Файл түрі",fmt,choices=["HTML","CSV"])
        self.report_notice=tk.StringVar()
        def preview():
            try:
                filename,content,_=reporting.export_report(self.db,self.user["id"],"html")
                if not hasattr(self,"preview_dir"):
                    self.preview_dir=TemporaryDirectory(prefix="fitsana-preview-")
                path=Path(self.preview_dir.name)/Path(filename).name
                path.write_bytes(content)
                webbrowser.open(path.as_uri())
                self.report_notice.set("Есептің HTML нұсқасы дайын.")
            except (sqlite3.Error,ValueError,OSError) as exc:
                form_error(self.root,exc)
        def export():
            try:
                kind=fmt.get().lower()
                filename,content,_=reporting.export_report(self.db,self.user["id"],kind)
                chosen=filedialog.asksaveasfilename(parent=self.root,initialfile=filename,
                    defaultextension="."+kind,filetypes=[(kind.upper(),"*."+kind)])
                if chosen:
                    path=Path(chosen);path.write_bytes(content)
                    with self.db:
                        reporting.record(self.db,self.user["id"],"report","Есеп файлға сақталды",path.name)
                    self.report_notice.set("Сақталды: "+str(path))
            except (OSError,ValueError,sqlite3.Error) as exc:
                form_error(self.root,exc)
        actions=tk.Frame(panel,bg=WHITE);actions.pack(anchor="w",pady=7)
        button(actions,"Алдын ала қарау",preview).pack(side="left")
        button(actions,"Файлға сақтау",export,True).pack(side="left",padx=8)
        self.recipient=tk.StringVar()
        field(panel,"Алушының электрондық поштасы",self.recipient)
        mode="Демо режим. Хат пен тіркеме demo_mail бумасына сақталады." if mail.is_demo() else "SMTP режимі. Есеп көрсетілген пошта мекенжайына жіберіледі."
        label(panel,mode,10,color=MUTED).pack(anchor="w",pady=(5,1))
        def send():
            try:
                with self.db:
                    msg=reporting.email_report(self.db,self.user["id"],self.recipient.get(),fmt.get().lower())
                self.report_notice.set(msg)
            except (ValueError,OSError,sqlite3.Error) as exc:
                self.report_notice.set(str(exc))
        button(panel,"Есепті жіберу",send,True).pack(anchor="w",pady=(8,4))
        label(panel,"",11,True,textvariable=self.report_notice,wraplength=795).pack(anchor="w",pady=4)
