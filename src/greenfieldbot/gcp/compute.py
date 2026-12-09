
from google.oauth2 import service_account
from googleapiclient import discovery

from greenfieldbot.config import Config


def get_google_credentials():
    return service_account.Credentials.from_service_account_file(
        Config.gcp_credentials_file
    )


def get_compute_service():
    credentials = get_google_credentials()

    return discovery.build(
        "compute",
        "v1",
        credentials=credentials,
    )


def resolve_instance_name(instance_name=None):
    if instance_name is not None:
        return instance_name

    if not Config.valheim_instance:
        raise ValueError(
            "Valheim is not configured. Set VALHEIM_INSTANCE when a "
            "Valheim server is deployed."
        )

    return Config.valheim_instance


def get_instance(service, instance_name=None):
    instance_name = resolve_instance_name(instance_name)

    return (
        service.instances()
        .get(
            project=Config.gcp_project,
            zone=Config.gcp_zone,
            instance=instance_name,
        )
        .execute()
    )


def start_instance(service, instance_name=None):
    instance_name = resolve_instance_name(instance_name)

    return (
        service.instances()
        .start(
            project=Config.gcp_project,
            zone=Config.gcp_zone,
            instance=instance_name,
        )
        .execute()
    )


def stop_instance(service, instance_name=None):
    instance_name = resolve_instance_name(instance_name)

    return (
        service.instances()
        .stop(
            project=Config.gcp_project,
            zone=Config.gcp_zone,
            instance=instance_name,
        )
        .execute()
    )


def get_external_ip(instance):
    interfaces = instance.get("networkInterfaces", [])

    if not interfaces:
        return None

    access_configs = interfaces[0].get("accessConfigs", [])

    if not access_configs:
        return None

    return access_configs[0].get("natIP")
