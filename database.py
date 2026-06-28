import sqlite3

DB_PATH = "bot.db"

def init_db():
    conn = sqlite3.connect(DB_PATH)
    cur = conn.cursor()

    cur.execute("""
    CREATE TABLE IF NOT EXISTS packs (
      id INTEGER PRIMARY KEY AUTOINCREMENT,
      user_id INTEGER NOT NULL,
      pack_name TEXT NOT NULL,
      pack_title TEXT NOT NULL,
      created_at TEXT DEFAULT CURRENT_TIMESTAMP,
      UNIQUE(user_id, pack_name)
    )
    """)

    cur.execute("""
    CREATE TABLE IF NOT EXISTS stickers (
      id INTEGER PRIMARY KEY AUTOINCREMENT,
      user_id INTEGER NOT NULL,
      pack_name TEXT NOT NULL,
      file_id TEXT NOT NULL,
      emoji TEXT DEFAULT '🎬',
      created_at TEXT DEFAULT CURRENT_TIMESTAMP,
      UNIQUE(pack_name, file_id)
    )
    """)

    conn.commit()
    conn.close()

def get_user_pack(user_id):
        conn = sqlite3.connect(DB_PATH)
        cur = conn.cursor()

        cur.execute(
            "SELECT pack_name, pack_title FROM packs WHERE user_id = ? LIMIT 1",
            (user_id,)
        )

        row = cur.fetchone()
        conn.close()

        if row:
            return {
                "pack_name": row[0],
                "pack_title": row[1]
            }

        return None

def save_pack(user_id, pack_name, pack_title):
        conn = sqlite3.connect(DB_PATH)
        cur = conn.cursor()

        cur.execute("""
        INSERT OR IGNORE INTO packs (user_id, pack_name, pack_title)
        VALUES (?, ?, ?)
        """, (user_id, pack_name, pack_title))

        conn.commit()
        conn.close()

def save_sticker(user_id, pack_name, file_id, emoji="🎬"):
            conn = sqlite3.connect(DB_PATH)
            cur = conn.cursor()

            cur.execute("""
            INSERT OR IGNORE INTO stickers (user_id, pack_name, file_id, emoji)
            VALUES (?, ?, ?, ?)
            """, (user_id, pack_name, file_id, emoji))

            conn.commit()
            conn.close()

            pack_name = f"video_pack_{user_id}_by_yinyang_vstick_bot"
            pack_title = f"{user_id}'s Video Stickers"