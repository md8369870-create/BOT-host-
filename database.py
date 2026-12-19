import aiosqlite
from pathlib import Path

class Database:
    def __init__(self, path):
        self.path = str(path)
        Path(self.path).parent.mkdir(parents=True, exist_ok=True)

    async def init(self):
        async with aiosqlite.connect(self.path) as db:
            await db.executescript("""
            PRAGMA journal_mode=WAL;
            CREATE TABLE IF NOT EXISTS users (
                user_id INTEGER PRIMARY KEY,
                username TEXT DEFAULT '',
                first_name TEXT DEFAULT '',
                referrer_id INTEGER,
                created_at TEXT DEFAULT CURRENT_TIMESTAMP,
                reward_days INTEGER DEFAULT 0
            );
            CREATE TABLE IF NOT EXISTS projects (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                user_id INTEGER NOT NULL,
                filename TEXT NOT NULL,
                path TEXT NOT NULL,
                size_bytes INTEGER DEFAULT 0,
                status TEXT DEFAULT 'STORED_NOT_RUNNING',
                created_at TEXT DEFAULT CURRENT_TIMESTAMP
            );
            CREATE TABLE IF NOT EXISTS referrals (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                referrer_id INTEGER NOT NULL,
                referred_id INTEGER UNIQUE NOT NULL,
                reward_days INTEGER DEFAULT 30,
                created_at TEXT DEFAULT CURRENT_TIMESTAMP
            );
            """)
            await db.commit()

    async def register_user(self, user_id, username, first_name, referrer_id=None):
        await self.init()
        async with aiosqlite.connect(self.path) as db:
            cur = await db.execute("SELECT user_id FROM users WHERE user_id=?", (user_id,))
            exists = await cur.fetchone()
            if exists:
                await db.execute("UPDATE users SET username=?, first_name=? WHERE user_id=?",
                                 (username, first_name, user_id))
            else:
                valid_ref = referrer_id if referrer_id and referrer_id != user_id else None
                await db.execute(
                    "INSERT INTO users(user_id,username,first_name,referrer_id) VALUES(?,?,?,?)",
                    (user_id, username, first_name, valid_ref)
                )
                if valid_ref:
                    cur = await db.execute("SELECT user_id FROM users WHERE user_id=?", (valid_ref,))
                    if await cur.fetchone():
                        await db.execute(
                            "INSERT OR IGNORE INTO referrals(referrer_id,referred_id,reward_days) VALUES(?,?,30)",
                            (valid_ref, user_id)
                        )
                        await db.execute("UPDATE users SET reward_days=reward_days+30 WHERE user_id=?", (valid_ref,))
            await db.commit()

    async def add_project(self, user_id, filename, path, size_bytes):
        await self.init()
        async with aiosqlite.connect(self.path) as db:
            cur = await db.execute(
                "INSERT INTO projects(user_id,filename,path,size_bytes) VALUES(?,?,?,?)",
                (user_id, filename, path, size_bytes)
            )
            await db.commit()
            return cur.lastrowid

    async def list_projects(self, user_id):
        await self.init()
        async with aiosqlite.connect(self.path) as db:
            db.row_factory = aiosqlite.Row
            cur = await db.execute("SELECT * FROM projects WHERE user_id=? ORDER BY id DESC", (user_id,))
            return [dict(x) for x in await cur.fetchall()]

    async def get_project(self, project_id, user_id):
        await self.init()
        async with aiosqlite.connect(self.path) as db:
            db.row_factory = aiosqlite.Row
            cur = await db.execute("SELECT * FROM projects WHERE id=? AND user_id=?", (project_id, user_id))
            row = await cur.fetchone()
            return dict(row) if row else None

    async def delete_project(self, project_id, user_id):
        await self.init()
        async with aiosqlite.connect(self.path) as db:
            await db.execute("DELETE FROM projects WHERE id=? AND user_id=?", (project_id, user_id))
            await db.commit()

    async def referral_stats(self, user_id):
        await self.init()
        async with aiosqlite.connect(self.path) as db:
            cur = await db.execute("SELECT COUNT(*) FROM referrals WHERE referrer_id=?", (user_id,))
            count = (await cur.fetchone())[0]
            cur = await db.execute("SELECT reward_days FROM users WHERE user_id=?", (user_id,))
            row = await cur.fetchone()
            return {"count": count, "days": row[0] if row else 0}

    async def user_summary(self, user_id):
        await self.init()
        async with aiosqlite.connect(self.path) as db:
            cur = await db.execute("SELECT COUNT(*) FROM projects WHERE user_id=?", (user_id,))
            projects = (await cur.fetchone())[0]
            cur = await db.execute("SELECT COUNT(*) FROM referrals WHERE referrer_id=?", (user_id,))
            referrals = (await cur.fetchone())[0]
            cur = await db.execute("SELECT reward_days FROM users WHERE user_id=?", (user_id,))
            row = await cur.fetchone()
            return {"projects": projects, "referrals": referrals, "reward_days": row[0] if row else 0}

    async def stats(self):
        await self.init()
        async with aiosqlite.connect(self.path) as db:
            cur = await db.execute("SELECT COUNT(*) FROM users")
            users = (await cur.fetchone())[0]
            cur = await db.execute("SELECT COUNT(*) FROM projects")
            projects = (await cur.fetchone())[0]
            cur = await db.execute("SELECT COUNT(*) FROM referrals")
            referrals = (await cur.fetchone())[0]
            return {"users": users, "projects": projects, "referrals": referrals}

    async def all_user_ids(self):
        await self.init()
        async with aiosqlite.connect(self.path) as db:
            cur = await db.execute("SELECT user_id FROM users")
            return [r[0] for r in await cur.fetchall()]
