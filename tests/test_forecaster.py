import pytest
from src.forecaster import WorkloadForecaster

def test_forecaster_trending():
    forecaster = WorkloadForecaster(window_minutes=1) # 60 seconds window
    
    # Base timestamp
    start = 1000.0
    
    # Record signatures in the previous window (1000 - 1060s)
    # sig1 appears once
    forecaster.record("sig1", timestamp=start + 5)
    
    # Record signatures in the current window (1060 - 1120s)
    # sig1 appears 4 times (surging!)
    forecaster.record("sig1", timestamp=start + 65)
    forecaster.record("sig1", timestamp=start + 70)
    forecaster.record("sig1", timestamp=start + 75)
    forecaster.record("sig1", timestamp=start + 80)
    
    # sig2 appears 2 times (rising)
    forecaster.record("sig2", timestamp=start + 85)
    forecaster.record("sig2", timestamp=start + 90)

    # Check trending at now = start + 120s
    trending = forecaster.get_trending(top_n=5, now=start + 120)
    
    assert len(trending) >= 2
    
    # sig1 should be at the top and Surge
    sig1_stat = [t for t in trending if t["signature"] == "sig1"][0]
    assert sig1_stat["trend"] in ["surging", "rising"]
    
    stats = forecaster.get_window_stats(now=start + 120)
    assert stats["total_queries"] == 6  # sig1 (4) + sig2 (2) in current window
    assert stats["unique_signatures"] == 2
