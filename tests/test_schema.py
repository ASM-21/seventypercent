import pandas as pd
import pytest

from seventypercent.schema import SchemaError, frame, validate


def row(**kw):
    base = dict(dataset="t", platform="polymarket", market_id="m", event_id="m", t_obs=pd.Timestamp("2025-01-01"),
                p=0.7, kind="price", money="real", t_resolved=pd.Timestamp("2025-02-01"), days_to_resolution=31.0,
                y=1, provenance="observed")
    base.update(kw)
    return base


def test_a_valid_row_passes():
    validate(frame([row()]))


@pytest.mark.parametrize("bad", [dict(p=1.2), dict(y=2), dict(platform="nowhere"), dict(days_to_resolution=-1.0),
                                 dict(provenance="guessed")])
def test_invalid_rows_are_refused(bad):
    with pytest.raises(SchemaError):
        validate(frame([row(**bad)]))


def test_synthetic_rows_need_explicit_permission():
    df = frame([row(provenance="synthetic")])
    with pytest.raises(SchemaError):
        validate(df)
    validate(df, allow_synthetic=True)


def test_missing_columns_are_refused():
    with pytest.raises(SchemaError):
        frame([{"p": 0.5}])
