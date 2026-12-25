import os


def get_user(conn, name):
    cursor = conn.execute("SELECT * FROM users WHERE name = ?", (name,))
    return cursor.fetchall()


def get_api_key():
    key = os.environ.get("API_KEY")
    if key is None:
        raise RuntimeError("API_KEY is not set")
    return key
