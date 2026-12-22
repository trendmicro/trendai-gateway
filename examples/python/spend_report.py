from trendai_gateway import TrendAIGateway, usd_from_nano
from trendai_gateway.types import ReportWidget

client = TrendAIGateway()


def main() -> None:
    result = client.reports.query_reports(
        last_days=30,
        widgets=[ReportWidget(id="spendByProvider", dataset="spend", measures=["requests", "costNano"], by=["providerId"])],
    )
    for widget in result.widgets:
        if widget.error:
            print(widget.id, "failed", widget.error)
            continue
        for item in widget.items or []:
            cost = usd_from_nano((item.money_values or {}).get("costNano", "0"))
            print(item.group.get("providerId"), (item.values or {}).get("requests"), f"{cost:.2f} USD")


if __name__ == "__main__":
    main()
