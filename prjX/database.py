# database.py — работа с базой данных для трекера здоровья

import sqlite3
import os

DB_FILE = "health_tracker.db"


# ──────────────────────────────────────────────
#  Подключение и инициализация
# ──────────────────────────────────────────────

def create_connection():
    """Создание подключения к базе данных."""
    conn = sqlite3.connect(DB_FILE)
    conn.row_factory = sqlite3.Row  # доступ к полям по имени: row["title"]
    return conn


def create_tables(conn):
    """Создание всех таблиц при первом запуске."""
    cursor = conn.cursor()

    # Таблица категорий (тип записи)
    cursor.execute("""
        CREATE TABLE IF NOT EXISTS categories (
            id   INTEGER PRIMARY KEY AUTOINCREMENT,
            name TEXT    NOT NULL UNIQUE
        )
    """)

    # Основная таблица записей о здоровье
    cursor.execute("""
        CREATE TABLE IF NOT EXISTS records (
            id          INTEGER PRIMARY KEY AUTOINCREMENT,
            title       TEXT    NOT NULL,
            description TEXT,
            category_id INTEGER REFERENCES categories(id),
            rating      INTEGER CHECK(rating >= 1 AND rating <= 5),
            status      TEXT    DEFAULT 'Активно',
            date        TEXT    DEFAULT (DATE('now')),
            created_at  TIMESTAMP DEFAULT CURRENT_TIMESTAMP
        )
    """)

    # Таблица тегов
    cursor.execute("""
        CREATE TABLE IF NOT EXISTS tags (
            id   INTEGER PRIMARY KEY AUTOINCREMENT,
            name TEXT    NOT NULL UNIQUE
        )
    """)

    # Таблица связи запись <-> тег (многие ко многим)
    cursor.execute("""
        CREATE TABLE IF NOT EXISTS record_tags (
            record_id INTEGER REFERENCES records(id) ON DELETE CASCADE,
            tag_id    INTEGER REFERENCES tags(id)    ON DELETE CASCADE,
            PRIMARY KEY (record_id, tag_id)
        )
    """)

    conn.commit()


def add_test_data(conn):
    """Добавление тестовых данных при первом запуске."""
    cursor = conn.cursor()

    # Добавляем категории
    categories = ["Сон", "Питание", "Тренировка", "Самочувствие", "Другое"]
    for cat in categories:
        cursor.execute("INSERT OR IGNORE INTO categories (name) VALUES (?)", (cat,))

    # Добавляем теги
    tags = ["важно", "повторить", "плохой день", "хороший день"]
    for tag in tags:
        cursor.execute("INSERT OR IGNORE INTO tags (name) VALUES (?)", (tag,))

    conn.commit()

    # Тестовые записи
    test_records = [
        ("Сон 8 часов",       "Лёг в 23:00, встал в 7:00, чувствую себя отлично", "Сон",         5, "Активно",   "2024-01-15"),
        ("Утренняя пробежка", "3 км за 20 минут в парке",                          "Тренировка",  4, "Активно",   "2024-01-15"),
        ("Плохой сон",        "Не мог заснуть до 2 ночи, болела голова",           "Сон",         2, "Архив",     "2024-01-14"),
        ("Правильный обед",   "Гречка, куриная грудка, салат из овощей",           "Питание",     4, "Активно",   "2024-01-15"),
        ("Высокое давление",  "Давление 140/90, принял таблетку",                  "Самочувствие",2, "Выполнено", "2024-01-13"),
    ]

    for title, desc, cat_name, rating, status, date in test_records:
        cursor.execute("SELECT id FROM records WHERE title = ?", (title,))
        if cursor.fetchone():
            continue

        cursor.execute("SELECT id FROM categories WHERE name = ?", (cat_name,))
        row = cursor.fetchone()
        cat_id = row["id"] if row else None

        cursor.execute("""
            INSERT INTO records (title, description, category_id, rating, status, date)
            VALUES (?, ?, ?, ?, ?, ?)
        """, (title, desc, cat_id, rating, status, date))

    conn.commit()


def init_database():
    """
    Главная функция инициализации БД.
    Вызывается один раз при запуске приложения.
    """
    first_run = not os.path.exists(DB_FILE)
    conn = create_connection()
    create_tables(conn)
    if first_run:
        add_test_data(conn)
    return conn


# ──────────────────────────────────────────────
#  CRUD для записей
# ──────────────────────────────────────────────

