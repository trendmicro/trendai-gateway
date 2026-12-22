import OpenAI from "openai";
import { env, gatewayUrl } from "./env.js";

const client = new OpenAI({ baseURL: `${gatewayUrl()}/v1`, apiKey: env("AIGW_VIRTUAL_KEY") });

const stream = await client.chat.completions.create({
    model: env("AIGW_MODEL", "chat-default"),
    messages: [{ role: "user", content: "Count from one to five." }],
    stream: true,
});
for await (const chunk of stream) {
    process.stdout.write(chunk.choices[0]?.delta.content ?? "");
}
process.stdout.write("\n");
