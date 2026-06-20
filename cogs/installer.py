"""
Resolves and stores "who installed this bot" per guild.

Discord has no native field for "who invited this bot". The reliable way
to find out is to read the guild's audit log right after joining and look
for a `bot_add` entry whose target is this bot's own user. The `user_id`
on that entry is the person who completed the OAuth invite flow.

This requires the bot to have the "View Audit Log" permission in the
guild. If that permission is missing, or no matching entry is found
(can happen with certain integration/team-install flows), we fall back
to the guild owner and log a warning so it's visible in Render logs.
"""

import logging

import discord
from discord.ext import commands

log = logging.getLogger("copyemoji.installer")


class InstallerCog(commands.Cog):
    def __init__(self, bot: commands.Bot):
        self.bot = bot

    @commands.Cog.listener()
    async def on_guild_join(self, guild: discord.Guild):
        await self._resolve_installer(guild)

    async def _resolve_installer(self, guild: discord.Guild) -> None:
        installer_id: int | None = None
        resolved_via = "audit_log"

        me = guild.me or guild.get_member(self.bot.user.id)
        can_view_audit = guild.me is not None and guild.me.guild_permissions.view_audit_log

        if can_view_audit:
            try:
                async for entry in guild.audit_logs(limit=10, action=discord.AuditLogAction.bot_add):
                    if entry.target and entry.target.id == self.bot.user.id:
                        installer_id = entry.user_id
                        break
            except discord.Forbidden:
                log.warning(
                    "Missing permission to read audit log in guild=%s (%s); falling back to owner.",
                    guild.id, guild.name,
                )
            except discord.HTTPException as e:
                log.warning(
                    "HTTP error reading audit log in guild=%s (%s): %s; falling back to owner.",
                    guild.id, guild.name, e,
                )
        else:
            log.warning(
                "Bot lacks View Audit Log permission in guild=%s (%s); falling back to owner.",
                guild.id, guild.name,
            )

        if installer_id is None:
            # Fallback: guild owner. This isn't always the literal inviter,
            # but it's the most sensible default when audit log access is
            # unavailable, and an admin can override with /setinstaller.
            installer_id = guild.owner_id
            resolved_via = "owner_fallback"

        await self.bot.db.set_installer(guild.id, installer_id, resolved_via)

        log.info(
            "Installer for guild=%s (%s) resolved to user_id=%s via %s",
            guild.id, guild.name, installer_id, resolved_via,
        )

    @discord.app_commands.command(
        name="setinstaller",
        description="(Server admin only) Manually set who is allowed to use this bot's commands here.",
    )
    @discord.app_commands.describe(user="The user who should be treated as this bot's installer/owner in this server.")
    @discord.app_commands.checks.has_permissions(administrator=True)
    @discord.app_commands.guild_only()
    async def setinstaller(self, interaction: discord.Interaction, user: discord.Member):
        await self.bot.db.set_installer(interaction.guild_id, user.id, resolved_via="manual_admin_override")
        await interaction.response.send_message(
            f"Done. {user.mention} is now the only user who can run this bot's commands in this server.",
            ephemeral=True,
        )

    @setinstaller.error
    async def setinstaller_error(self, interaction: discord.Interaction, error: discord.app_commands.AppCommandError):
        if isinstance(error, discord.app_commands.MissingPermissions):
            await interaction.response.send_message(
                "You need Administrator permission to use this command.", ephemeral=True
            )
        else:
            log.exception("Unexpected error in /setinstaller", exc_info=error)
            if not interaction.response.is_done():
                await interaction.response.send_message("Something went wrong.", ephemeral=True)


async def setup(bot: commands.Bot):
    await bot.add_cog(InstallerCog(bot))
