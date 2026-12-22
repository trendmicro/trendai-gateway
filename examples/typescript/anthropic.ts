import Anthropic from "@anthropic-ai/sdk";
import { env, gatewayUrl } from "./env.js";

const client = new Anthropic({ baseURL: gatewayUrl(), apiKey: env("AIGW_VIRTUAL_KEY") });

const reply = await client.messages.create({
    model: env("AIGW_MODEL", "chat-default"),
    max_tokens: 256,
    messages: [{ role: "user", content: "Say hello in five words." }],
});
for (const block of reply.content) {
    if (block.type === "text") console.log(block.text);
}
console.log(reply.usage);
