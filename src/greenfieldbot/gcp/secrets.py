from google.cloud import secretmanager

from greenfieldbot.config import Config
from greenfieldbot.gcp.compute import get_google_credentials


def get_secret_manager_client():
    credentials = get_google_credentials()
    return secretmanager.SecretManagerServiceClient(credentials=credentials)


def get_secret(secret_name: str) -> str:
    client = get_secret_manager_client()

    resource_name = (
        f"projects/{Config.gcp_project}/secrets/{secret_name}/versions/latest"
    )

    response = client.access_secret_version(request={"name": resource_name})

    return response.payload.data.decode("UTF-8")


def get_valheim_password():
    return get_secret(Config.valheim_password_secret)


def get_dragonwilds_password():
    return get_secret(Config.dragonwilds_password_secret)

def get_discord_bot_token():
    return get_secret(Config.discord_bot_secret)