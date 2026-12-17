import secrets,string
from .db import get_db
COMMUNITY_CODE='community'
def _new_code():return 'CHAT-'+''.join(secrets.choice(string.ascii_uppercase+string.digits) for _ in range(10))
def get_or_create_google_user(sub,name='Community member',avatar=None):
 db=get_db();r=db.execute('SELECT id,identity_code FROM users WHERE google_sub=?',(sub,)).fetchone()
 if r:
  db.execute('UPDATE users SET avatar_url=COALESCE(?,avatar_url) WHERE id=?',(avatar,r['id']));db.commit();return {'id':r['id'],'identity_code':r['identity_code']}
 for _ in range(10):
  code=_new_code()
  try:
   c=db.execute('INSERT INTO users(username,google_sub,identity_code,display_name,avatar_url) VALUES(?,?,?,?,?)',(code,sub,code,(name or 'Community member')[:60],avatar));db.commit();return {'id':c.lastrowid,'identity_code':code}
  except Exception as e:
   db.rollback()
   if 'UNIQUE' not in str(e).upper():raise
 raise RuntimeError('Unable to allocate identity code')
def get_user(uid):return get_db().execute('SELECT id,identity_code,display_name,avatar_url,bio,created_at FROM users WHERE id=?',(uid,)).fetchone()
def get_user_by_code(code):return get_db().execute('SELECT id,identity_code,display_name,avatar_url,bio,created_at FROM users WHERE identity_code=?',(code.upper(),)).fetchone()
def update_profile(uid,name,bio):get_db().execute('UPDATE users SET display_name=?,bio=? WHERE id=?',(name[:60],bio[:240],uid));get_db().commit()
def create_post(uid,content):
 c=get_db().execute('INSERT INTO posts(user_id,content) VALUES(?,?)',(uid,content));get_db().commit();return c.lastrowid
def get_feed(limit=50):return get_db().execute("""SELECT p.id,p.content,p.created_at,u.id author_id,u.identity_code,u.display_name,u.avatar_url,(SELECT COUNT(*) FROM comments c WHERE c.post_id=p.id) comment_count FROM posts p JOIN users u ON u.id=p.user_id ORDER BY p.id DESC LIMIT ?""",(limit,)).fetchall()
def get_post(pid):return get_db().execute('SELECT p.id,p.user_id,p.content,p.created_at,u.identity_code,u.display_name,u.avatar_url FROM posts p JOIN users u ON u.id=p.user_id WHERE p.id=?',(pid,)).fetchone()
def add_comment(pid,uid,content):get_db().execute('INSERT INTO comments(post_id,user_id,content) VALUES(?,?,?)',(pid,uid,content));get_db().commit()
def get_comments(pid):return get_db().execute('SELECT c.id,c.content,c.created_at,u.id author_id,u.identity_code,u.display_name,u.avatar_url FROM comments c JOIN users u ON u.id=c.user_id WHERE c.post_id=? ORDER BY c.id',(pid,)).fetchall()
def get_or_create_private_thread(pid,uid):
 p=get_post(pid)
 if not p or p['user_id']==uid:return None
 a,b=sorted((int(p['user_id']),int(uid)));db=get_db();db.execute('INSERT OR IGNORE INTO private_threads(post_id,user_a,user_b) VALUES(?,?,?)',(pid,a,b));db.commit();return db.execute('SELECT id FROM private_threads WHERE post_id=? AND user_a=? AND user_b=?',(pid,a,b)).fetchone()['id']
def get_private_thread(tid,uid):return get_db().execute("""SELECT t.id,t.post_id,p.content post_content,p.user_id post_author_id,a.identity_code code_a,a.display_name name_a,b.identity_code code_b,b.display_name name_b FROM private_threads t JOIN posts p ON p.id=t.post_id JOIN users a ON a.id=t.user_a JOIN users b ON b.id=t.user_b WHERE t.id=? AND (t.user_a=? OR t.user_b=?)""",(tid,uid,uid)).fetchone()
def add_private_message(tid,uid,content):get_db().execute('INSERT INTO private_messages(thread_id,sender_id,content) VALUES(?,?,?)',(tid,uid,content));get_db().commit()
def get_private_messages(tid):return get_db().execute('SELECT m.id,m.content,m.created_at,u.id sender_id,u.identity_code,u.display_name FROM private_messages m JOIN users u ON u.id=m.sender_id WHERE m.thread_id=? ORDER BY m.id',(tid,)).fetchall()
def get_inbox(uid):return get_db().execute("""SELECT t.id,t.post_id,p.content post_content,CASE WHEN t.user_a=? THEN ub.identity_code ELSE ua.identity_code END other_code,CASE WHEN t.user_a=? THEN ub.display_name ELSE ua.display_name END other_name,(SELECT content FROM private_messages pm WHERE pm.thread_id=t.id ORDER BY pm.id DESC LIMIT 1) last_message FROM private_threads t JOIN posts p ON p.id=t.post_id JOIN users ua ON ua.id=t.user_a JOIN users ub ON ub.id=t.user_b WHERE t.user_a=? OR t.user_b=? ORDER BY t.id DESC""",(uid,uid,uid,uid)).fetchall()
def get_room_id(code=COMMUNITY_CODE):
 r=get_db().execute('SELECT id FROM rooms WHERE code=?',(code,)).fetchone();return r['id'] if r else None
def save_message(room_id,uid,content):
 db=get_db();c=db.execute('INSERT INTO messages(room_id,user_id,content) VALUES(?,?,?)',(room_id,uid,content));db.commit();r=db.execute('SELECT m.id,u.identity_code username,m.content,m.timestamp FROM messages m JOIN users u ON u.id=m.user_id WHERE m.id=?',(c.lastrowid,)).fetchone();return {'id':r['id'],'name':r['username'],'message':r['content'],'time':str(r['timestamp'])}
def recent_messages(limit=50):return [{'id':r['id'],'name':r['username'],'message':r['content'],'time':str(r['timestamp'])} for r in get_db().execute('SELECT m.id,u.identity_code username,m.content,m.timestamp FROM messages m JOIN users u ON u.id=m.user_id JOIN rooms r ON r.id=m.room_id WHERE r.code=? ORDER BY m.id DESC LIMIT ?',(COMMUNITY_CODE,limit)).fetchall()][::-1]
