import OpenAI from "openai";
import { TrendAIGateway } from "@trendai/gateway";
import { env, gatewayUrl } from "./env.js";

const admin = new TrendAIGateway();
const organizationId = env("AIGW_ORGANIZATION_ID");

const project = await admin.identity.projects.create({
    organizationId,
    name: "Support assistant",
    description: "Customer support chat app",
});
const projectId = project.id;

const identity = await admin.identity.identities.create({
    type: "service_account",
    displayName: "support-assistant",
    organizationIds: [organizationId],
    projectIds: [projectId],
});
const identityId = identity.id;

const minted = await admin.identity.virtualKeys.create({
    identityId,
    keyAlias: "support-assistant-prod",
    description: "Support assistant production key",
});
console.log("project", projectId, "identity", identityId, "key", minted.virtualKey.id);

const client = new OpenAI({ baseURL: `${gatewayUrl()}/v1`, apiKey: minted.token });
let reply;
for (let attempt = 0; ; attempt++) {
    try {
        reply = await client.chat.completions.create({
            model: env("AIGW_MODEL", "chat-default"),
            messages: [{ role: "user", content: "Say hello in five words." }],
        });
        break;
    } catch (error) {
        if (!(error instanceof OpenAI.AuthenticationError) || attempt === 9) throw error;
        await new Promise((resolve) => setTimeout(resolve, 1000));
    }
}
console.log(reply.choices[0]?.message.content);
