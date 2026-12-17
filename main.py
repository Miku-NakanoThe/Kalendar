"""
КАЛЕНДАРЬ В СТИЛЕ ColorOS 17 (стекло, градиенты, плавные анимации) — ПК и Android.

ЗАПУСК НА ПК
  1. Установите Python 3.10+ (python.org)
  2. pip install -U flet
  3. python main.py

APK ДЛЯ ANDROID — ОДНОЙ КОМАНДОЙ
  python main.py build
  Скрипт сам создаст папку сборки, запустит flet build apk и положит готовый
  ColorOS_Calendar.apk рядом с main.py. Первый раз 10–30 минут, нужен интернет
  и ~6 ГБ места, а также Git (git-scm.com/download/win; подойдёт и Git из
  Visual Studio — скрипт найдёт его сам; после установки перезапустите
  PyCharm/терминал). На Windows включите «Режим разработчика» (Параметры → Для
  разработчиков). Потом перекиньте APK на телефон и установите.
  Ошибка «Connection closed» / storage.googleapis.com — нет доступа к серверам
  Google: включите VPN на весь ПК (не только в браузере) и запустите снова.
  Предупреждение про Visual Studio игнорируйте — для APK он не нужен.
  Полный лог сборки сохраняется в build_log.txt рядом с main.py.
  Быстрый тест на телефоне без сборки: flet run --android main.py
  (приложение Flet на телефоне, ПК и телефон в одной Wi-Fi сети).

ИНТЕРФЕЙС
  - Боковая панель: «+» — новое событие, «сегодня», шестерёнка — настройки
    (тема, цвет акцента, своё фото).
  - Свайп или стрелки — месяц. Снизу временная шкала дня: нажмите на
    свободный час, чтобы добавить событие.
  - Данные хранятся в coloros_glass.json.
"""
import calendar
import glob
import json
import os
import shutil
import subprocess
import sys
import time
import urllib.error
import urllib.request
from datetime import date, datetime

import flet as ft

# (название, 4 цвета градиента, акцент)
THEMES = [
    ("Чёрная", ["#000000"] * 4, "#4C8DFF"),
    ("ColorOS 17", ["#0A1060", "#2F2FD8", "#8B4DF5", "#FF7A1A"], "#FFB23E"),
    ("Рассвет", ["#1A1060", "#6A3DE8", "#E0558F", "#FF9A3C"], "#FFC857"),
    ("Аврора", ["#021B2B", "#0B6E6E", "#2DBE8E", "#7B5CF5"], "#7CFFCB"),
    ("Океан", ["#031B34", "#0B4F8A", "#1596C9", "#2DD4D0"], "#4FD1FF"),
    ("Лаванда", ["#1B1240", "#4B3A9E", "#9B7BE8", "#E3A8F0"], "#E7C6FF"),
    ("Сакура", ["#2A0E24", "#7A2A5E", "#D9588F", "#FFA3A3"], "#FFB3C7"),
    ("Лес", ["#06201A", "#0E4D3C", "#1E8A62", "#7ED957"], "#5BE3A0"),
    ("Закат", ["#2A0E1A", "#7A2538", "#D9503A", "#FFB04A"], "#FFB86B"),
    ("Лава", ["#1A0508", "#6B0F1A", "#D12F1F", "#FF8A1F"], "#FFC24A"),
    ("Мята", ["#052024", "#0F5560", "#3FB8A8", "#B7F0D0"], "#9DF5D0"),
    ("Полночь", ["#05050F", "#0E1038", "#1B1F6B", "#3A2A8F"], "#8FA0FF"),
    ("Графит", ["#0B0D12", "#161B26", "#222B3D", "#10131A"], "#2AD181"),
]
TXT, DIM, OFF, DARK, CLEAR = "#FFFFFF", "#8CFFFFFF", "#40FFFFFF", "#000000", "#00FFFFFF"
ACCENTS = ["#FFFFFF", "#4C8DFF", "#2AD181", "#FFB23E", "#FF5D5D", "#BF5AF2", "#FF8FB1", "#4FD1FF"]
MONTHS = "Январь Февраль Март Апрель Май Июнь Июль Август Сентябрь Октябрь Ноябрь Декабрь".split()
GEN = "января февраля марта апреля мая июня июля августа сентября октября ноября декабря".split()
WD = "Пн Вт Ср Чт Пт Сб Вс".split()
WDF = "Понедельник Вторник Среда Четверг Пятница Суббота Воскресенье".split()
DIR = os.getenv("FLET_APP_STORAGE_DATA") or os.path.expanduser("~")
FILE = os.path.join(DIR, "coloros_glass.json")
C = ft.Alignment(0, 0)
COVER = (getattr(ft, "BoxFit", None) or ft.ImageFit).COVER


