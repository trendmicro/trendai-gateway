import OpenAI from "openai";
import { env, gatewayUrl } from "./env.js";

const client = new OpenAI({ baseURL: `${gatewayUrl()}/v1`, apiKey: env("AIGW_VIRTUAL_KEY"), maxRetries: 0 });

function explain(error: InstanceType<typeof OpenAI.APIError>): string {
    const kind = error.code ?? error.type;
    if (error.status === 401) return "The key is missing, wrong, expired or disabled.";
    if (error.status === 403 && kind === "model_disabled") return "The model is turned off. Pick another alias.";
    if (error.status === 403) return "An access rule denies this key the model.";
    if (error.status === 429 && kind === "budget_exceeded") return "The budget that pays has no money left.";
    if (error.status === 429) return "Rate limited. Retry after a pause.";
    if (error.status === 400 && kind === "policy_violation") return "A content policy blocked the request.";
    return "Unexpected gateway error.";
}

try {
    const reply = await client.chat.completions.create({
        model: env("AIGW_MODEL", "chat-default"),
        messages: [{ role: "user", content: "Say hello in five words." }],
    });
    console.log(reply.choices[0]?.message.content);
} catch (error) {
    if (!(error instanceof OpenAI.APIError)) throw error;
    console.error(error.status, error.code ?? error.type, error.requestID);
    console.error(explain(error));
    process.exitCode = 1;
}
