import os

from openai import OpenAI

client = OpenAI(base_url=f"{os.environ['AIGW_GATEWAY_URL']}/v1", api_key=os.environ["AIGW_VIRTUAL_KEY"])


def main() -> None:
    stream = client.chat.completions.create(
        model=os.environ.get("AIGW_MODEL", "chat-default"),
        messages=[{"role": "user", "content": "Count from one to five."}],
        stream=True,
    )
    for chunk in stream:
        if chunk.choices and chunk.choices[0].delta.content:
            print(chunk.choices[0].delta.content, end="", flush=True)
    print()


if __name__ == "__main__":
    main()