def get_all_records(conn, search="", status_filter="Все", category_filter="Все"):
    """
    Получение записей с учётом поиска и фильтров.
      search          — поиск по названию и описанию (LIKE + LOWER)
      status_filter   — фильтр по статусу  ("Все" = без фильтра)
      category_filter — фильтр по категории ("Все" = без фильтра)
    """
    cursor = conn.cursor()

    query = """
        SELECT r.id, r.title, r.date, r.rating, r.status, c.name AS category
        FROM records r
        LEFT JOIN categories c ON r.category_id = c.id
        WHERE 1=1
    """
    params = []

    if search:
        query += " AND (LOWER(r.title) LIKE ? OR LOWER(r.description) LIKE ?)"
        like = f"%{search.lower()}%"
        params += [like, like]

    if status_filter != "Все":
        query += " AND r.status = ?"
        params.append(status_filter)

    if category_filter != "Все":
        query += " AND c.name = ?"
        params.append(category_filter)

    query += " ORDER BY r.date DESC, r.id DESC"
    cursor.execute(query, params)
    return cursor.fetchall()


def get_record_by_id(conn, record_id):
    """Получение одной записи по id для формы редактирования."""
    cursor = conn.cursor()
    cursor.execute("""
        SELECT r.*, c.name AS category_name
        FROM records r
        LEFT JOIN categories c ON r.category_id = c.id
        WHERE r.id = ?
    """, (record_id,))
    return cursor.fetchone()


def add_record(conn, title, description, category_id, rating, status, date):
    """Добавление новой записи. Возвращает id."""
    cursor = conn.cursor()
    cursor.execute("""
        INSERT INTO records (title, description, category_id, rating, status, date)
        VALUES (?, ?, ?, ?, ?, ?)
    """, (title, description, category_id, rating, status, date))
    conn.commit()
    return cursor.lastrowid


def update_record(conn, record_id, title, description, category_id, rating, status, date):
    """Обновление существующей записи."""
    cursor = conn.cursor()
    cursor.execute("""
        UPDATE records
        SET title = ?, description = ?, category_id = ?,
            rating = ?, status = ?, date = ?
        WHERE id = ?
    """, (title, description, category_id, rating, status, date, record_id))
    conn.commit()


def delete_record(conn, record_id):
    """Удаление записи по id."""
    cursor = conn.cursor()
    cursor.execute("DELETE FROM records WHERE id = ?", (record_id,))
    conn.commit()


# ──────────────────────────────────────────────
#  Категории
# ──────────────────────────────────────────────

def get_all_categories(conn):
    """Получение всех категорий (для выпадающего списка)."""
    cursor = conn.cursor()
    cursor.execute("SELECT * FROM categories ORDER BY name")
    return cursor.fetchall()


def add_category(conn, name):
    """Добавление новой категории. Возвращает None если уже существует."""
    try:
        cursor = conn.cursor()
        cursor.execute("INSERT INTO categories (name) VALUES (?)", (name,))
        conn.commit()
        return cursor.lastrowid
    except sqlite3.IntegrityError:
        return None


def delete_category(conn, category_id):
    """Удаление категории по id."""
    cursor = conn.cursor()
    cursor.execute("DELETE FROM categories WHERE id = ?", (category_id,))
    conn.commit()


# ──────────────────────────────────────────────
#  Статистика
# ──────────────────────────────────────────────

def get_statistics(conn):
    """
    Возвращает словарь со статистикой для окна отчётов.
    """
    cursor = conn.cursor()

    cursor.execute("SELECT COUNT(*) AS cnt FROM records")
    total = cursor.fetchone()["cnt"]

    cursor.execute("SELECT status, COUNT(*) AS cnt FROM records GROUP BY status")
    by_status = {row["status"]: row["cnt"] for row in cursor.fetchall()}

    cursor.execute("""
        SELECT c.name, COUNT(r.id) AS cnt
        FROM categories c
        LEFT JOIN records r ON r.category_id = c.id
        GROUP BY c.id
        ORDER BY cnt DESC
    """)
    by_category = {row["name"]: row["cnt"] for row in cursor.fetchall()}

    cursor.execute("SELECT ROUND(AVG(rating), 1) AS avg_r FROM records WHERE rating IS NOT NULL")
    avg_rating = cursor.fetchone()["avg_r"] or 0.0

    return {
        "total":       total,
        "by_status":   by_status,
        "by_category": by_category,
        "avg_rating":  avg_rating,
    }