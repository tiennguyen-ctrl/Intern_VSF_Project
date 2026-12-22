import pytest

from app.modules.payment.tariff import TariffPolicy

TARIFF = TariffPolicy(price_per_kwh=3_500)


@pytest.mark.parametrize("energy_wh,fee", [
    (0, 0),
    (1_000, 3_500),  # đúng 1 kWh
    (10_000, 35_000),
    (12_345, 43_208),  # 43.207,5 làm tròn lên
    (1, 4),  # 3,5 làm tròn lên: phiên rất ngắn vẫn tính tối thiểu một đồng lẻ
    (2_000_000, 7_000_000),  # số lớn vẫn chính xác (không dùng số thực)
])
def test_fee_is_the_price_times_kwh_rounded_up_to_whole_dong(energy_wh, fee):
    assert TARIFF.fee_for(energy_wh) == fee


def test_negative_energy_is_rejected():
    with pytest.raises(ValueError):
        TARIFF.fee_for(-1)


@pytest.mark.parametrize("price", [0, -3_500])
def test_price_must_be_positive(price):
    with pytest.raises(ValueError):
        TariffPolicy(price)


def test_a_different_price_changes_the_fee():
    assert TariffPolicy(price_per_kwh=4_000).fee_for(10_000) == 40_000
