import os
import secrets
import time
from datetime import datetime, timedelta, timezone

import openai
from openai import OpenAI

from trendai_gateway import TrendAIGateway

admin = TrendAIGateway()


def main() -> None:
    suffix = secrets.token_hex(3)
    project = admin.identity.projects.create(
        organization_id=os.environ["AIGW_ORGANIZATION_ID"],
        name=f"support-bot-{suffix}",
        description="Customer support assistant",
    )
    identity = admin.identity.identities.create(
        type="service_account",
        display_name=f"support-bot-{suffix}",
        organization_ids=[os.environ["AIGW_ORGANIZATION_ID"]],
        project_ids=[project.id],
    )
    minted = admin.identity.virtual_keys.create(
        identity_id=identity.id,
        key_alias=f"support-bot-{suffix}-prod",
        env="prod",
        expires_date_time=datetime.now(timezone.utc) + timedelta(days=90),
    )
    print("project", project.id, "identity", identity.id, "key", minted.virtual_key.id)

    app = OpenAI(base_url=f"{os.environ['AIGW_GATEWAY_URL']}/v1", api_key=minted.token)

    def hello() -> str:
        reply = app.chat.completions.create(
            model=os.environ.get("AIGW_MODEL", "chat-default"),
            messages=[{"role": "user", "content": "Say hello in five words."}],
        )
        return reply.choices[0].message.content or ""

    for _ in range(9):
        try:
            print(hello())
            return
        except openai.AuthenticationError:
            time.sleep(1)
    print(hello())


if __name__ == "__main__":
    main()
