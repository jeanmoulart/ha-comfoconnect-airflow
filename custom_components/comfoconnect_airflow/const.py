"""Constants for the ComfoConnect airflow integration."""

from __future__ import annotations

from datetime import timedelta

from aiocomfoconnect.properties import (
    PROPERTY_FLOW_AWAY,
    PROPERTY_FLOW_HIGH,
    PROPERTY_FLOW_LOW,
    PROPERTY_FLOW_MEDIUM,
    Property,
)

DOMAIN = "comfoconnect_airflow"

# The integration that holds the session with the bridge. This one borrows that session.
PARENT_DOMAIN = "comfoconnect"

CONF_BRIDGE_UUID = "bridge_uuid"

# Like the numbers of the ComfoConnect integration. Each poll is a single request for the four values.
UPDATE_INTERVAL = timedelta(seconds=30)

# The airflow of each fan speed, in m³/h, in the order the unit stores them.
AIRFLOW_PROPERTIES: dict[str, Property] = {
    "airflow_away": PROPERTY_FLOW_AWAY,
    "airflow_low": PROPERTY_FLOW_LOW,
    "airflow_medium": PROPERTY_FLOW_MEDIUM,
    "airflow_high": PROPERTY_FLOW_HIGH,
}
