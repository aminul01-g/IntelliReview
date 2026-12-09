def find_all(conn):
    conn.execute("SELECT * FROM users ORDER BY id")
    return None
