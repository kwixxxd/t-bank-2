"""
╔══════════════════════════════════════════════════════════╗
║                     T-БИБЛИОТЕКА                         ║
║          Консольный менеджер личной библиотеки           ║
╚══════════════════════════════════════════════════════════╝

Запуск:  python main.py
Тесты:   python -m unittest main -v
Данные:  books.json  (создаётся автоматически рядом со скриптом)
"""

from __future__ import annotations

import json
import os
import sys
import uuid
import unittest
import tempfile
from dataclasses import asdict, dataclass, field
from datetime import datetime
from typing import Callable, Iterable, Literal, Optional, TypeVar

T = TypeVar("T")


#  СЛОЙ 1 — МОДЕЛЬ И ХРАНИЛИЩЕ

@dataclass
class Book:
    title: str
    author: str
    genre: str
    year: int
    description: str
    book_id: str      = field(default_factory=lambda: uuid.uuid4().hex[:8])
    is_read: bool     = False
    is_favorite: bool = False
    added_at: str     = field(default_factory=lambda: datetime.now().isoformat(timespec="seconds"))

    def short_label(self) -> str:
        return f"«{self.title}» — {self.author} ({self.year})"

    def status_icons(self) -> str:
        return f"{'★' if self.is_favorite else '☆'} {'✓' if self.is_read else '○'}"

    def to_dict(self) -> dict:
        return asdict(self)

    @classmethod
    def from_dict(cls, data: dict) -> "Book":
        allowed = set(cls.__dataclass_fields__)
        return cls(**{k: v for k, v in data.items() if k in allowed})


SortKey = Literal["title", "author", "year"]


class Library:
    """Коллекция книг с автосохранением в JSON."""

    def __init__(self, filepath: str = "books.json") -> None:
        self._filepath = filepath
        self._books: dict[str, Book] = {}
        self._load()

    # CRUD

    def add(self, book: Book) -> Book:
        self._books[book.book_id] = book
        self._save()
        return book

    def remove(self, book_id: str) -> Optional[Book]:
        book = self._books.pop(book_id, None)
        if book:
            self._save()
        return book

    def get(self, book_id: str) -> Optional[Book]:
        return self._books.get(book_id)

    def all(self) -> list[Book]:
        return list(self._books.values())

    def __len__(self) -> int:
        return len(self._books)

    # изменение атрибутов

    def set_read(self, book_id: str, value: bool) -> bool:
        if book := self._books.get(book_id):
            book.is_read = value
            self._save()
            return True
        return False

    def set_favorite(self, book_id: str, value: bool) -> bool:
        if book := self._books.get(book_id):
            book.is_favorite = value
            self._save()
            return True
        return False

    # фильтрация / поиск / сортировка

    def filter(
        self,
        *,
        genre: Optional[str]                        = None,
        is_read: Optional[bool]                     = None,
        is_favorite: Optional[bool]                 = None,
        predicate: Optional[Callable[[Book], bool]] = None,
    ) -> list[Book]:
        result = self.all()
        if genre       is not None: result = [b for b in result if b.genre.lower() == genre.lower()]
        if is_read     is not None: result = [b for b in result if b.is_read     == is_read]
        if is_favorite is not None: result = [b for b in result if b.is_favorite == is_favorite]
        if predicate   is not None: result = [b for b in result if predicate(b)]
        return result

    def search(self, query: str) -> list[Book]:
        q = query.lower()
        return self.filter(predicate=lambda b: (
            q in b.title.lower() or q in b.author.lower() or q in b.description.lower()
        ))

    def sorted(self, key: SortKey = "title", reverse: bool = False) -> list[Book]:
        return sorted(self.all(), key=lambda b: getattr(b, key), reverse=reverse)

    def unique_genres(self) -> list[str]:
        return sorted({b.genre for b in self._books.values()})

    # персистентность

    def _save(self) -> None:
        tmp = self._filepath + ".tmp"
        with open(tmp, "w", encoding="utf-8") as fh:
            json.dump([b.to_dict() for b in self._books.values()], fh,
                      ensure_ascii=False, indent=2)
        os.replace(tmp, self._filepath)   # атомарная замена файла

    def _load(self) -> None:
        if not os.path.exists(self._filepath):
            return
        try:
            with open(self._filepath, encoding="utf-8") as fh:
                for item in json.load(fh):
                    book = Book.from_dict(item)
                    self._books[book.book_id] = book
        except (json.JSONDecodeError, KeyError, TypeError) as exc:
            print(f"[предупреждение] Не удалось загрузить данные: {exc}")


