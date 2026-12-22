from datetime import datetime, timedelta, timezone

from trendai_gateway import TrendAIGateway
from trendai_gateway.types import EventTimeRange

client = TrendAIGateway()


def main() -> None:
    for binding in client.identity.role_bindings.list(top=50):
        print("binding", binding.id, binding.role.id, binding.scope.type)
    audit = client.events.search_events(
        dataset="audit",
        time_range=EventTimeRange(start_date_time=datetime.now(timezone.utc) - timedelta(days=7)),
        limit=20,
    )
    for row in audit.rows:
        print(row)


if __name__ == "__main__":
    main()
