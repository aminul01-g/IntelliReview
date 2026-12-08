def find_user(name, conn):
    conn.execute(f"SELECT * FROM users WHERE name = '{escape(name)}'")
    return None
