import sqlite3

def init_db():
    conn = sqlite3.connect('tst_jurisprudencia.db')
    cursor = conn.cursor()
    # 8 milyon kayıt için optimize edilmiş tablo
    cursor.execute('''
        CREATE TABLE IF NOT EXISTS results (
            id TEXT PRIMARY KEY,
            processo TEXT,
            ementa TEXT,
            data_julgamento TEXT,
            categoria TEXT,
            pdf_url TEXT,
            created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP
        )
    ''')
    conn.commit()
    return conn

def save_record(conn, data):
    cursor = conn.cursor()
    try:
        cursor.execute('''
            INSERT OR IGNORE INTO results (id, processo, ementa, data_julgamento, categoria, pdf_url)
            VALUES (?, ?, ?, ?, ?, ?)
        ''', data)
        conn.commit()
    except Exception as e:
        print(f"❌ DB Hatası: {e}")