import os

import anthropic

client = anthropic.Anthropic(base_url=os.environ["AIGW_GATEWAY_URL"], api_key=os.environ["AIGW_VIRTUAL_KEY"])


def main() -> None:
    reply = client.messages.create(
        model=os.environ.get("AIGW_MODEL", "chat-default"),
        max_tokens=256,
        messages=[{"role": "user", "content": "Say hello in five words."}],
    )
    for block in reply.content:
        if block.type == "text":
            print(block.text)


if __name__ == "__main__":
    main()