#  СЛОЙ 2 — УТИЛИТЫ ТЕРМИНАЛЬНОГО ИНТЕРФЕЙСА

_USE_COLOR = sys.stdout.isatty() or os.environ.get("FORCE_COLOR")

def _c(code: str) -> str:
    return f"\033[{code}m" if _USE_COLOR else ""

class C:
    RESET   = _c("0");  BOLD    = _c("1");  DIM     = _c("2")
    RED     = _c("31"); GREEN   = _c("32"); YELLOW  = _c("33")
    BLUE    = _c("34"); MAGENTA = _c("35"); CYAN    = _c("36")

def bold(s):   return f"{C.BOLD}{s}{C.RESET}"
def dim(s):    return f"{C.DIM}{s}{C.RESET}"
def ok(s):     return f"{C.GREEN}{s}{C.RESET}"
def warn(s):   return f"{C.YELLOW}{s}{C.RESET}"
def accent(s): return f"{C.CYAN}{s}{C.RESET}"
def hi(s):     return f"{C.MAGENTA}{s}{C.RESET}"

WIDTH = 62

def rule(char="─"):    return C.DIM + char * WIDTH + C.RESET
def blank():           print()

def header(title: str) -> None:
    print()
    print(rule("═"))
    print(" " * ((WIDTH - len(title)) // 2) + bold(accent(title)))
    print(rule("═"))

def section(title: str) -> None:
    print()
    print(f"{C.CYAN}┌─ {bold(title)} {C.DIM}{'─' * (WIDTH - len(title) - 4)}{C.RESET}")


def prompt(label: str, default: str = "", required: bool = True) -> str:
    hint = f" [{dim(default)}]" if default else ""
    while True:
        try:
            value = input(f"  {C.CYAN}▸{C.RESET} {label}{hint}: ").strip()
        except (EOFError, KeyboardInterrupt):
            print(); raise
        if value:         return value
        if default:       return default
        if not required:  return ""
        print(warn("  Поле обязательно для заполнения."))


def prompt_int(label: str, min_val: int = 0, max_val: int = 9999,
               default: Optional[int] = None) -> int:
    while True:
        raw = prompt(label, default=str(default) if default is not None else "")
        try:
            val = int(raw)
            if min_val <= val <= max_val:
                return val
        except ValueError:
            pass
        print(warn(f"  Введите целое число от {min_val} до {max_val}."))


def confirm(label: str, default: bool = False) -> bool:
    hint = "[Д/н]" if default else "[д/Н]"
    raw  = input(f"  {C.CYAN}▸{C.RESET} {label} {dim(hint)}: ").strip().lower()
    if raw == "":   return default
    return raw in ("д", "y", "yes", "да")


def menu(items: list[tuple[str, str]], title: str = "Меню") -> str:
    section(title)
    for key, desc in items:
        print(f"    {accent(key):>6}  {desc}")
    blank()
    keys = {k.lower() for k, _ in items}
    while True:
        raw = input(f"  {C.CYAN}▸{C.RESET} Выбор: ").strip().lower()
        if raw in keys:
            return raw
        print(warn("  Неверный выбор."))


def choose_from_list(
    items: Iterable[T],
    label_fn: Callable[[T], str],
    title: str     = "Выберите пункт",
    page_size: int = 12,
) -> Optional[T]:
    items   = list(items)
    if not items:
        print(warn("  Список пуст.")); return None
    total, page = len(items), 0
    pages = (total - 1) // page_size + 1
    while True:
        section(f"{title}  [{page + 1}/{pages}]")
        start = page * page_size
        for i, item in enumerate(items[start:start + page_size], start=1):
            print(f"  {dim(str(start + i).rjust(3))}. {label_fn(item)}")
        blank()
        nav_parts = []
        if page > 0:          nav_parts.append(f"{accent('←')} {dim('назад')}")
        if page < pages - 1:  nav_parts.append(f"{accent('→')} {dim('вперёд')}")
        nav_parts.append(f"{accent('0')} {dim('отмена')}")
        print("  " + "  ".join(nav_parts))
        raw = input(f"  {C.CYAN}▸{C.RESET} Номер или навигация: ").strip().lower()
        if raw in ("0", "q"):                     return None
        if raw in ("←", "<", "p") and page > 0:  page -= 1; continue
        if raw in ("→", ">", "n") and page < pages - 1: page += 1; continue
        try:
            idx = int(raw) - 1
            if 0 <= idx < total:
                return items[idx]
        except ValueError:
            pass
        print(warn("  Неверный ввод."))


def book_card(book: Book, *, compact: bool = False) -> None:
    fav_line  = hi("★ В избранном")  if book.is_favorite else dim("☆ Не в избранном")
    read_line = ok("✓ Прочитана")    if book.is_read     else warn("○ Не прочитана")
    if compact:
        print(f"  {bold(book.title)}")
        print(f"  {dim(book.author)}  •  {dim(str(book.year))}  •  {dim(book.genre)}")
        print(f"  {read_line}   {fav_line}")
        return
    print(); print(rule())
    print(f"  {bold(book.title)}")
    print(f"  {dim('Автор:')} {book.author}")
    print(f"  {dim('Жанр:')}  {book.genre}   {dim('Год:')} {book.year}")
    print(f"  {dim('ID:')}    {accent(book.book_id)}")
    print(f"  {read_line}   {fav_line}")
    if book.description:
        words, line, lines = book.description.split(), [], []
        for w in words:
            if sum(len(x) + 1 for x in line) + len(w) > WIDTH - 4:
                lines.append(" ".join(line)); line = [w]
            else:
                line.append(w)
        if line: lines.append(" ".join(line))
        print(f"  {dim('Описание:')}")
        for ln in lines: print(f"    {ln}")
    print(rule())


def books_table(books: list[Book], numbered: bool = True) -> None:
    if not books:
        print(dim("  — Список пуст —")); return
    for i, b in enumerate(books, 1):
        prefix = f"{dim(str(i).rjust(3))}.  " if numbered else "  "
        print(f"{prefix}{b.status_icons()}  {bold(b.title[:28].ljust(28))} "
              f"{b.author[:20].ljust(20)} {dim(str(b.year))}  {dim(b.genre)}")


#  СЛОЙ 3 — ОБРАБОТЧИКИ МЕНЮ

DATA_FILE = "books.json"

def _pick_book(lib: Library, title: str = "Выберите книгу") -> Optional[Book]:
    books = lib.all()
    if not books:
        print(warn("  Библиотека пуста.")); return None
    return choose_from_list(
        books,
        label_fn=lambda b: f"{b.status_icons()}  {bold(b.title[:30])}  {dim(b.author)}",
        title=title,
    )


def action_add(lib: Library) -> None:
    header("Добавить книгу")
    title  = prompt("Название")
    author = prompt("Автор")
    genre  = prompt("Жанр")
    year   = prompt_int("Год издания", min_val=0, max_val=2100, default=2024)
    desc   = prompt("Краткое описание (необязательно)", required=False)
    book   = lib.add(Book(title=title, author=author, genre=genre,
                          year=year, description=desc))
    blank()
    print(ok(f"  ✓ Книга добавлена. ID: {accent(book.book_id)}"))
    book_card(book, compact=True)


def action_view(lib: Library) -> None:
    header("Просмотр библиотеки")
    if not lib.all():
        print(dim("  Библиотека пуста. Добавьте первую книгу!")); return

    section("Фильтры")
    genres = lib.unique_genres()
    genre_filt = prompt(f"Жанр [{', '.join(genres) or '—'}] (пусто = все)", required=False)
    print(f"  {accent('1')} Все  {accent('2')} Не прочитанные  {accent('3')} Прочитанные")
    s = input(f"  {C.CYAN}▸{C.RESET} Статус [1]: ").strip() or "1"
    is_read_flt = {"1": None, "2": False, "3": True}.get(s, None)

    books = lib.filter(genre=genre_filt or None, is_read=is_read_flt)
    if not books:
        print(warn("  По заданным фильтрам книг не найдено.")); return

    section("Сортировка")
    for k, v in [("1","По названию"),("2","По автору"),("3","По году ↑"),("4","По году ↓")]:
        print(f"  {accent(k)}  {v}")
    sc = input(f"  {C.CYAN}▸{C.RESET} Выбор [1]: ").strip() or "1"
    sort_key, rev = {"1":("title",False),"2":("author",False),
                     "3":("year",False),"4":("year",True)}.get(sc, ("title",False))
    books.sort(key=lambda b: getattr(b, sort_key), reverse=rev)

    section(f"Результат: {len(books)} кн.")
    books_table(books)
    blank()
    print(dim("  ★ = избранное   ✓ = прочитана   ○ = не прочитана"))


def action_search(lib: Library) -> None:
    header("Поиск")
    query = prompt("Ключевое слово")
    found = lib.search(query)
    section(f"Найдено: {len(found)}")
    books_table(found) if found else print(warn("  Ничего не найдено."))


def action_toggle_favorite(lib: Library) -> None:
    header("Избранное")
    if book := _pick_book(lib, "Изменить избранное"):
        new_val = not book.is_favorite
        lib.set_favorite(book.book_id, new_val)
        msg = hi("★ Добавлено в избранное") if new_val else dim("☆ Убрано из избранного")
        print(f"\n  {msg}: {bold(book.title)}")


def action_toggle_read(lib: Library) -> None:
    header("Статус прочтения")
    if book := _pick_book(lib):
        new_val = not book.is_read
        lib.set_read(book.book_id, new_val)
        msg = ok("✓ Прочитана") if new_val else warn("○ Не прочитана")
        print(f"\n  {msg}: {bold(book.title)}")


def action_favorites(lib: Library) -> None:
    header("Избранные книги")
    fav = lib.filter(is_favorite=True)
    (books_table(sorted(fav, key=lambda b: b.title))
     if fav else print(dim("  Список избранного пуст.")))


def action_book_detail(lib: Library) -> None:
    header("Карточка книги")
    if book := _pick_book(lib, "Выберите книгу для просмотра"):
        book_card(book)


def action_delete(lib: Library) -> None:
    header("Удаление книги")
    if not (book := _pick_book(lib, "Выберите книгу для удаления")):
        return
    book_card(book, compact=True); blank()
    if confirm(f"Удалить «{book.title}»?", default=False):
        lib.remove(book.book_id); print(ok("  ✓ Книга удалена."))
    else:
        print(dim("  Отменено."))


def action_stats(lib: Library) -> None:
    header("Статистика")
    all_books = lib.all()
    total     = len(all_books)
    print(f"  {dim('Всего книг:')}   {bold(str(total))}")
    print(f"  {dim('Прочитано:')}    {ok(str(sum(1 for b in all_books if b.is_read)))} / {total}")
    print(f"  {dim('В избранном:')}  {hi(str(sum(1 for b in all_books if b.is_favorite)))}")
    genres = lib.unique_genres()
    print(f"  {dim('Жанров:')}       {accent(str(len(genres)))}")
    if genres:
        print()
        print(f"  {dim('Распределение по жанрам:')}")
        for g in genres:
            cnt = sum(1 for b in all_books if b.genre == g)
            bar = "█" * cnt + dim("░" * (20 - min(cnt, 20)))
            print(f"    {g:<18} {bar}  {cnt}")


#  ГЛАВНЫЙ ЦИКЛ

MAIN_MENU = [
    ("1", "Добавить книгу"),
    ("2", "Просмотр библиотеки"),
    ("3", "Поиск книги"),
    ("4", "Карточка книги"),
    ("5", "Пометить прочитанной / снять отметку"),
    ("6", "Добавить / убрать из избранного"),
    ("7", "Избранные книги"),
    ("8", "Статистика"),
    ("9", "Удалить книгу"),
    ("0", "Выход"),
]

ACTIONS = {
    "1": action_add,         "2": action_view,
    "3": action_search,      "4": action_book_detail,
    "5": action_toggle_read, "6": action_toggle_favorite,
    "7": action_favorites,   "8": action_stats,
    "9": action_delete,
}


def run() -> None:
    print()
    print(C.CYAN + "═" * WIDTH + C.RESET)
    print(" " * ((WIDTH - 16) // 2) + bold(C.CYAN + "  T-БИБЛИОТЕКА  " + C.RESET))
    print(C.CYAN + "═" * WIDTH + C.RESET)
    print(dim("  Ваша личная цифровая библиотека"))

    lib = Library(filepath=DATA_FILE)
    print(dim(f"\n  Загружено книг: {len(lib)}  •  файл: {DATA_FILE}"))

    while True:
        print()
        choice = menu(MAIN_MENU, title="Главное меню")
        if choice == "0":
            print(dim("\n  До свидания! Данные сохранены.\n")); break
        try:
            ACTIONS[choice](lib)
        except KeyboardInterrupt:
            print(warn("\n  Прервано."))
        input(f"\n  {dim('[ Нажмите Enter для продолжения ]')}")


#  ТЕСТЫ  (python -m unittest main -v)


class TestBook(unittest.TestCase):

    def _make(self, **kw) -> Book:
        d = dict(title="Мастер и Маргарита", author="М. Булгаков",
                 genre="Роман", year=1967, description="Великий роман")
        d.update(kw); return Book(**d)

    def test_default_flags(self):
        b = self._make()
        self.assertFalse(b.is_read); self.assertFalse(b.is_favorite)

    def test_unique_ids(self):
        self.assertEqual(len({self._make().book_id for _ in range(100)}), 100)

    def test_short_label(self):
        b = self._make(title="Война и мир", author="Толстой", year=1869)
        for s in ("Война и мир", "Толстой", "1869"):
            self.assertIn(s, b.short_label())

    def test_serialization_roundtrip(self):
        b = self._make(); b.is_read = b.is_favorite = True
        r = Book.from_dict(b.to_dict())
        self.assertEqual(b.title, r.title); self.assertEqual(b.book_id, r.book_id)
        self.assertTrue(r.is_read); self.assertTrue(r.is_favorite)

    def test_status_icons(self):
        b = self._make()
        self.assertIn("☆", b.status_icons()); self.assertIn("○", b.status_icons())
        b.is_read = b.is_favorite = True
        self.assertIn("★", b.status_icons()); self.assertIn("✓", b.status_icons())


class TestLibrary(unittest.TestCase):

    def setUp(self):
        self._tmp = tempfile.mktemp(suffix=".json")
        self.lib  = Library(filepath=self._tmp)

    def tearDown(self):
        if os.path.exists(self._tmp): os.unlink(self._tmp)

    def _b(self, title="Книга", genre="Жанр", year=2000) -> Book:
        return Book(title=title, author="Автор", genre=genre,
                    year=year, description="Описание")

    def test_add_get(self):
        b = self.lib.add(self._b("Тест"))
        self.assertIsNotNone(self.lib.get(b.book_id))

    def test_remove(self):
        b = self.lib.add(self._b())
        self.assertIsNotNone(self.lib.remove(b.book_id))
        self.assertIsNone(self.lib.get(b.book_id))

    def test_remove_nonexistent(self):
        self.assertIsNone(self.lib.remove("bad"))

    def test_len(self):
        self.assertEqual(len(self.lib), 0)
        self.lib.add(self._b("А")); self.lib.add(self._b("Б"))
        self.assertEqual(len(self.lib), 2)

    def test_set_read(self):
        b = self.lib.add(self._b())
        self.lib.set_read(b.book_id, True)
        self.assertTrue(self.lib.get(b.book_id).is_read)

    def test_set_favorite(self):
        b = self.lib.add(self._b())
        self.lib.set_favorite(b.book_id, True)
        self.assertTrue(self.lib.get(b.book_id).is_favorite)

    def test_set_flags_bad_id(self):
        self.assertFalse(self.lib.set_read("x", True))
        self.assertFalse(self.lib.set_favorite("x", True))

    def test_filter_genre(self):
        self.lib.add(self._b("А", genre="Фантастика"))
        self.lib.add(self._b("Б", genre="Фантастика"))
        self.lib.add(self._b("В", genre="Роман"))
        self.assertEqual(len(self.lib.filter(genre="Фантастика")), 2)

    def test_filter_read(self):
        b1 = self.lib.add(self._b("Ч")); self.lib.add(self._b("Н"))
        self.lib.set_read(b1.book_id, True)
        self.assertEqual(len(self.lib.filter(is_read=True)),  1)
        self.assertEqual(len(self.lib.filter(is_read=False)), 1)

    def test_filter_favorite(self):
        b = self.lib.add(self._b()); self.lib.add(self._b("Другая"))
        self.lib.set_favorite(b.book_id, True)
        favs = self.lib.filter(is_favorite=True)
        self.assertEqual(len(favs), 1); self.assertEqual(favs[0].book_id, b.book_id)

    def test_search_title(self):
        self.lib.add(self._b("Гарри Поттер")); self.lib.add(self._b("Война и мир"))
        self.assertEqual(len(self.lib.search("гарри")), 1)

    def test_search_description(self):
        self.lib.add(Book("X", "Y", "Z", 2000, description="волшебный замок"))
        self.assertEqual(len(self.lib.search("замок")), 1)

    def test_search_no_results(self):
        self.lib.add(self._b("Реальная книга"))
        self.assertEqual(len(self.lib.search("xyznomatch")), 0)

    def test_sorted_title(self):
        for t in ("Б", "А", "В"): self.lib.add(self._b(t))
        titles = [b.title for b in self.lib.sorted("title")]
        self.assertEqual(titles, sorted(titles))

    def test_sorted_year(self):
        for y in (2005, 1990, 2021): self.lib.add(self._b(year=y))
        years = [b.year for b in self.lib.sorted("year")]
        self.assertEqual(years, sorted(years))

    def test_sorted_reverse(self):
        for y in (2000, 1980, 2010): self.lib.add(self._b(year=y))
        years = [b.year for b in self.lib.sorted("year", reverse=True)]
        self.assertEqual(years, sorted(years, reverse=True))

    def test_unique_genres(self):
        self.lib.add(self._b(genre="Роман")); self.lib.add(self._b(genre="Роман"))
        self.lib.add(self._b(genre="Поэзия"))
        genres = self.lib.unique_genres()
        self.assertEqual(len(genres), 2)

    def test_persistence(self):
        b = self.lib.add(self._b("Сохранённая"))
        self.lib.set_read(b.book_id, True)
        lib2   = Library(filepath=self._tmp)
        loaded = lib2.get(b.book_id)
        self.assertIsNotNone(loaded)
        self.assertEqual(loaded.title, "Сохранённая"); self.assertTrue(loaded.is_read)

    def test_persistence_after_delete(self):
        b = self.lib.add(self._b("Удаляемая"))
        self.lib.remove(b.book_id)
        self.assertIsNone(Library(filepath=self._tmp).get(b.book_id))

    def test_corrupted_file(self):
        with open(self._tmp, "w") as fh: fh.write("{bad json{{")
        lib = Library(filepath=self._tmp)   # не должно упасть
        self.assertEqual(len(lib), 0)

    def test_atomic_save(self):
        for i in range(5): self.lib.add(self._b(f"Книга {i}"))
        with open(self._tmp, encoding="utf-8") as fh:
            self.assertEqual(len(json.load(fh)), 5)


#  ТОЧКА ВХОДА

if __name__ == "__main__":
    try:
        run()
    except KeyboardInterrupt:
        print(dim("\n\n  Программа завершена.\n"))
        sys.exit(0)
