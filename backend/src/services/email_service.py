import boto3

from common.config import config
from common.logging_config import setup_logging

logger = setup_logging(__name__)


class EmailService:
    def __init__(self):
        self.client = boto3.client("ses", region_name=config.aws_region)
        self.sender = config.ses_sender_email

    def send_email(
        self,
        to: str | list[str],
        subject: str,
        body: str,
        html_body: str | None = None,
    ) -> dict | None:
        """Send an email via SES."""
        if not self.sender:
            logger.warning("SES sender email not configured, skipping email send")
            return None

        if isinstance(to, str):
            to = [to]

        try:
            message_body = {"Text": {"Data": body, "Charset": "UTF-8"}}
            if html_body:
                message_body["Html"] = {"Data": html_body, "Charset": "UTF-8"}

            response = self.client.send_email(
                Source=self.sender,
                Destination={"ToAddresses": to},
                Message={
                    "Subject": {"Data": subject, "Charset": "UTF-8"},
                    "Body": message_body,
                },
            )
            logger.info(f"Email sent to {to}, MessageId: {response['MessageId']}")
            return response
        except Exception:
            logger.exception(f"Failed to send email to {to}")
            return None
