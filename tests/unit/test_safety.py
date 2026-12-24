from backend.models.entities import ThresholdConfiguration


def test_critical_threshold_selection():
    threshold = ThresholdConfiguration(pm25_warning=60, pm25_high=90, pm25_critical=125)
    assert 124 < threshold.pm25_critical
    assert 126 >= threshold.pm25_critical
