# CopyEmoji Bot

Slash-command bot that copies custom emojis (static or animated) from
other servers into the server it's invited to. Only the user who
installed the bot in a given server can run its commands there.

## How "installer-only" works

Discord doesn't give you "who invited this bot" directly. On every
`guild_join`, the bot reads that guild's **audit log** for a `bot_add`
entry targeting itself and stores the `user_id` from that entry as the
installer. All commands check `interaction.user.id` against that stored
value before doing anything.

This needs the **View Audit Log** permission (see invite link below). If
that permission is missing, the bot falls back to the **server owner**
and logs a warning — an admin can fix this with `/setinstaller @user`.

## 1. Discord Developer Portal setup

1. Go to https://discord.com/developers/applications, create (or reuse)
   an application, add a **Bot** user, and copy the bot token.
2. Under **Bot**, make sure **Public Bot** is on if you want others to
   invite it to their own servers too.
3. Under **OAuth2 -> URL Generator**:
   - Scopes: `bot`, `applications.commands`
   - Bot Permissions: `View Audit Log`, `Manage Expressions` (this is
     the modern name for what used to be "Manage Emojis and Stickers"),
     `Use Slash Commands`
4. Use the generated URL to invite the bot. **The account that clicks
   "Authorize" is the one the bot will treat as its installer.**

## 2. Local testing

```bash
cp .env.example .env
# edit .env and paste your DISCORD_TOKEN
pip install -r requirements.txt
python bot.py
```

## 3. Deploy to Render (Docker)

1. Push this folder to a GitHub repo.
2. On Render: **New -> Web Service** -> connect the repo -> Environment:
   **Docker**.
3. Add environment variable `DISCORD_TOKEN` in Render's dashboard.
4. The bot also starts a tiny Flask server bound to port **1000**
   (`webserver.py`) purely so Render's Web Service health check has
   something to ping — it has no real functionality, it just returns
   `{"status": "ok"}` on `/`. If your Render service uses a different
   `$PORT` value, it's picked up automatically since the server reads
   `os.environ["PORT"]` (falls back to 1000 if unset). If you instead
   deploy as a Render **Background Worker**, you don't need this at all
   and can delete `webserver.py` and its import in `bot.py`.
5. **Persistence note:** the SQLite DB at `data/copyemoji.sqlite3` is
   stored on the container's local disk, which Render wipes on every
   redeploy unless you attach a **Render Disk** mounted at `/app/data`.
   Without a disk, installer mappings are simply re-resolved from each
   guild's audit log automatically the next time `/copyemoji` is run
   there — no action needed, just a one-time re-lookup.
6. Deploy. Slash commands sync globally on startup; Discord can take up
   to ~1 hour to propagate a brand-new global command the very first
   time (subsequent updates are usually much faster).

## Commands

- `/copyemoji emoji:<paste the emoji> [name:<optional new name>]`
  Paste the emoji itself (renders as `<:name:id>` or `<a:name:id>` when
  you type `:name:` in Discord's own picker) — not a `:shortcode:`, not
  a URL.
- `/setinstaller user:<@member>` — Admin-only override if audit-log
  resolution ever picks the wrong person (e.g. bot was added before
  this permission system existed, or via a method audit logs don't
  capture cleanly).

## Known limits

- Discord caps custom emoji file size at **256 KB**. If a source emoji
  (usually a high-res animated one) exceeds that, the bot reports the
  size and stops rather than silently shrinking/degrading it to static.
- Emoji slot limits are based on the target server's boost tier; if
  you're full, Discord's API rejects the upload and the bot surfaces
  that error as-is.
