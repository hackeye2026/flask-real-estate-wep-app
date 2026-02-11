import sqlite3
import os

DB = os.path.join(os.path.dirname(__file__), 'instance', 'site.db')
if not os.path.exists(DB):
    print('Database file not found:', DB)
    raise SystemExit(1)

conn = sqlite3.connect(DB)
cur = conn.cursor()

print('Disabling foreign keys...')
cur.execute('PRAGMA foreign_keys=OFF;')
conn.commit()

print('Creating new users table without is_admin...')
cur.execute('''
CREATE TABLE IF NOT EXISTS users_new (
    id INTEGER PRIMARY KEY,
    surname TEXT NOT NULL,
    othernames TEXT NOT NULL,
    email TEXT UNIQUE NOT NULL,
    password TEXT NOT NULL,
    created_at DATETIME
);
''')
conn.commit()

print('Copying data from users -> users_new...')
cur.execute('''
INSERT INTO users_new (id, surname, othernames, email, password, created_at)
SELECT id, surname, othernames, email, password, created_at FROM users;
''')
conn.commit()

print('Dropping old users table...')
cur.execute('DROP TABLE users;')
conn.commit()

print('Renaming users_new -> users...')
cur.execute('ALTER TABLE users_new RENAME TO users;')
conn.commit()

print('Re-enabling foreign keys...')
cur.execute('PRAGMA foreign_keys=ON;')
conn.commit()

conn.close()
print('Migration completed successfully.')
