
import asyncio
import logging

import discord

from greenfieldbot.config import Config
from greenfieldbot.gcp.compute import get_compute_service, get_instance

logger = logging.getLogger(__name__)

CHECK_INTERVAL = 2 * 60 * 60
RESPONSE_TIMEOUT = 15 * 60


class DragonwildsUsageView(discord.ui.View):
    """Yes/No prompt for checking whether Dragonwilds is still in use."""

    def __init__(self):
        super().__init__(timeout=RESPONSE_TIMEOUT)
        self.answer: str | None = None
        self.message: discord.Message | None = None

    async def _record_answer(
        self,
        interaction: discord.Interaction,
        answer: str,
    ):
        if self.answer is not None:
            await interaction.response.send_message(
                "This server usage prompt has already been answered.",
                ephemeral=True,
            )
            return

        self.answer = answer

        for child in self.children:
            if isinstance(child, discord.ui.Button):
                child.disabled = True

        await interaction.response.edit_message(view=self)
        self.stop()

    @discord.ui.button(
        label="Yes",
        style=discord.ButtonStyle.success,
        custom_id="dragonwilds_usage_yes",
    )
    async def yes_button(
        self,
        interaction: discord.Interaction,
        button: discord.ui.Button,
    ):
        await self._record_answer(interaction, "yes")

    @discord.ui.button(
        label="No",
        style=discord.ButtonStyle.danger,
        custom_id="dragonwilds_usage_no",
    )
    async def no_button(
        self,
        interaction: discord.Interaction,
        button: discord.ui.Button,
    ):
        await self._record_answer(interaction, "no")

    async def on_timeout(self):
        for child in self.children:
            if isinstance(child, discord.ui.Button):
                child.disabled = True

        if self.message:
            try:
                await self.message.edit(view=self)
            except discord.HTTPException:
                logger.exception(
                    "Could not disable expired Dragonwilds prompt buttons."
                )


class DragonwildsMonitor:
    def __init__(self, bot, channel_id: int):
        self.bot = bot
        self.channel_id = channel_id
        self._monitor_task: asyncio.Task | None = None
        self._current_view: DragonwildsUsageView | None = None

    def start(self):
        """Start monitoring if it is not already running."""
        if self._monitor_task and not self._monitor_task.done():
            logger.info("Dragonwilds monitor is already running.")
            return

        self._monitor_task = asyncio.create_task(
            self._monitor(),
            name="dragonwilds-monitor",
        )
        logger.info("Dragonwilds usage monitor started.")

    async def stop(self):
        """Stop monitoring and invalidate any outstanding prompt."""
        view = self._current_view

        if view is not None:
            view.stop()

            for child in view.children:
                if isinstance(child, discord.ui.Button):
                    child.disabled = True

            if view.message:
                try:
                    await view.message.edit(
                        content="Dragonwilds monitoring stopped.",
                        view=view,
                    )
                except discord.HTTPException:
                    logger.warning(
                        "Could not update the active Dragonwilds prompt."
                    )

            self._current_view = None

        task = self._monitor_task

        if task and not task.done():
            task.cancel()

            try:
                await task
            except asyncio.CancelledError:
                pass

        self._monitor_task = None
        logger.info("Dragonwilds monitor stopped.")

    async def _get_channel(self):
        """Resolve the Discord channel used for prompts."""
        channel = self.bot.get_channel(self.channel_id)

        if channel is None:
            channel = await self.bot.fetch_channel(self.channel_id)

        return channel

    async def _monitor(self):
        """Ask every two hours whether Dragonwilds is still needed."""
        try:
            while True:
                logger.info(
                    "Next Dragonwilds usage prompt in %d seconds.",
                    CHECK_INTERVAL,
                )

                await asyncio.sleep(CHECK_INTERVAL)

                service = await asyncio.to_thread(get_compute_service)
                instance = await asyncio.to_thread(
                    get_instance,
                    service,
                    Config.dragonwilds_instance,
                )

                if instance.get("status") != "RUNNING":
                    logger.info(
                        "Dragonwilds VM is no longer running; "
                        "ending usage monitoring."
                    )
                    return

                channel = await self._get_channel()
                view = DragonwildsUsageView()
                self._current_view = view

                view.message = await channel.send(
                    "⏰ **Dragonwilds server check-in**\n\n"
                    "Is the server still being used?\n"
                    "Select **Yes** to confirm it's still in use, "
                    "or **No** if it is no longer needed.\n\n"
                    "I'll check again in 2 hours regardless of your answer. "
                    "The server will not be shut down automatically.",
                    view=view,
                )

                logger.info("Dragonwilds usage prompt sent to Discord.")

                timed_out = await view.wait()
                self._current_view = None

                if view.answer == "yes":
                    await view.message.edit(
                        content=(
                            "✅ **Dragonwilds server confirmed in use.**\n"
                            "I'll ask again in 2 hours."
                        ),
                        view=None,
                    )

                    logger.info(
                        "Dragonwilds server confirmed in use; "
                        "resetting the two-hour timer."
                    )
                    continue

                if view.answer == "no":
                    message = (
                        "ℹ️ **Dragonwilds server is no longer needed.**\n"
                        "I've left it running. Use `!dw-down` "
                        "when you're ready to shut it down."
                    )
                elif timed_out:
                    message = (
                        "⏰ **No response to the Dragonwilds check-in.**\n"
                        "The server has been left running. "
                        "I'll ask again in 2 hours."
                    )
                else:
                    logger.warning(
                        "Dragonwilds prompt ended unexpectedly; "
                        "leaving the VM running."
                    )
                    continue

                await view.message.edit(
                    content=message,
                    view=None,
                )

                logger.info(
                    "Dragonwilds check-in completed; VM remains running."
                )

        except asyncio.CancelledError:
            logger.info("Dragonwilds monitor task cancelled.")
            raise

        except Exception:
            logger.exception(
                "Unexpected error in the Dragonwilds usage monitor."
            )

            try:
                channel = await self._get_channel()
                await channel.send(
                    "⚠️ The Dragonwilds usage monitor encountered an error. "
                    "The server has not been shut down. "
                    "Please check the bot logs."
                )
            except Exception:
                logger.exception(
                    "Could not notify Discord about the monitor error."
                )
