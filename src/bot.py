from greenfieldbot.config import Config
from greenfieldbot.discord_bot import create_bot
from greenfieldbot.gcp.secrets import get_discord_bot_token


def main():
    Config.validate()

    discord_token = get_discord_bot_token()

    bot = create_bot()
    bot.run(discord_token)


if __name__ == "__main__":
    main()
