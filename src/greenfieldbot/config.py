import os


class Config:
    discord_bot = os.getenv("DISCORD_BOT")

    gcp_project = os.getenv("GCP_PROJECT")
    gcp_zone = os.getenv("GCP_ZONE")

    # Dragonwilds is the currently deployed server.
    dragonwilds_instance = os.getenv(
        "DRAGONWILDS_INSTANCE",
        "dragonwilds-server",
    )

    # Optional: configure this when a Valheim server is deployed again.
    valheim_instance = os.getenv("VALHEIM_INSTANCE")

    gcp_credentials_file = os.getenv(
        "GOOGLE_APPLICATION_CREDENTIALS",
        "/var/secrets/google/credentials.json",
    )

    valheim_password_secret = os.getenv(
        "VALHEIM_PASSWORD_SECRET",
        "valheim-server-password",
    )

    dragonwilds_password_secret = os.getenv(
        "DRAGONWILDS_PASSWORD_SECRET",
        "dragonwilds-server-password",
    )

    discord_bot_secret = os.getenv(
        "DISCORD_BOT_SECRET",
        "DISCORD_TOKEN",
    )

    @classmethod
    def validate(cls):
        required = {
            "DISCORD_BOT": cls.discord_bot,
            "GCP_PROJECT": cls.gcp_project,
            "GCP_ZONE": cls.gcp_zone,
            "DRAGONWILDS_INSTANCE": cls.dragonwilds_instance,
        }

        missing = [name for name, value in required.items() if not value]

        if missing:
            raise RuntimeError(
                f"Required environment variables are missing: {', '.join(missing)}"
            )
