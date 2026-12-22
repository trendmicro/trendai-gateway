import os

import openai
from openai import OpenAI

client = OpenAI(base_url=f"{os.environ['AIGW_GATEWAY_URL']}/v1", api_key=os.environ["AIGW_VIRTUAL_KEY"], max_retries=0)


def reason(error: openai.APIStatusError) -> str:
    return str(getattr(error, "code", None) or getattr(error, "type", None) or "unknown")


def ask(prompt: str) -> None:
    try:
        reply = client.chat.completions.create(
            model=os.environ.get("AIGW_MODEL", "chat-default"),
            messages=[{"role": "user", "content": prompt}],
        )
        print(reply.choices[0].message.content)
    except openai.AuthenticationError:
        print("401: the virtual key is wrong, expired, deactivated or deleted")
    except openai.PermissionDeniedError as error:
        code = reason(error)
        if code == "model_disabled":
            print("403 model_disabled: the model is turned off")
        else:
            print(f"403 {code}: an access rule denies this key the model, {error.message}")
    except openai.RateLimitError as error:
        wait = error.response.headers.get("Retry-After")
        print(f"429 {reason(error)}: out of budget or over a schedule limit, retry after {wait}s")
    except openai.BadRequestError as error:
        if reason(error) == "policy_violation":
            print(f"400 policy_violation: {error.message}")
        else:
            raise
    except openai.APIConnectionError as error:
        print(f"cannot reach the gateway: {error}")


def main() -> None:
    ask("Say hello in five words.")


if __name__ == "__main__":
    main()