def anim(ms=300, curve=ft.AnimationCurve.EASE_OUT):
    return ft.Animation(ms, curve)


def pad(l, t, r, b):
    return ft.Padding(left=l, top=t, right=r, bottom=b)


def border(w, c):
    s = ft.BorderSide(w, c)
    return ft.Border(s, s, s, s)


def load():
    base = {"ev": {}, "th": 0, "a": "", "photo": ""}
    try:
        with open(FILE, encoding="utf-8") as f:
            return {**base, **json.load(f)}
    except Exception:
        return base


def save(st):
    try:
        with open(FILE, "w", encoding="utf-8") as f:
            json.dump({k: st[k] for k in ("ev", "th", "a", "photo")}, f, ensure_ascii=False)
    except Exception:
        pass


def norm(s):  # "9.5" -> "09:05"; "" — весь день; None — ошибка
    s = s.strip().replace(".", ":")
    if not s:
        return ""
    try:
        h, _, m = s.partition(":")
        h, m = int(h), int(m or 0)
    except ValueError:
        return None
    return f"{h:02}:{m:02}" if 0 <= h < 24 and 0 <= m < 60 else None


def find_git():  # обычный Git или Git, встроенный в Visual Studio
    g = shutil.which("git")
    if g:
        return g
    pf = [os.environ.get("ProgramFiles", r"C:\Program Files"),
          os.environ.get("ProgramFiles(x86)", r"C:\Program Files (x86)")]
    pats = [os.path.join(p, r"Git\cmd\git.exe") for p in pf]
    pats.append(os.path.join(os.environ.get("LOCALAPPDATA", ""), r"Programs\Git\cmd\git.exe"))
    pats += [os.path.join(p, r"Microsoft Visual Studio\*\*\Common7\IDE\CommonExtensions\Microsoft"
                             r"\TeamFoundation\Team Explorer\Git\cmd\git.exe") for p in pf]
    for pat in pats:
        hits = glob.glob(pat)
        if hits:
            return hits[0]


