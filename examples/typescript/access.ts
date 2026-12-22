import { TrendAIGateway } from "@trendai/gateway";

const client = new TrendAIGateway();

const roles = new Map<string, string>();
for await (const role of client.identity.roles.list()) {
    roles.set(role.id, role.name);
}

for await (const binding of client.identity.roleBindings.list()) {
    const principals = binding.principals.map((p) => p.type).join(", ");
    console.log(roles.get(binding.role.id) ?? binding.role.id, "->", principals, "at", binding.scope.type);
}
