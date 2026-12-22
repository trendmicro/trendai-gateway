import { TrendAIGateway, fetchEventContent } from "@trendai/gateway";

const client = new TrendAIGateway();

const found = await client.events.searchEvents({
    dataset: "activity",
    timeRange: { startDateTime: new Date(Date.now() - 24 * 3600 * 1000).toISOString() },
    filter: "subtype eq 'llm_call' and outcome eq 'deny'",
    select: ["id", "eventDateTime", "callerName", "modelName"],
    limit: 20,
});
for (const row of found.rows) {
    console.log(row["eventDateTime"], row["callerName"], row["modelName"], row["id"]);
}

const ids = found.rows.map((row) => String(row["id"]));
const content = await fetchEventContent(client, ids);
for (const event of content.events) {
    for (const ref of event.refs) {
        const body = content.bodies[ref.hash];
        if (body?.state === "raw") console.log(event.id, ref.role, body.body);
    }
}
