import re

from slack_bolt import App
from .sample_message import pnc_response


def register(app: App):
    app.message(re.compile(r".*"))(pnc_response)
