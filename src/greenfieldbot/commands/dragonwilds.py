
import asyncio
import logging

from greenfieldbot.config import Config
from greenfieldbot.gcp.compute import (
    get_compute_service,
    get_external_ip,
    get_instance,
    start_instance,
    stop_instance,
)
from greenfieldbot.gcp.secrets import get_dragonwilds_password
from greenfieldbot.services.dragonwilds_monitor import DragonwildsMonitor

logger = logging.getLogger(__name__)


def setup(bot):
    def ensure_monitor(channel_id: int):
        """Ensure one Dragonwilds usage monitor is running."""
        monitor = getattr(bot, "dragonwilds_monitor", None)

        if monitor is None:
            monitor = DragonwildsMonitor(
                bot=bot,
                channel_id=channel_id,
            )
            bot.dragonwilds_monitor = monitor

        monitor.start()

    @bot.command(name="dw-up")
    async def dragonwilds_up(ctx):
        await ctx.send(
            "Starting the Dragonwilds server... Please bear with me."
        )

        try:
            service = await asyncio.to_thread(get_compute_service)

            try:
                instance = await asyncio.to_thread(
                    get_instance,
                    service,
                    Config.dragonwilds_instance,
                )
            except Exception as exc:
                error_text = str(exc)

                if "404" in error_text or "notFound" in error_text:
                    await ctx.send(
                        "I couldn't find the Dragonwilds VM "
                        f"`{Config.dragonwilds_instance}` in Google Cloud. "
                        "Check that Terraform has deployed it and that the "
                        "bot is configured for the correct project and zone."
                    )
                    return

                raise

            status = instance.get("status", "UNKNOWN")

            # VM is already running.
            if status == "RUNNING":
                server_ip = get_external_ip(instance)

                if not server_ip:
                    await ctx.send(
                        "The Dragonwilds VM is running, but its external IP "
                        "address is unavailable."
                    )
                    return

                ensure_monitor(ctx.channel.id)

                password = await asyncio.to_thread(
                    get_dragonwilds_password
                )

                await ctx.send(
                    "The Dragonwilds VM is already running.\n"
                    f"Server address: **{server_ip}**\n"
                    f"Server password: **{password}**"
                )
                return

            if status not in ("TERMINATED", "STOPPED"):
                await ctx.send(
                    "The Dragonwilds VM is currently in state "
                    f"`{status}` and cannot be started yet."
                )
                return

            # Request VM startup.
            await asyncio.to_thread(
                start_instance,
                service,
                Config.dragonwilds_instance,
            )

            await ctx.send(
                "The Dragonwilds VM start request has been submitted. "
                "I'll let you know when Google Cloud reports it as running."
            )

            # Wait for VM to reach RUNNING.
            for _ in range(18):
                await asyncio.sleep(10)

                instance = await asyncio.to_thread(
                    get_instance,
                    service,
                    Config.dragonwilds_instance,
                )
                status = instance.get("status", "UNKNOWN")

                if status == "RUNNING":
                    server_ip = get_external_ip(instance)

                    if server_ip:
                        ensure_monitor(ctx.channel.id)

                        password = await asyncio.to_thread(
                            get_dragonwilds_password
                        )

                        await ctx.send(
                            "The Dragonwilds VM is running!\n"
                            f"Server address: **{server_ip}**\n"
                            f"Server password: **{password}**\n\n"
                            "The game server may need a little longer to "
                            "finish starting inside the VM."
                        )
                    else:
                        await ctx.send(
                            "The Dragonwilds VM is running, but Google Cloud "
                            "hasn't reported an external IP address yet."
                        )

                    return

                if status not in ("PROVISIONING", "STAGING"):
                    await ctx.send(
                        "The Dragonwilds VM did not reach the running state. "
                        f"Its current state is `{status}`."
                    )
                    return

            await ctx.send(
                "The Dragonwilds VM is taking longer than expected to start. "
                "Check Google Cloud before trying again."
            )

        except Exception:
            logger.exception("Failed to start the Dragonwilds server")
            await ctx.send(
                "Something went wrong while starting the Dragonwilds server. "
                "Check the bot logs for more information."
            )

    @bot.command(name="dw-down")
    async def dragonwilds_down(ctx):
        await ctx.send(
            "Checking the Dragonwilds VM before requesting shutdown..."
        )

        try:
            service = await asyncio.to_thread(get_compute_service)

            try:
                instance = await asyncio.to_thread(
                    get_instance,
                    service,
                    Config.dragonwilds_instance,
                )
            except Exception as exc:
                error_text = str(exc)

                if "404" in error_text or "notFound" in error_text:
                    await ctx.send(
                        "I couldn't find the Dragonwilds VM "
                        f"`{Config.dragonwilds_instance}` in Google Cloud."
                    )
                    return

                raise

            status = instance.get("status", "UNKNOWN")

            if status in ("TERMINATED", "STOPPED"):
                await ctx.send(
                    "The Dragonwilds server is already shut down."
                )
                return

            if status != "RUNNING":
                await ctx.send(
                    "The Dragonwilds VM is currently in state "
                    f"`{status}` and cannot be stopped yet."
                )
                return

            # Cancel the usage monitor before shutting down the VM.
            monitor = getattr(bot, "dragonwilds_monitor", None)

            if monitor:
                await monitor.stop()
                bot.dragonwilds_monitor = None

            # Request graceful VM shutdown.
            await asyncio.to_thread(
                stop_instance,
                service,
                Config.dragonwilds_instance,
            )

            await ctx.send(
                "The shutdown request has been accepted. Google Cloud is "
                "shutting down the guest OS cleanly; waiting for the VM to stop."
            )

            # Wait for VM to terminate.
            for _ in range(120):
                await asyncio.sleep(5)

                instance = await asyncio.to_thread(
                    get_instance,
                    service,
                    Config.dragonwilds_instance,
                )
                status = instance.get("status", "UNKNOWN")

                if status in ("TERMINATED", "STOPPED"):
                    await ctx.send(
                        "The Dragonwilds VM has shut down. "
                        "Its persistent data disk remains attached for "
                        "your next session."
                    )
                    return

                if status not in (
                    "PENDING_STOP",
                    "STOPPING",
                    "SUSPENDING",
                ):
                    await ctx.send(
                        "The Dragonwilds VM entered an unexpected state "
                        f"`{status}` while shutting down. Check Google Cloud."
                    )
                    return

            await ctx.send(
                "The Dragonwilds VM is still shutting down. "
                "Check Google Cloud again shortly."
            )

        except Exception:
            logger.exception("Failed to stop the Dragonwilds server")
            await ctx.send(
                "Something went wrong while shutting down the Dragonwilds "
                "server. Check the bot logs and Google Cloud status."
            )
