"""In-memory AWS doubles. The boto3 entry point is never invoked."""
from copy import deepcopy
from datetime import datetime, timedelta, timezone
from pathlib import Path
import runpy
import unittest
from unittest.mock import Mock

process = runpy.run_path(str(Path(__file__).resolve().parents[1] / "infra/terraform/demo/release_ip.py"))["process"]
NOW = datetime(2026, 12, 17, 2, 5, tzinfo=timezone.utc)
CONFIG = dict(STACK="mhw-abc123", INSTANCE_ID="host", ALLOCATION_ID="allocation", ENI_ID="nic",
              TOPIC="notice", NOT_BEFORE=NOW.isoformat())
EVENT = dict(demo=CONFIG["STACK"], release=CONFIG["NOT_BEFORE"])


class Client:
    def __init__(self):
        self.calls = []
        self.state = "stopped"
        self.instance = "host"
        self.address = dict(AllocationId="allocation", Domain="vpc", InstanceId="host",
                            AssociationId="association", NetworkInterfaceId="nic",
                            Tags=[dict(Key="Stack", Value=CONFIG["STACK"]), dict(Key="OwnerInstance", Value="host")])

    def describe_addresses(self, *, Filters):
        if Filters != [{"Name": "allocation-id", "Values": ["allocation"]}]:
            raise AssertionError
        self.calls.append("address")
        return {"Addresses": [deepcopy(self.address)] if self.address else []}

    def describe_instances(self, *, InstanceIds):
        if InstanceIds != ["host"]:
            raise AssertionError
        self.calls.append("instance")
        instance = dict(InstanceId=self.instance, State={"Name": self.state}, Tags=[dict(Key="Stack", Value=CONFIG["STACK"])],
                        NetworkInterfaces=[dict(NetworkInterfaceId="nic", Attachment={"DeviceIndex": 0})])
        return {"Reservations": [{"Instances": [instance]}]}

    def disassociate_address(self, *, AssociationId):
        if AssociationId != "association":
            raise AssertionError
        self.calls.append("detach")
        for key in ("InstanceId", "NetworkInterfaceId", "AssociationId"):
            del self.address[key]

    def release_address(self, *, AllocationId):
        if AllocationId != "allocation" or "AssociationId" in self.address:
            raise AssertionError
        self.calls.append("release")
        self.address = None


class ReleaseTests(unittest.TestCase):
    def setUp(self):
        self.ec2, self.sns, self.sleep = Client(), Mock(), Mock()

    def invoke(self, event=EVENT, now=NOW):
        return process(event, CONFIG, self.ec2, self.sns, lambda: now, self.sleep)

    def test_order_and_replay(self):
        self.assertEqual(self.invoke(), "returned")
        self.assertEqual(self.ec2.calls, ["address", "instance", "detach", "instance", "address", "release", "address"])
        self.assertEqual(self.invoke(), "already returned")
        self.assertEqual(self.ec2.calls.count("release"), 1)
        self.sns.publish.assert_not_called()

    def test_not_stopped(self):
        self.ec2.state = "stopping"
        with self.assertRaises(RuntimeError):
            self.invoke()
        self.assertEqual(self.sleep.call_count, 2)
        self.assertNotIn("detach", self.ec2.calls)
        self.sns.publish.assert_called_once()

    def test_wrong_target(self):
        for key in ("AllocationId", "InstanceId", "NetworkInterfaceId", "Domain", "Tags"):
            with self.subTest(key=key):
                self.ec2 = Client()
                self.ec2.address[key] = [] if key == "Tags" else "wrong"
                with self.assertRaises(RuntimeError):
                    self.invoke()
                self.assertEqual(self.ec2.calls, ["address"])
        self.assertEqual(self.sns.publish.call_count, 5)

    def test_wrong_ec2_and_schedule(self):
        self.ec2.instance = "wrong"
        with self.assertRaises(RuntimeError):
            self.invoke()
        self.assertNotIn("detach", self.ec2.calls)
        self.ec2.calls.clear()
        for event, now in (({}, NOW), (EVENT, NOW - timedelta(seconds=1)), (EVENT, NOW + timedelta(minutes=16))):
            with self.assertRaises(RuntimeError):
                self.invoke(event, now)
        self.assertFalse(self.ec2.calls)

    def test_interruption(self):
        original = self.ec2.disassociate_address

        def interrupt(**kwargs):
            original(**kwargs)
            raise TimeoutError

        self.ec2.disassociate_address = interrupt
        self.assertEqual(self.invoke(), "returned")
        self.assertEqual(self.ec2.calls.count("detach"), 1)
        self.assertEqual(self.sleep.call_count, 1)

    def test_restart_or_reassociation(self):
        for action in ("start", "move"):
            self.ec2 = Client()
            original = self.ec2.disassociate_address

            def changed(**kwargs):
                original(**kwargs)
                if action == "start":
                    self.ec2.state = "running"
                else:
                    self.ec2.address.update(InstanceId="other", AssociationId="other", NetworkInterfaceId="other")

            self.ec2.disassociate_address = changed
            with self.assertRaises(RuntimeError):
                self.invoke()
            self.assertNotIn("release", self.ec2.calls)

    def test_lost_release_response(self):
        original = self.ec2.release_address

        def interrupt(**kwargs):
            original(**kwargs)
            raise TimeoutError

        self.ec2.release_address = interrupt
        self.assertEqual(self.invoke(), "already returned")
        self.assertEqual(self.ec2.calls.count("release"), 1)

    def test_unconfirmed_and_notification_failure(self):
        self.ec2.release_address = Mock()
        self.sns.publish.side_effect = TimeoutError
        with self.assertRaises(TimeoutError):
            self.invoke()
        self.assertEqual(self.ec2.release_address.call_count, 3)
        self.assertEqual(self.sleep.call_count, 2)
        self.sns.publish.assert_called_once()


if __name__ == "__main__":
    unittest.main()