def build_apk():
    try:
        sys.stdout.reconfigure(errors="replace")
    except Exception:
        pass
    here = os.path.dirname(os.path.abspath(__file__))
    work = os.path.join(here, "coloros_calendar_build")
    os.makedirs(work, exist_ok=True)
    shutil.copyfile(os.path.abspath(__file__), os.path.join(work, "main.py"))
    with open(os.path.join(work, "requirements.txt"), "w") as f:
        f.write("flet\n")
    exe = shutil.which("flet")
    if not exe:
        sys.exit("Сначала выполните: pip install -U flet (и откройте новый терминал)")
    git = find_git()
    if not git:
        sys.exit("Git не найден ни в системе, ни в Visual Studio (он нужен Flutter). Установите: "
                 "https://git-scm.com/download/win (всё по умолчанию), затем ПОЛНОСТЬЮ закройте "
                 "и снова откройте PyCharm/терминал.")
    env = {**os.environ, "PYTHONUTF8": "1", "PYTHONIOENCODING": "utf-8"}
    env["PATH"] = os.path.dirname(git) + os.pathsep + env.get("PATH", "")
    home = os.path.expanduser("~")
    if os.name == "nt" and (not home.isascii() or " " in home):
        base = "C:\\flet_build"  # Flutter/Gradle ломаются на путях с кириллицей и пробелами
        os.makedirs(base, exist_ok=True)
        env.update(USERPROFILE=base, HOME=base, PUB_CACHE=base + "\\pub", GRADLE_USER_HOME=base + "\\gradle")
        print("! В пути пользователя есть кириллица/пробел: собираю в", base)
    try:  # серверы Google (в РФ часто недоступны)
        urllib.request.urlopen("https://storage.googleapis.com", timeout=8)
    except urllib.error.HTTPError:
        pass  # сервер ответил — доступ есть
    except Exception:
        print("! storage.googleapis.com недоступен: включаю зеркала Flutter.\n"
              "! Для Gradle и Android SDK всё равно лучше включить VPN на весь ПК.")
        env["PUB_HOSTED_URL"] = "https://pub.flutter-io.cn"
        env["FLUTTER_STORAGE_BASE_URL"] = "https://storage.flutter-io.cn"
    print("Сборка APK: первый раз 10-30 минут, нужен интернет и ~6 ГБ места...")
    log = os.path.join(here, "build_log.txt")
    with open(log, "w", encoding="utf-8") as lf:
        p = subprocess.Popen([exe, "build", "apk"], cwd=work, env=env, stdin=subprocess.PIPE,
                             stdout=subprocess.PIPE, stderr=subprocess.STDOUT,
                             text=True, encoding="utf-8", errors="replace")
        p.stdin.write("y\n" * 20)
        p.stdin.close()
        for line in p.stdout:
            print(line, end="")
            lf.write(line)
        p.wait()
    apks = glob.glob(os.path.join(work, "build", "**", "*.apk"), recursive=True)
    if p.returncode or not apks:
        sys.exit("\nСборка не удалась. Visual Studio в списке — не причина. Если выше ошибки сети/Google "
                 "(Connection closed) — включите VPN на весь ПК и повторите.\nПолный лог: " + log)
    out = os.path.join(here, "ColorOS_Calendar.apk")
    shutil.copyfile(apks[0], out)
    print("Готово:", out)


