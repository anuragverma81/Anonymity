import os, sqlite3
from flask import current_app,g
SCHEMA="""
CREATE TABLE IF NOT EXISTS users(id INTEGER PRIMARY KEY AUTOINCREMENT,username TEXT UNIQUE NOT NULL,google_sub TEXT UNIQUE,identity_code TEXT UNIQUE,display_name TEXT NOT NULL DEFAULT 'Community member',avatar_url TEXT,bio TEXT NOT NULL DEFAULT '',created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP);
CREATE TABLE IF NOT EXISTS rooms(id INTEGER PRIMARY KEY AUTOINCREMENT,code TEXT UNIQUE NOT NULL,type TEXT NOT NULL DEFAULT 'community' CHECK(type='community'),created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP);
CREATE TABLE IF NOT EXISTS messages(id INTEGER PRIMARY KEY AUTOINCREMENT,room_id INTEGER NOT NULL REFERENCES rooms(id) ON DELETE CASCADE,user_id INTEGER NOT NULL REFERENCES users(id) ON DELETE CASCADE,content TEXT NOT NULL,timestamp TIMESTAMP DEFAULT CURRENT_TIMESTAMP);
CREATE TABLE IF NOT EXISTS posts(id INTEGER PRIMARY KEY AUTOINCREMENT,user_id INTEGER NOT NULL REFERENCES users(id) ON DELETE CASCADE,content TEXT NOT NULL,created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP);
CREATE TABLE IF NOT EXISTS comments(id INTEGER PRIMARY KEY AUTOINCREMENT,post_id INTEGER NOT NULL REFERENCES posts(id) ON DELETE CASCADE,user_id INTEGER NOT NULL REFERENCES users(id) ON DELETE CASCADE,content TEXT NOT NULL,created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP);
CREATE TABLE IF NOT EXISTS private_threads(id INTEGER PRIMARY KEY AUTOINCREMENT,post_id INTEGER NOT NULL REFERENCES posts(id) ON DELETE CASCADE,user_a INTEGER NOT NULL REFERENCES users(id) ON DELETE CASCADE,user_b INTEGER NOT NULL REFERENCES users(id) ON DELETE CASCADE,created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,UNIQUE(post_id,user_a,user_b),CHECK(user_a<user_b));
CREATE TABLE IF NOT EXISTS private_messages(id INTEGER PRIMARY KEY AUTOINCREMENT,thread_id INTEGER NOT NULL REFERENCES private_threads(id) ON DELETE CASCADE,sender_id INTEGER NOT NULL REFERENCES users(id) ON DELETE CASCADE,content TEXT NOT NULL,created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP);
CREATE INDEX IF NOT EXISTS idx_comments_post ON comments(post_id,id); CREATE INDEX IF NOT EXISTS idx_private_messages_thread ON private_messages(thread_id,id);
"""
def get_db():
 if 'db' not in g:
  path=current_app.config['DATABASE_PATH'];os.makedirs(os.path.dirname(os.path.abspath(path)),exist_ok=True);c=sqlite3.connect(path,detect_types=sqlite3.PARSE_DECLTYPES,check_same_thread=False);c.row_factory=sqlite3.Row;c.execute('PRAGMA foreign_keys=ON');g.db=c
 return g.db
def close_db(_e=None):
 c=g.pop('db',None)
 if c:c.close()
def init_db():
 db=get_db();db.executescript(SCHEMA);cols={r['name'] for r in db.execute('PRAGMA table_info(users)')}
 for n,d in {'google_sub':'TEXT','identity_code':'TEXT','display_name':"TEXT NOT NULL DEFAULT 'Community member'",'avatar_url':'TEXT','bio':"TEXT NOT NULL DEFAULT ''"}.items():
  if n not in cols:db.execute(f'ALTER TABLE users ADD COLUMN {n} {d}')
 db.execute("INSERT OR IGNORE INTO rooms(code,type) VALUES('community','community')");db.commit()
