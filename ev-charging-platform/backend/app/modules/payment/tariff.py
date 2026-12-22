from dataclasses import dataclass

WH_PER_KWH = 1000


@dataclass(frozen=True)
class TariffPolicy:
    """Biểu giá cố định: một giá (đồng) cho mỗi kWh, lấy từ cấu hình (xem config.py)."""

    price_per_kwh: int

    def __post_init__(self) -> None:
        if self.price_per_kwh <= 0:
            raise ValueError("Giá mỗi kWh phải lớn hơn 0")

    def fee_for(self, energy_wh: int) -> int:
        """Tiền (đồng) cho `energy_wh` Wh, làm tròn lên đồng; tính bằng số nguyên để không sai số."""
        if energy_wh < 0:
            raise ValueError("Điện năng không được âm")
        return -(-energy_wh * self.price_per_kwh // WH_PER_KWH)  # chia làm tròn lên