def main(page: ft.Page):
    page.title = "Календарь"
    page.theme_mode = ft.ThemeMode.DARK
    page.bgcolor = "#000000"
    page.padding = 0
    try:
        page.window.width, page.window.height = 400, 820
    except Exception:
        pass

    today = date.today()
    st = {**load(), "y": today.year, "m": today.month, "sel": today}
    ref = {"paint": lambda: None}
    cells = {}
    acc = lambda: st["a"] or THEMES[st["th"]][2]
    title = ft.Text(size=26, weight=ft.FontWeight.W_300, color=TXT)
    sub = ft.Text(size=13, color=DIM)
    adate = ft.Text(size=15, color=TXT)
    grid = ft.Column(spacing=0, tight=True)
    agenda = ft.Column(expand=True, spacing=0, scroll=ft.ScrollMode.AUTO)
    gridbox = ft.Container(grid, animate_opacity=anim(180))
    agbox = ft.Container(agenda, expand=True, animate_opacity=anim(150))
    bg = ft.Container(expand=True, animate=anim(500))
    photo = ft.Container(expand=True, visible=False)

    def show(dlg):
        page.show_dialog(dlg) if hasattr(page, "show_dialog") else page.open(dlg)

    def hide(dlg):
        page.pop_dialog() if hasattr(page, "pop_dialog") else page.close(dlg)

    def swap(box, fn):
        box.opacity = 0
        page.update()
        time.sleep(0.1)
        fn()
        box.opacity = 1
        page.update()

    # ---------- календарь ----------
    def style(d):
        circle, txt, dot = cells[d]
        cur, is_t, is_s = d.month == st["m"], d == today, d == st["sel"]
        txt.color = DARK if is_t else acc() if is_s else TXT if cur and d.weekday() < 5 else DIM if cur else OFF
        circle.bgcolor = acc() if is_t else CLEAR
        circle.border = border(1, acc() if is_s else CLEAR)
        dot.bgcolor = acc() if st["ev"].get(d.isoformat()) else CLEAR

    def cell(d):
        txt = ft.Text(str(d.day), size=14)
        circle = ft.Container(txt, width=32, height=32, border_radius=16, alignment=C, animate=anim(200))
        dot = ft.Container(width=4, height=4, border_radius=2)
        cells[d] = (circle, txt, dot)
        style(d)
        return ft.Container(
            ft.Column([circle, dot], spacing=2, horizontal_alignment=ft.CrossAxisAlignment.CENTER),
            expand=True, height=42, alignment=C, on_click=lambda e: pick(d))

    def fill_month():
        title.value, sub.value = MONTHS[st["m"] - 1], str(st["y"])
        cells.clear()
        grid.controls = [ft.Row([cell(d) for d in w], spacing=0)
                         for w in calendar.Calendar(0).monthdatescalendar(st["y"], st["m"])]

    # ---------- временная шкала ----------
    def item(i, x):
        return ft.Container(ft.Row([
            ft.Container(width=3, height=32, border_radius=2, bgcolor=x["c"]),
            ft.Column([ft.Text(x["t"], color=TXT, size=14),
                       ft.Text(x["time"] or "Весь день", color=DIM, size=11)], spacing=0, expand=True),
            ft.IconButton(icon=ft.Icons.CLOSE, icon_color=DIM, icon_size=16, on_click=lambda e: remove(i)),
        ]), bgcolor="#14FFFFFF", border_radius=10, padding=pad(8, 4, 0, 4))

    def row(label, items, h=None, now=False):
        line = ft.BorderSide(2 if now else 1, acc() if now else "#26FFFFFF")
        return ft.Row([
            ft.Text(label, size=11, width=38, color=acc() if now else DIM),
            ft.Container(ft.Column([item(i, x) for i, x in items], spacing=6, tight=True),
                         expand=True, height=None if items else 40, border=ft.Border(left=line),
                         padding=pad(10, 0, 0, 8),
                         on_click=None if items else lambda e: add_event(h)),
        ], spacing=6, vertical_alignment=ft.CrossAxisAlignment.START)

    def fill_agenda():
        d = st["sel"]
        adate.value = f"{d.day} {GEN[d.month - 1]}, {WDF[d.weekday()].lower()}"
        hours = {}
        for i, x in enumerate(st["ev"].get(d.isoformat(), [])):
            t = norm(x["time"])
            hours.setdefault(int(t[:2]) if t else -1, []).append((i, x))
        now = datetime.now()
        cur = now.hour if d == date.today() else None
        marks = [h for h in hours if h >= 0] + ([] if cur is None else [cur])
        agenda.controls = [row("Весь\nдень", hours[-1])] if -1 in hours else []
        for h in range(min([8, *marks]), max([21, *marks]) + 1):
            label = now.strftime("%H:%M") if h == cur else f"{h:02}:00"
            agenda.controls.append(row(label, hours.get(h, []), h, h == cur))

    def render():
        fill_month()
        fill_agenda()
        page.update()

    def shift(n):
        m = st["m"] + n
        st["y"] += (m - 1) // 12
        st["m"] = (m - 1) % 12 + 1
        swap(gridbox, fill_month)

    def pick(d):
        old, st["sel"] = st["sel"], d
        if (d.year, d.month) == (st["y"], st["m"]):
            if old in cells:
                style(old)
            style(d)
        else:
            st["y"], st["m"] = d.year, d.month
            swap(gridbox, fill_month)
        swap(agbox, fill_agenda)

    def swipe(e):
        v = getattr(e, "primary_velocity", 0) or 0
        if abs(v) > 300:
            shift(1 if v < 0 else -1)

    def changed():
        save(st)
        if st["sel"] in cells:
            style(st["sel"])
        swap(agbox, fill_agenda)

    def remove(i):
        k = st["sel"].isoformat()
        st["ev"][k].pop(i)
        if not st["ev"][k]:
            del st["ev"][k]
        changed()

    def dialog(ttl, body, actions):
        shape = ft.RoundedRectangleBorder(radius=20, side=ft.BorderSide(1, "#33FFFFFF"))
        return ft.AlertDialog(bgcolor="#000000", shape=shape, title=ft.Text(ttl, size=20),
                              content=ft.Column(body, tight=True, spacing=14, scroll=ft.ScrollMode.AUTO),
                              actions=actions)

    def dot_button(color, on, click, size=34, **kw):
        return ft.Container(width=size, height=size, border_radius=size / 2, bgcolor=color,
                            border=border(3 if on else 1, "#FFFFFF" if on else "#40FFFFFF"),
                            on_click=click, **kw)

    def add_event(h=None):
        chosen = {"c": acc()}
        kw = dict(border_radius=12, border_color="#33FFFFFF", focused_border_color=acc())
        name = ft.TextField(label="Название", autofocus=True, **kw)
        tm = ft.TextField(label="Время (пусто — весь день)",
                          value="09:00" if h is None else f"{h:02}:00", **kw)
        pal = ft.Row(spacing=10, wrap=True)

        def paint():
            pal.controls = [dot_button(c, c == chosen["c"], lambda e, c=c: (chosen.update(c=c), paint()), 26)
                            for c in ACCENTS]
            page.update()

        def ok(e):
            t, when = name.value.strip(), norm(tm.value or "")
            name.error_text = None if t else "Введите название"
            tm.error_text = "Формат ЧЧ:ММ" if when is None else None
            if not t or when is None:
                page.update()
                return
            day = st["ev"].setdefault(st["sel"].isoformat(), [])
            day.append({"t": t, "time": when, "c": chosen["c"]})
            day.sort(key=lambda x: x["time"])
            hide(dlg)
            changed()

        b = ft.ButtonStyle(color=acc())
        dlg = dialog("Новое событие", [name, tm, pal],
                     [ft.TextButton("Отмена", style=b, on_click=lambda e: hide(dlg)),
                      ft.TextButton("Сохранить", style=b, on_click=ok)])
        paint()
        show(dlg)

    # ---------- фон и настройки ----------
    def apply():
        cols = THEMES[st["th"]][1]
        has = bool(st["photo"]) and os.path.exists(st["photo"])
        photo.visible = has
        if has:
            photo.content = ft.Stack([ft.Image(src=st["photo"], fit=COVER, expand=True),
                                      ft.Container(bgcolor="#99000000", expand=True)], expand=True)
        bg.gradient = ft.LinearGradient(begin=ft.Alignment(-1, -1), end=ft.Alignment(1, 1), colors=cols)
        plus.bgcolor = acc()
        render()

    def set_photo(p):
        if not p:
            return
        try:
            dst = os.path.join(DIR, f"bg_{int(time.time())}{os.path.splitext(p)[1]}")
            shutil.copyfile(p, dst)
            p = dst
        except Exception:
            pass
        st["photo"] = p
        save(st)
        apply()
        ref["paint"]()

    async def pick_new():  # Flet 1.x
        fp = ft.FilePicker()
        page.services.append(fp)
        page.update()
        files = await fp.pick_files(file_type=ft.FilePickerFileType.IMAGE)
        if files:
            set_photo(files[0].path)

    def pick_photo(e):
        if hasattr(page, "services"):
            page.run_task(pick_new)
        else:  # Flet 0.2x
            fp = ft.FilePicker(on_result=lambda r: r.files and set_photo(r.files[0].path))
            page.overlay.append(fp)
            page.update()
            fp.pick_files(file_type=ft.FilePickerFileType.IMAGE)

    def settings(e):
        themes = ft.Row(spacing=10, run_spacing=10, wrap=True)
        colors = ft.Row(spacing=10, run_spacing=10, wrap=True)

        def paint():
            themes.controls = [
                dot_button(None, i == st["th"] and not st["photo"], lambda e, i=i: choose(i),
                           tooltip=n, gradient=ft.LinearGradient(colors=cols[1:]))
                for i, (n, cols, _) in enumerate(THEMES)]
            colors.controls = [dot_button(c, c == acc(), lambda e, c=c: recolor(c)) for c in ACCENTS]
            page.update()

        def choose(i):
            st.update(th=i, a="", photo="")
            refresh()

        def recolor(c):
            st["a"] = c
            refresh()

        def refresh():
            save(st)
            apply()
            paint()

        def clear_photo(e):
            st["photo"] = ""
            refresh()

        ref["paint"] = paint
        b = ft.ButtonStyle(color=acc())
        dlg = dialog("Настройки", [
            ft.Text("Тема (первая — чёрная)", color=DIM), themes,
            ft.Text("Цвет акцента", color=DIM), colors,
            ft.Text("Своё фото", color=DIM),
            ft.Row([ft.TextButton("Выбрать", icon=ft.Icons.IMAGE, style=b, on_click=pick_photo),
                    ft.TextButton("Убрать", style=b, on_click=clear_photo)], wrap=True),
        ], [ft.TextButton("Готово", style=b, on_click=lambda e: hide(dlg))])
        paint()
        show(dlg)

    # ---------- интерфейс ----------
    def ib(icon, f, tip):
        return ft.IconButton(icon=icon, icon_color=DIM, icon_size=22, tooltip=tip, on_click=f)

    plus = ft.Container(ft.Icon(ft.Icons.ADD, color=DARK, size=22), width=38, height=38,
                        border_radius=19, alignment=C, on_click=lambda e: add_event())
    rail = ft.Container(ft.Column([
        plus, ib(ft.Icons.TODAY, lambda e: pick(today), "Сегодня"),
        ft.Container(expand=True),
        ib(ft.Icons.SETTINGS_OUTLINED, settings, "Настройки"),
    ], horizontal_alignment=ft.CrossAxisAlignment.CENTER, spacing=12),
        width=52, padding=pad(0, 16, 0, 12), border=ft.Border(right=ft.BorderSide(1, "#1FFFFFFF")))
    head = ft.Row([
        ft.Column([title, sub], spacing=0, expand=True),
        ib(ft.Icons.CHEVRON_LEFT, lambda e: shift(-1), "Назад"),
        ib(ft.Icons.CHEVRON_RIGHT, lambda e: shift(1), "Вперёд"),
    ])
    wdays = ft.Row([ft.Container(ft.Text(w, size=11, color=DIM), expand=True, alignment=C)
                    for w in WD], spacing=0)
    body = ft.Container(ft.Column([
        head, wdays, ft.GestureDetector(content=gridbox, on_horizontal_drag_end=swipe),
        ft.Divider(height=17, color="#1FFFFFFF"), adate, agbox,
    ], spacing=6, expand=True), expand=True, padding=pad(10, 10, 10, 0))

    page.add(ft.Stack([bg, photo, ft.SafeArea(ft.Row(
        [rail, body], spacing=0, expand=True, vertical_alignment=ft.CrossAxisAlignment.STRETCH),
        expand=True)], expand=True))
    apply()


if __name__ == "__main__":
    if len(sys.argv) > 1 and sys.argv[1] == "build":
        build_apk()
    else:
        (ft.run if hasattr(ft, "run") else ft.app)(main)
