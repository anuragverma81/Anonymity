# Chats Community
Google-authenticated community with permanent alphanumeric identities, public posts, comments, member profiles and private post-linked replies.

## Setup
1. Create a Google OAuth Web application client.
2. Add redirect URI `http://127.0.0.1:5000/auth/callback`.
3. Copy `.env.example` to `.env` and set Google client credentials and a strong secret key.
4. Run on Windows PowerShell:
```powershell
py -m venv .venv
.venv\Scripts\Activate.ps1
pip install -r requirements.txt
Copy-Item .env.example .env
python run.py
```
Open `http://127.0.0.1:5000`.

## Features
- Persistent Google `sub` to public `CHAT-XXXXXXXXXX` identity mapping.
- Public feed and comments.
- Click a member name/code to view their profile and posts.
- Members can edit their own display name and bio.
- Start a private reply from another member's post; private thread access is checked server-side for both participants.
- Inbox for private post conversations.

Existing SQLite databases are migrated automatically with the new tables and profile columns. Keep the database file backed up; it contains identities and all community content. For production, enable HTTPS cookies, add CSRF protection, and use a production server.
