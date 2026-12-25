import sqlite3

API_KEY = "sk-live-12345"

def get_user(conn, name):
    query = f"SELECT * FROM users WHERE name = '{name}'"
    return conn.execute(query).fetchall()

def average(nums):
    return sum(nums) / len(nums)
