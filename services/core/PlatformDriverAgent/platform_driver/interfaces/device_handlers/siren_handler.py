import logging

from device_handlers.base_handler import BaseDeviceHandler

_log = logging.getLogger(__name__)


class SirenHandler(BaseDeviceHandler):
    """
    SirenHandler

    This handler provides a unified interface for controlling Home Assistant
    siren entities. It follows the same pattern used by the other device
    handlers (LightHandler, SwitchHandler, LockHandler, FanHandler).

    Supported operations:
        - set_state("state", 1)  → turn_on
        - set_state("state", 0)  → turn_off
        - get_state("state")     → returns "on" or "off"
        - get_state("<attribute>") → returns attribute value from HA

    """

    def set_state(self, entity_point: str, value: int) -> None:
        """
        Set the state of the siren.

        Parameters
        ----------
        entity_point : str
            Must be "state". Other values are ignored with a warning.
        value : int
            The desired state:
                0 → turn_off
                1 → turn_on

        Raises
        ------
        ValueError
            If `value` is not 0 or 1.

        Behavior
        --------
        - Translates 0/1 into Home Assistant services "turn_off" / "turn_on".
        - Delegates execution to the shared API layer via self.api.call_service().
        """
        if entity_point != "state":
            _log.warning(
                "SirenHandler: unsupported entity_point '%s'. Only 'state' is supported.",
                entity_point,
            )
            return

        if value not in (0, 1):
            raise ValueError(
                "SirenHandler: 'state' value must be 0 (off) or 1 (on). "
                f"Got: {value!r}"
            )

        service = "turn_on" if value == 1 else "turn_off"

        _log.info(
            "[SIREN] %s → service=%s value=%s",
            self.entity_id,
            service,
            value,
        )

        # Use shared API layer; no direct HTTP requests
        self.api.call_service("siren", service, self.entity_id)

    def get_state(self, entity_point: str):
        """
        Retrieve the current state or attribute of the siren.

        Parameters
        ----------
        entity_point : str
            - "state"          → returns the siren's main HA state ("on", "off")
            - "<attribute>"    → returns the value of the named attribute
                                 (e.g., "battery_level")

        Returns
        -------
        Any or None
            - The HA state string if entity_point == "state"
            - The attribute value if entity_point refers to an attribute
            - None if the attribute is missing

        Behavior
        --------
        - Delegates reading to the shared API layer (self.api.get_state).
        - Mirrors the patterns used by LockHandler, LightHandler, etc.
        """
        state_data = self.api.get_state(self.entity_id) or {}

        if entity_point == "state":
            return state_data.get("state")

        attributes = state_data.get("attributes", {}) or {}
        return attributes.get(entity_point)
