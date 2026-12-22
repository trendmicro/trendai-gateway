import { TrendAIGateway, formatUsd } from "@trendai/gateway";

const client = new TrendAIGateway();

const result = await client.reports.queryReports({
    lastDays: 30,
    widgets: [
        { id: "byProvider", dataset: "spend", measures: ["costNano"], by: ["providerId"], top: 10 },
        { id: "byDay", dataset: "spend", measures: ["costNano"], bucket: "day" },
    ],
});

for (const widget of result.widgets) {
    if (widget.error) {
        console.error(widget.id, widget.error);
        continue;
    }
    console.log(widget.id);
    for (const item of widget.items ?? []) {
        const group = Object.values(item.group).join(" ") || item.bucketStartDateTime;
        console.log(" ", group, formatUsd(item.moneyValues?.["costNano"] ?? "0"));
    }
}
