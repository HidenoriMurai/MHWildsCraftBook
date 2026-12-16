"""One immutable demo per function. No address or credentials in the input or logs."""
from datetime import datetime, timezone
import os
import time


class Blocked(Exception):
    """Target identity or schedule is inconsistent. Never mutate on this request."""


def check(condition):
    if not condition:
        raise Blocked()


def tags(resource):
    return {t["Key"]: t["Value"] for t in resource.get("Tags", [])}


def stopped(ec2, config):
    result = ec2.describe_instances(InstanceIds=[config["INSTANCE_ID"]])
    instances = [entry for group in result["Reservations"] for entry in group["Instances"]]
    check(len(instances) == 1)
    instance = instances[0]
    check(instance["InstanceId"] == config["INSTANCE_ID"] and tags(instance).get("Stack") == config["STACK"])
    check(any(n["NetworkInterfaceId"] == config["ENI_ID"] and n["Attachment"]["DeviceIndex"] == 0
              for n in instance["NetworkInterfaces"]))
    if instance["State"]["Name"] != "stopped":
        raise RuntimeError("not stopped")


def address(ec2, config):
    result = ec2.describe_addresses(Filters=[{"Name": "allocation-id", "Values": [config["ALLOCATION_ID"]]}])
    entries = result["Addresses"]
    if not entries:
        return None
    check(len(entries) == 1)
    entry = entries[0]
    check(entry["AllocationId"] == config["ALLOCATION_ID"] and entry["Domain"] == "vpc")
    check(tags(entry).get("Stack") == config["STACK"] and tags(entry).get("OwnerInstance") == config["INSTANCE_ID"])
    if entry.get("AssociationId"):
        check(entry.get("InstanceId") == config["INSTANCE_ID"] and entry.get("NetworkInterfaceId") == config["ENI_ID"])
    else:
        check(not entry.get("NetworkInterfaceId") and not entry.get("InstanceId"))
    return entry


def release(ec2, config):
    entry = address(ec2, config)
    if entry is None:
        return "already returned"
    stopped(ec2, config)
    if entry.get("AssociationId"):
        ec2.disassociate_address(AssociationId=entry["AssociationId"])
    # Also covers recovery after an interruption between disassociation and release.
    stopped(ec2, config)
    current = address(ec2, config)
    if current is None:
        return "already returned"
    if current.get("AssociationId"):
        raise RuntimeError("still associated")
    ec2.release_address(AllocationId=config["ALLOCATION_ID"])
    if address(ec2, config) is not None:
        raise RuntimeError("return not confirmed")
    return "returned"


def process(event, config, ec2, sns, now, sleep):
    for attempt in range(3):
        try:
            check(event == {"demo": config["STACK"], "release": config["NOT_BEFORE"]})
            due = datetime.fromisoformat(config["NOT_BEFORE"].replace("Z", "+00:00"))
            check(0 <= (now() - due).total_seconds() <= 900)
            return release(ec2, config)
        except Blocked:
            break
        except Exception:
            if attempt < 2:
                sleep(10)
    # A failed publish must surface as a function error to the independent alarm.
    sns.publish(TopicArn=config["TOPIC"], Message=config["STACK"] + " の停止状態とIP解放結果を手動で確認してください。")
    raise RuntimeError("manual verification required")


def handler(event, context):
    import boto3
    from botocore.config import Config

    options = Config(connect_timeout=2, read_timeout=3, retries={"total_max_attempts": 1})
    return process(event, os.environ, boto3.client("ec2", config=options), boto3.client("sns", config=options),
                   lambda: datetime.now(timezone.utc), time.sleep)
