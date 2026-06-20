"""
CopyEmoji Bot
-------------
Slash-command Discord bot that copies emojis (static or animated) from
other servers into the server the bot is running in.

Only the user who installed (OAuth-invited) the bot into a given guild
is allowed to run its commands in that guild. Installer identity is
resolved via the guild's audit log (bot_add entry) on guild join and
cached in a local SQLite DB.

Components V2 is used for all bot responses.
"""

import asyncio
import logging
import os
import sys

import aiohttp
import discord
from discord.ext import commands

from db import Database
from utils.logging_setup import setup_logging
from webserver import start_keepalive_server

setup_logging()
log = logging.getLogger("copyemoji.bot")

TOKEN = os.environ.get("DISCORD_TOKEN")
if not TOKEN:
    log.critical("DISCORD_TOKEN environment variable is not set. Exiting.")
    sys.exit(1)

INTENTS = discord.Intents.default()
# We don't need message_content or members for this bot's functionality.
# Slash commands + guild emoji management only need the default intents
# plus guilds (already in default()).


class CopyEmojiBot(commands.Bot):
    def __init__(self):
        super().__init__(
            command_prefix=commands.when_mentioned,  # unused, slash-only bot
            intents=INTENTS,
            help_command=None,
        )
        self.db: Database | None = None
        self.http_session: aiohttp.ClientSession | None = None

    async def setup_hook(self):
        self.db = await Database.create()
        log.info("Database ready.")

        # Shared session for downloading emoji images from Discord's CDN.
        # Reused across requests instead of opening a new connection per
        # download, which also avoids the connection-pool exhaustion that
        # can trigger spurious failures under rate limiting.
        self.http_session = aiohttp.ClientSession(
            headers={"User-Agent": "CopyEmojiBot (https://github.com/, 1.0)"}
        )

        for ext in ("cogs.installer", "cogs.emoji_copy"):
            await self.load_extension(ext)
            log.info("Loaded extension: %s", ext)

        # Sync slash commands globally. Discord can take up to an hour to
        # propagate global command updates on first deploy; that's expected.
        synced = await self.tree.sync()
        log.info("Synced %d application command(s).", len(synced))

    async def on_ready(self):
        log.info("Logged in as %s (id=%s)", self.user, self.user.id)
        log.info("Connected to %d guild(s).", len(self.guilds))
        sys.stdout.flush()  # ensure visible immediately in Render logs

    async def close(self):
        if self.http_session and not self.http_session.closed:
            await self.http_session.close()
        if self.db:
            await self.db.close()
        await super().close()


async def main():
    start_keepalive_server()
    bot = CopyEmojiBot()
    async with bot:
        await bot.start(TOKEN)


if __name__ == "__main__":
    try:
        asyncio.run(main())
    except KeyboardInterrupt:
        log.info("Shutting down.")
