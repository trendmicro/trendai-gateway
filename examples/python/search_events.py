from datetime import datetime, timedelta, timezone

from trendai_gateway import TrendAIGateway, fetch_event_content
from trendai_gateway.types import EventTimeRange

client = TrendAIGateway()


def main() -> None:
    result = client.events.search_events(
        dataset="activity",
        time_range=EventTimeRange(start_date_time=datetime.now(timezone.utc) - timedelta(days=1)),
        filter="subtype eq 'llm_call' and outcome eq 'deny'",
        select=["id", "eventDateTime", "callerId", "modelName"],
        order_by="eventDateTime desc",
        limit=20,
    )
    ids: list[str] = []
    for row in result.rows:
        print(row.get("eventDateTime"), row.get("callerId"), row.get("modelName"))
        ids.append(str(row["id"]))
    if not ids:
        return
    content = fetch_event_content(client, ids)
    for event in content.events:
        for ref in event.refs:
            body = content.bodies.get(ref.hash)
            if body is not None and body.state == "raw":
                print(event.id, ref.role, body.body)


if __name__ == "__main__":
    main()
