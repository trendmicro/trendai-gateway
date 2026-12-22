import os

from trendai_gateway import TrendAIGateway, nano_from_usd, usd_from_nano
from trendai_gateway.types import RuleAllocation, Selector, SelectorClause

client = TrendAIGateway()


def main() -> None:
    rule = client.budget_rules.create(
        name="Support bot monthly allowance",
        selector=Selector(clauses=[SelectorClause(kind="project", ref=os.environ["AIGW_PROJECT_ID"])]),
        allocation=RuleAllocation(amount=nano_from_usd(50), every="month"),
    )
    print("rule", rule.id, rule.status)
    for budget in client.budgets.list(top=20):
        figures = budget.figures
        if figures:
            print(budget.name, "spent", usd_from_nano(figures.spent), "available", usd_from_nano(figures.available))


if __name__ == "__main__":
    main()
