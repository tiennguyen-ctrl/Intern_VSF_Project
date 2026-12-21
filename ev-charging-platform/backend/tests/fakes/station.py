from app.modules.station.models import FreePort


class InMemoryStationRepository:
    def __init__(self, ports: list[FreePort] | None = None) -> None:
        self.ports = ports or []

    async def list_free_ports(self) -> list[FreePort]:
        return self.ports
