# OB56 GUILD BOT

Telegram bot starter for project uploads, file management, referral tracking and owner tools.

## Features
- Agreed user keyboard layout:
  - 📤 Upload File | 📁 My Files
  - 💎 VIP | 🎁 Referral
  - 👤 My Account | 🎧 Support
  - 👑 Admin Panel (owner only)
- Owner ID defaults to `8799487698`.
- Support username defaults to `SABIR_BD_07`.
- Stores `.py`, `.zip`, and `.txt` uploads per Telegram user.
- Project ownership checks and per-user delete controls.
- Referral links and 30-day hosting-credit accounting for valid new Telegram users.
- Basic owner statistics and broadcast.
- SQLite database.

## Important safety / deployment note
This release **stores and manages uploaded files only**. It does not execute uploaded Python code.
Do not add direct `exec()`, `subprocess`, or shell execution of user uploads to the Telegram bot process.
To run customer projects, deploy a separate isolated worker service with per-project containers,
non-root users, CPU/RAM/disk/network limits, no host mounts, and strict package controls.
Railway's bot service should never execute arbitrary uploads inside its own container.

## Deploy on Railway
1. Create a Telegram bot with BotFather and copy its token.
2. Push this folder to a GitHub repository.
3. In Railway, create a project and deploy from that GitHub repository.
4. Add these Railway Variables:
   - `BOT_TOKEN` = your BotFather token
   - `OWNER_ID` = `8799487698`
   - `SUPPORT_USERNAME` = `SABIR_BD_07`
   - `MAX_UPLOAD_MB` = `20`
5. Add a Railway Volume mounted at `/app/data` so SQLite and uploads persist across redeploys.
6. Deploy. Check the deployment logs for `Starting OB56 GUILD BOT`.

## Local run
```bash
python -m venv .venv
source .venv/bin/activate
pip install -r requirements.txt
cp .env.example .env
# Edit .env and set BOT_TOKEN
python bot.py
```

## Telegram commands
- `/start` - register and show the menu
- `/help` - help information

## Referral reward logic
A newly registered Telegram account started through a referral link credits 30 hosting days to
the referrer. Self-referrals and repeat `/start` commands do not add another reward.
This is a basic implementation; production anti-abuse checks should be added before offering
cash-equivalent or transferable rewards.

## Current limitations
- VIP package purchase and payment verification are informational placeholders.
- Run / Stop / Restart are not active until a secure isolated worker is connected.
- Admin user moderation and advanced project controls are not yet implemented.
- Telegram Reply Keyboard buttons cannot have custom colors, dimensions, or font sizes.
