from maxio.tiers import BELOW, tier_for


def test_8gb_card_reading_slightly_under_is_still_8gb_tier():
    assert tier_for(7.98).gb == 8


def test_edges():
    assert tier_for(4) is BELOW
    assert tier_for(0) is BELOW
    assert tier_for(6).gb == 6
    assert tier_for(11.9).gb == 12
    assert tier_for(48).gb == 24
