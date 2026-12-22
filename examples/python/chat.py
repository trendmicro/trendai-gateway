import os

from openai import OpenAI

client = OpenAI(base_url=f"{os.environ['AIGW_GATEWAY_URL']}/v1", api_key=os.environ["AIGW_VIRTUAL_KEY"])


def main() -> None:
    reply = client.chat.completions.create(
        model=os.environ.get("AIGW_MODEL", "chat-default"),
        messages=[{"role": "user", "content": "Say hello in five words."}],
    )
    print(reply.choices[0].message.content)
    if reply.usage:
        print(reply.usage.prompt_tokens, reply.usage.completion_tokens)


if __name__ == "__main__":
    main()
