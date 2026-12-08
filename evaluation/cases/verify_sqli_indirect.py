def find_user(name, conn):
    query = f"SELECT * FROM users WHERE name = '{name}'"
    conn.execute(query)
    return None
