from trendai_gateway import TrendAIGateway, asc
from trendai_gateway.filters import ListModelAliasesOrderBy

client = TrendAIGateway()


def main() -> None:
    for provider in client.resources.providers.list(top=100):
        print("provider", provider.name, provider.status, provider.models_count)
    for alias in client.resources.model_aliases.list(top=100, order_by=asc(ListModelAliasesOrderBy.NAME)):
        print("alias", alias.name, alias.models_count)
    for model in client.resources.models.list(top=100):
        print("model", model.name, model.provider.id, model.alias.id if model.alias else None, model.enabled)


if __name__ == "__main__":
    main()
