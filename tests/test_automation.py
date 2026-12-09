import contextlib
import io
import json
import sys
import tempfile
import unittest
from datetime import datetime
from pathlib import Path
from unittest.mock import Mock, patch

import aws_inventory
import cpu_alarm_lambda
import ec2_scheduler
import s3_backup


class S3BackupTests(unittest.TestCase):
    def make_files(self, root):
        (root / "app.py").write_text("print('safe')", encoding="utf-8")
        (root / ".env").write_text("TOKEN=do-not-upload", encoding="utf-8")
        (root / "private").mkdir()
        (root / "private" / "id_rsa").write_text("private", encoding="utf-8")
        (root / ".aws").mkdir()
        (root / ".aws" / "credentials").write_text("secret", encoding="utf-8")

    @patch("s3_backup.boto3.client")
    def test_preview_excludes_common_secret_paths_without_aws_calls(self, client):
        with tempfile.TemporaryDirectory() as temp_dir:
            root = Path(temp_dir)
            self.make_files(root)
            output = io.StringIO()
            with contextlib.redirect_stdout(output):
                s3_backup.backup_folder_to_s3(root, "example-bucket")
        client.assert_not_called()
        self.assertIn("+ app.py", output.getvalue())
        self.assertNotIn("+ .env", output.getvalue())
        self.assertIn("Files excluded", output.getvalue())

    @patch("s3_backup.boto3.client")
    def test_wrong_upload_confirmation_makes_no_aws_calls(self, client):
        with tempfile.TemporaryDirectory() as temp_dir:
            root = Path(temp_dir)
            self.make_files(root)
            s3_backup.backup_folder_to_s3(
                root,
                "example-bucket",
                apply=True,
                input_fn=lambda _prompt: "NO",
            )
        client.assert_not_called()

    @patch("s3_backup.boto3.client")
    def test_confirmed_upload_sends_only_selected_files(self, create_client):
        s3 = Mock()
        create_client.return_value = s3
        with tempfile.TemporaryDirectory() as temp_dir:
            root = Path(temp_dir)
            self.make_files(root)
            count = s3_backup.backup_folder_to_s3(
                root,
                "example-bucket",
                apply=True,
                input_fn=lambda _prompt: "UPLOAD example-bucket",
            )
        self.assertEqual(count, 1)
        s3.upload_file.assert_called_once()
        uploaded_path, bucket, _key = s3.upload_file.call_args.args
        self.assertTrue(uploaded_path.endswith("app.py"))
        self.assertEqual(bucket, "example-bucket")


class ECSchedulerTests(unittest.TestCase):
    def make_ec2_client(self, state):
        client = Mock()
        client.describe_instances.return_value = {
            "Reservations": [{
                "Instances": [{
                    "InstanceId": "i-11111111111111111",
                    "InstanceType": "t3.micro",
                    "State": {"Name": state},
                    "Tags": [{"Key": "Name", "Value": "example-instance"}],
                }]
            }]
        }
        client.start_instances.return_value = {"StartingInstances": []}
        client.stop_instances.return_value = {"StoppingInstances": []}
        return client

    @patch("ec2_scheduler.boto3.client")
    def test_stop_preview_does_not_change_instance_state(self, create_client):
        ec2 = self.make_ec2_client("running")
        create_client.return_value = ec2
        with patch.object(sys, "argv", ["ec2_scheduler.py", "stop"]):
            ec2_scheduler.main()
        ec2.stop_instances.assert_not_called()
        ec2.start_instances.assert_not_called()

    @patch("ec2_scheduler.boto3.client")
    def test_wrong_confirmation_does_not_change_instance_state(self, create_client):
        ec2 = self.make_ec2_client("running")
        create_client.return_value = ec2
        with patch.object(sys, "argv", ["ec2_scheduler.py", "stop", "--apply"]):
            with patch("builtins.input", return_value="STOP wrong-id"):
                ec2_scheduler.main()
        ec2.stop_instances.assert_not_called()

    @patch("ec2_scheduler.boto3.client")
    def test_exact_confirmation_targets_only_previewed_ids(self, create_client):
        ec2 = self.make_ec2_client("running")
        create_client.return_value = ec2
        with patch.object(sys, "argv", ["ec2_scheduler.py", "stop", "--apply"]):
            with patch(
                "builtins.input",
                return_value="STOP i-11111111111111111",
            ):
                ec2_scheduler.main()
        ec2.stop_instances.assert_called_once_with(
            InstanceIds=["i-11111111111111111"]
        )


class InventoryTests(unittest.TestCase):
    @patch("aws_inventory.boto3.client")
    def test_ec2_inventory_uses_requested_region_and_formats_records(self, create_client):
        ec2 = Mock()
        ec2.describe_instances.return_value = {
            "Reservations": [{
                "Instances": [{
                    "InstanceId": "i-11111111111111111",
                    "InstanceType": "t3.micro",
                    "State": {"Name": "running"},
                    "Tags": [{"Key": "Name", "Value": "example-instance"}],
                    "LaunchTime": datetime(2026, 1, 1, 12, 0),
                }]
            }]
        }
        create_client.return_value = ec2
        rows = aws_inventory.get_ec2_inventory("eu-west-1")
        create_client.assert_called_once_with("ec2", region_name="eu-west-1")
        self.assertEqual(rows[0]["Name"], "example-instance")
        self.assertEqual(rows[0]["LaunchTime"], "2026-01-01 12:00")

    @patch("aws_inventory.get_rds_inventory", return_value=[])
    @patch("aws_inventory.get_s3_inventory", return_value=[])
    @patch("aws_inventory.get_ec2_inventory", return_value=[])
    def test_default_run_does_not_write_over_tracked_sample(
        self, _ec2, _s3, _rds
    ):
        with patch.object(aws_inventory.Path, "write_text") as write_text:
            aws_inventory.main([])
        write_text.assert_not_called()

    def test_cli_refuses_tracked_sample_as_output(self):
        sample = Path(aws_inventory.__file__).with_name("inventory_report.json")
        with self.assertRaises(SystemExit):
            aws_inventory.main(["--output", str(sample)])


class LambdaHandlerTests(unittest.TestCase):
    def test_sns_alarm_event_logs_fields_without_aws_calls(self):
        event = {
            "Records": [{
                "EventSource": "aws:sns",
                "Sns": {
                    "Message": json.dumps({
                        "AlarmName": "example-cpu-alarm",
                        "NewStateValue": "ALARM",
                        "NewStateReason": "CPU above threshold",
                    })
                },
            }]
        }
        output = io.StringIO()
        with contextlib.redirect_stdout(output):
            result = cpu_alarm_lambda.lambda_handler(event, None)
        self.assertEqual(result["statusCode"], 200)
        self.assertIn("example-cpu-alarm", output.getvalue())
        self.assertIn("ALARM", output.getvalue())


if __name__ == "__main__":
    unittest.main()
