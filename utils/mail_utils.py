import logging
import threading
from email.mime.image import MIMEImage

from django.conf import settings
from django.core.mail import EmailMultiAlternatives
from django.template.loader import render_to_string
from PIL import Image

logger = logging.getLogger(__name__)


class EmailSender(threading.Thread):
    """
    Class that handles email sending in a separate thread.
    It supports HTML content, attachments, and other email configurations.
    """

    def __init__(
        self,
        subject,
        body,
        from_email,
        recipient_list,
        fail_silently,
        html_content,
        image_file=None,
        bcc_list=None,
        cc_list=None,
    ):
        super().__init__()
        self.subject = subject
        self.body = body
        self.from_email = from_email
        self.recipient_list = recipient_list
        self.fail_silently = fail_silently
        self.html_content = html_content
        self.image_file = image_file
        self.bcc_list = bcc_list
        self.cc_list = cc_list

    def run(self):
        """
        This method runs in a separate thread to send the email.
        """
        try:
            msg = EmailMultiAlternatives(
                subject=self.subject,
                body=self.body,
                from_email=self.from_email,
                to=self.recipient_list,
                bcc=self.bcc_list,
                cc=self.cc_list,
            )

            if self.html_content:
                msg.mixed_subtype = "related"
                msg.attach_alternative(self.html_content, "text/html")

                if self.image_file:
                    self._attach_image(msg)

            msg.send(fail_silently=self.fail_silently)
            logger.info("Email sent successfully.")

        except Exception as e:
            logger.exception("Error occurred while sending email.")
            if not self.fail_silently:
                raise e

    def _attach_image(self, msg):
        """
        Attaches an image to the email, if provided.
        """
        try:
            im = Image.open(self.image_file)
            filename = self.image_file.path
            image_name = f"logo_png.{im.format.lower()}"
            with open(filename, "rb") as image_file:
                msg_image = MIMEImage(image_file.read(), _subtype=im.format.lower())
                msg_image.add_header("Content-ID", f"<{image_name}>")
                msg.attach(msg_image)
        except Exception as e:
            logger.exception("Error occurred while attaching image.")
            raise e


class MailUtil:
    """
    Utility class for sending emails with or without HTML content.
    """

    @staticmethod
    def send_html_email(
        template_name,
        subject,
        to_list,
        request,
        context_dict,
        bcc_list=None,
        image_file=None,
        cc_list=None,
    ):
        """
        Sends an HTML email asynchronously.
        """
        try:
            html_content = render_to_string(
                template_name, context=context_dict, request=request
            )
            from_email = settings.SYSTEM_DEFAULT_FROM_EMAIL

            # Start the email sending process in a separate thread
            EmailSender(
                subject=subject,
                body=html_content,
                from_email=from_email,
                recipient_list=to_list,
                fail_silently=False,
                html_content=html_content,
                image_file=image_file,
                bcc_list=bcc_list,
                cc_list=cc_list,
            ).start()

            logger.info("Mail sent successfully.")
        except Exception as e:
            logger.exception("Error sending HTML email.")
            raise e

    @staticmethod
    def send_plain_email(
        content,
        subject,
        to_list,
        bcc_list=None,
        fail_silently=False,
        image_file=None,
        cc_list=None,
        html_content=None,
    ):
        """
        Sends a plain text email asynchronously.
        """
        try:
            from_email = settings.SYSTEM_DEFAULT_FROM_EMAIL

            # Start the email sending process in a separate thread
            EmailSender(
                subject=subject,
                body=content,
                from_email=from_email,
                recipient_list=to_list,
                fail_silently=fail_silently,
                html_content=html_content,
                image_file=image_file,
                bcc_list=bcc_list,
                cc_list=cc_list,
            ).start()
            print("Plain mail sent successfully.")

            logger.info("Plain mail sent successfully.")
        except Exception as e:
            logger.exception("Error sending plain email.")
            raise e
            if not fail_silently:
                raise e


# --------------------usage------
# from utils.mail_utils import MailUtil

# MailUtil.send_html_email(
#     template_name="email_template.html",
#     subject="Test Email Subject",
#     to_list=["recipient@example.com"],
#     request=request,
#     context_dict={"key": "value"},
#     bcc_list=["bcc@example.com"],
#     image_file="path_to_image.png",
#     cc_list=["cc@example.com"]
# )
# MailUtil.send_plain_email(
#     content="This is the plain text email body",
#     subject="Test Plain Text Subject",
#     to_list=["recipient@example.com"],
#     bcc_list=["bcc@example.com"],
#     image_file="path_to_image.png",
#     cc_list=["cc@example.com"]
# )
