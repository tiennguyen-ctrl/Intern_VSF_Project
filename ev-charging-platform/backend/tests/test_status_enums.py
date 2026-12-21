import re

from app.db import SCHEMA
from app.modules.device.models import ConnectionState, ConnectorState


def test_connection_states_match_the_check_constraint_in_schema():
    check = re.search(r"connection\s+TEXT.*?CHECK \(connection IN \((.*?)\)\)", SCHEMA, re.S)
    assert set(re.findall(r"'(\w+)'", check.group(1))) == {state.value for state in ConnectionState}


def test_connector_states_use_the_ocpp_names():
    assert ConnectorState.AVAILABLE == "Available"
    assert ConnectorState.UNAVAILABLE == "Unavailable"
    assert ConnectorState.SUSPENDED_EVSE == "SuspendedEVSE"
