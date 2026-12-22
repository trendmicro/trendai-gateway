import OpenAI from "openai";
import { env, gatewayUrl } from "./env.js";

const client = new OpenAI({ baseURL: `${gatewayUrl()}/v1`, apiKey: env("AIGW_VIRTUAL_KEY") });

const reply = await client.chat.completions.create({
    model: env("AIGW_MODEL", "chat-default"),
    messages: [{ role: "user", content: "Say hello in five words." }],
});
console.log(reply.choices[0]?.message.content);
console.log(reply.usage);
