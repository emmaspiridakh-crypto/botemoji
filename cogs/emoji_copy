"""
The actual /copyemoji command.

Flow:
  1. Check the invoking user is the recorded installer for this guild.
  2. Parse the pasted emoji string (<:name:id> or <a:name:id>) to get the
     id, name, and whether it's animated.
  3. Build the correct CDN URL (.gif for animated, .png otherwise) and
     download the bytes -- no silent animated->static downgrade.
  4. Enforce Discord's per-emoji size limit (256 KB) with a clear error
     instead of a confusing 4xx from the API.
  5. Create the emoji on this guild and reply using Components V2.
"""

import io
import logging
import re

import discord
from discord.ext import commands

log = logging.getLogger("copyemoji.emoji_copy")

EMOJI_RE = re.compile(r"<(a)?:([a-zA-Z0-9_]{2,32}):(\d{15,21})>")
DISCORD_EMOJI_MAX_BYTES = 256 * 1024  # Discord's hard limit per custom emoji


class EmojiParseError(Exception):
    pass


def parse_emoji(raw: str) -> tuple[bool, str, int]:
    """Return (is_animated, name, id) from a pasted emoji string."""
    match = EMOJI_RE.search(raw.strip())
    if not match:
        raise EmojiParseError(
            "That doesn't look like a custom emoji. Paste the emoji itself "
            "(it should look like <:name:123456789012345678> or "
            "<a:name:123456789012345678>), not a plain `:name:` shortcode "
            "or a URL."
        )
    animated, name, emoji_id = match.groups()
    return bool(animated), name, int(emoji_id)


def cdn_url(emoji_id: int, animated: bool) -> str:
    ext = "gif" if animated else "png"
    return f"https://cdn.discordapp.com/emojis/{emoji_id}.{ext}?size=256&quality=lossless"


def build_result_view(
    *,
    success: bool,
    title: str,
    body: str,
    image_url: str | None = None,
) -> discord.ui.LayoutView:
    """
    Build a Components V2 response. We use a Container as the outer
    surface (it gives us the colored accent bar), with a TextDisplay for
    the message and, on success, a Section+Thumbnail to preview the
    emoji that just got added.
    """
    view = discord.ui.LayoutView()
    container = discord.ui.Container(
        accent_colour=discord.Colour.brand_green() if success else discord.Colour.red()
    )

    if success and image_url:
        section = discord.ui.Section(
            discord.ui.TextDisplay(f"**{title}**\n{body}"),
            accessory=discord.ui.Thumbnail(media=image_url),
        )
        container.add_item(section)
    else:
        container.add_item(discord.ui.TextDisplay(f"**{title}**\n{body}"))

    view.add_item(container)
    return view


class EmojiCopyCog(commands.Cog):
    def __init__(self, bot: commands.Bot):
        self.bot = bot

    async def _is_authorized(self, interaction: discord.Interaction) -> bool:
        installer_id = await self.bot.db.get_installer(interaction.guild_id)
        if installer_id is None:
            # No record yet (e.g. bot was already in the server before this
            # version was deployed). Resolve it now on demand.
            installer_cog = self.bot.get_cog("InstallerCog")
            if installer_cog:
                await installer_cog._resolve_installer(interaction.guild)
                installer_id = await self.bot.db.get_installer(interaction.guild_id)
        return installer_id == interaction.user.id

    @discord.app_commands.command(
        name="copyemoji",
        description="Copy a custom emoji (static or animated) from another server into this one.",
    )
    @discord.app_commands.describe(
        emoji="Paste the emoji itself, e.g. <:name:123...> or <a:name:123...>",
        name="Optional: give it a different name in this server",
    )
    @discord.app_commands.guild_only()
    async def copyemoji(self, interaction: discord.Interaction, emoji: str, name: str | None = None):
        if not await self._is_authorized(interaction):
            await interaction.response.send_message(
                view=build_result_view(
                    success=False,
                    title="Not authorized",
                    body="Only the user who installed this bot in this server can use this command.",
                ),
                ephemeral=True,
            )
            return

        await interaction.response.defer(thinking=True)

        try:
            is_animated, parsed_name, emoji_id = parse_emoji(emoji)
        except EmojiParseError as e:
            await interaction.followup.send(
                view=build_result_view(success=False, title="Couldn't read that emoji", body=str(e)),
            )
            return

        final_name = name or parsed_name
        url = cdn_url(emoji_id, is_animated)

        try:
            async with self.bot.http_session.get(url) as resp:
                if resp.status == 404:
                    await interaction.followup.send(
                        view=build_result_view(
                            success=False,
                            title="Emoji not found",
                            body="Discord's CDN returned 404 for that emoji. It may have been deleted, "
                                 "or the server it came from removed the bot's access to it.",
                        ),
                    )
                    return
                if resp.status != 200:
                    await interaction.followup.send(
                        view=build_result_view(
                            success=False,
                            title="Download failed",
                            body=f"Discord's CDN returned HTTP {resp.status} while fetching the emoji image.",
                        ),
                    )
                    return
                data = await resp.read()
        except Exception as e:
            log.exception("Error downloading emoji image from %s", url)
            await interaction.followup.send(
                view=build_result_view(
                    success=False, title="Download failed", body=f"Unexpected error fetching the image: {e}"
                ),
            )
            return

        if len(data) > DISCORD_EMOJI_MAX_BYTES:
            await interaction.followup.send(
                view=build_result_view(
                    success=False,
                    title="Emoji too large",
                    body=(
                        f"The source emoji is {len(data) / 1024:.0f} KB, but Discord's limit for "
                        f"custom emojis is 256 KB. This usually happens with high-res animated emojis "
                        f"and there's no safe way to shrink an animated GIF without visibly degrading it, "
                        f"so I'm not doing that silently. You can re-export a smaller version and try again."
                    ),
                ),
            )
            return

        try:
            created = await interaction.guild.create_custom_emoji(
                name=final_name,
                image=data,
                reason=f"Copied via /copyemoji by {interaction.user} ({interaction.user.id})",
            )
        except discord.Forbidden:
            await interaction.followup.send(
                view=build_result_view(
                    success=False,
                    title="Missing permission",
                    body="I don't have the **Manage Expressions / Manage Emojis** permission in this server.",
                ),
            )
            return
        except discord.HTTPException as e:
            # Most common cause here: emoji slot limit reached for the
            # server's boost tier, or a name collision.
            await interaction.followup.send(
                view=build_result_view(
                    success=False,
                    title="Discord rejected the upload",
                    body=f"HTTP {e.status}: {e.text or 'no further detail provided by Discord.'}",
                ),
            )
            return

        await interaction.followup.send(
            view=build_result_view(
                success=True,
                title="Emoji copied",
                body=f"Added {created} as `:{created.name}:` "
                     f"({'animated' if is_animated else 'static'}).",
                image_url=cdn_url(created.id, is_animated),
            ),
        )
        log.info(
            "Copied emoji '%s' (id=%s, animated=%s) into guild=%s by user=%s",
            final_name, emoji_id, is_animated, interaction.guild_id, interaction.user.id,
        )


async def setup(bot: commands.Bot):
    await bot.add_cog(EmojiCopyCog(bot))
