import { TrendAIGateway, asc, ListModelAliasesOrderBy } from "@trendai/gateway";

const client = new TrendAIGateway();

const aliases = client.resources.modelAliases.list({ orderBy: asc(ListModelAliasesOrderBy.name) });
console.log(`${await aliases.total()} aliases`);
for await (const alias of aliases) {
    console.log(alias.name, alias.description ?? "");
}

for await (const model of client.resources.models.list({ filter: { enabled: { eq: true } } })) {
    console.log(model.provider.id, model.name, model.alias?.id ?? "-");
}

for await (const provider of client.resources.providers.list()) {
    console.log(provider.name, provider.provider, provider.status ?? "unknown");
}
