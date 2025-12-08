.. _HomeAssistant-Driver:

Home Assistant Driver
=====================

The Home Assistant driver enables VOLTTRON to read any data point from any Home Assistant controlled device.
Originally, control (write access) was supported only for lights (state and brightness) and thermostats (state and
temperature). As of the 2025 update, write-access support has been extended to additional Home Assistant devices,
including fans, covers, locks, and switches. These devices can now be controlled via the platform driver just like
lights and thermostats.

The following diagram shows interaction between platform driver agent and home assistant driver.

.. mermaid::

   sequenceDiagram
       HomeAssistant Driver->>HomeAssistant: Retrieve Entity Data (REST API)
       HomeAssistant-->>HomeAssistant Driver: Entity Data (Status Code: 200)
       HomeAssistant Driver->>PlatformDriverAgent: Publish Entity Data
       PlatformDriverAgent->>Controller Agent: Publish Entity Data

       Controller Agent->>HomeAssistant Driver: Instruct to Turn Off Light
       HomeAssistant Driver->>HomeAssistant: Send Turn Off Light Command (REST API)
       HomeAssistant-->>HomeAssistant Driver: Command Acknowledgement (Status Code: 200)

Extended write-access support
-----------------------------

With the extended implementation, the Home Assistant driver now supports write access to multiple types
of devices. The table below summarizes the currently supported device categories and the typical writable fields.

======================  =======================================  ==========================================
Device Type             Typical Writable Fields                   Example Usage
======================  =======================================  ==========================================
light                   state, brightness                        on/off, dimming (0–255)
thermostat              mode, temperature                        heat/cool/auto, setpoint temperature
fan                     state, percentage                        on/off, fan speed 0–100 %
cover                   state enum                               open/close/stop
lock                    state enum                               lock/unlock
switch                  state                                    on/off switching of loads
======================  =======================================  ==========================================

Pre-requisites
--------------

Before proceeding, find your Home Assistant IP address and long-lived access token from
`here <https://developers.home-assistant.io/docs/auth_api/#long-lived-access-token>`_.

Clone the repository, start volttron, install the listener agent, and the platform driver agent.

- `Listener agent <https://volttron.readthedocs.io/en/main/introduction/platform-install.html#installing-and-running-agents>`_
- `Platform driver agent <https://volttron.readthedocs.io/en/main/agent-framework/core-service-agents/platform-driver/platform-driver-agent.html?highlight=platform%20driver%20isntall#configuring-the-platform-driver>`_

Configuration
--------------

After cloning, generate configuration files. Each device requires one device configuration file and one registry file.
Ensure your ``registry_config`` parameter in your device configuration file links to the correct registry config name in the
config store. For more details on how the VOLTTRON platform driver agent works with the configuration store see
`Platform driver configuration <https://volttron.readthedocs.io/en/main/agent-framework/driver-framework/platform-driver/platform-driver.html#configuration-and-installation>`_.

Examples for lights, thermostats, and the newly supported devices (fans, covers, locks, and switches) are provided below.

Device configuration
++++++++++++++++++++

The device configuration file contains the connection details to your Home Assistant instance and sets
``driver_type`` to ``"home_assistant"``:

.. code-block:: json

   {
       "driver_config": {
           "ip_address": "Your Home Assistant IP",
           "access_token": "Your Home Assistant Access Token",
           "port": "Your Port"
       },
       "driver_type": "home_assistant",
       "registry_config": "config://light.example.json",
       "interval": 30,
       "timezone": "UTC"
   }

Registry Configuration
++++++++++++++++++++++

A registry file can contain one single device and its attributes or a logical group of devices and their
attributes. Each entry should include the full entity id of the device, including but not limited to Home Assistant
provided prefixes such as ``"light."``, ``"climate."``, ``"fan."``, ``"cover."``, ``"lock."``, or ``"switch."``.
The driver uses these prefixes to interpret the underlying entity type and map states to appropriate data types.

Originally, the driver could only control lights and thermostats but could get data from all devices controlled by
Home Assistant. With the extended implementation in this project, the driver can now also write to fans, covers,
locks, and switches, while still being able to read data from any Home Assistant device.

Each entry in a registry file should also have an ``"Entity Point"`` and a unique value for ``"Volttron Point Name"``.
The ``"Entity ID"`` maps to the device instance, the ``"Entity Point"`` extracts the attribute or state, and
``"Volttron Point Name"`` determines the name of that point as it appears in VOLTTRON.

Attributes can be located in the Developer Tools in the Home Assistant GUI.

.. image:: home-assistant.png

Example Light Registry
************************

Below is an example file named ``light.example.json`` which has attributes of a single light instance with entity
id ``"light.example"``:

.. code-block:: json

   [
       {
           "Entity ID": "light.example",
           "Entity Point": "state",
           "Volttron Point Name": "light_state",
           "Units": "On / Off",
           "Units Details": "on/off",
           "Writable": true,
           "Starting Value": true,
           "Type": "boolean",
           "Notes": "lights hallway"
       },
       {
           "Entity ID": "light.example",
           "Entity Point": "brightness",
           "Volttron Point Name": "light_brightness",
           "Units": "int",
           "Units Details": "light level",
           "Writable": true,
           "Starting Value": 0,
           "Type": "int",
           "Notes": "brightness control, 0 - 255"
       }
   ]

.. note::

   When using a single registry file to represent a logical group of multiple physical entities, make sure the
   ``"Volttron Point Name"`` is unique within a single registry file.

   For example, if a registry file contains entities with
   id ``"light.instance1"`` and ``"light.instance2"`` the entry for the attribute brightness for these two light
   instances could have ``"Volttron Point Name"`` as ``"light1/brightness"`` and ``"light2/brightness"`` respectively.
   This would ensure that data is posted to unique topic names and brightness data from light1 is not overwritten
   by light2 or vice-versa.

Example Thermostat Registry
***************************

For thermostats, the state is converted into numbers as follows: ``"0: Off, 2: heat, 3: Cool, 4: Auto"``.

.. code-block:: json

   [
       {
           "Entity ID": "climate.my_thermostat",
           "Entity Point": "state",
           "Volttron Point Name": "thermostat_state",
           "Units": "Enumeration",
           "Units Details": "0: Off, 2: heat, 3: Cool, 4: Auto",
           "Writable": true,
           "Starting Value": 1,
           "Type": "int",
           "Notes": "Mode of the thermostat"
       },
       {
           "Entity ID": "climate.my_thermostat",
           "Entity Point": "current_temperature",
           "Volttron Point Name": "volttron_current_temperature",
           "Units": "F",
           "Units Details": "Current Ambient Temperature",
           "Writable": true,
           "Starting Value": 72,
           "Type": "float",
           "Notes": "Current temperature reading"
       },
       {
           "Entity ID": "climate.my_thermostat",
           "Entity Point": "temperature",
           "Volttron Point Name": "set_temperature",
           "Units": "F",
           "Units Details": "Desired Temperature",
           "Writable": true,
           "Starting Value": 75,
           "Type": "float",
           "Notes": "Target Temp"
       }
   ]

Example Cover Registry
***************************

The following example shows how to represent a cover device, such as a living room window shade. The state is
encoded as an integer enumeration: ``"0: close, 1: open, 2: stop"``.

.. code-block:: json

   [
       {
           "Entity ID": "cover.living_room_window",
           "Entity Point": "state",
           "Volttron Point Name": "cover_state",
           "Units": "0:close,1:open,2:stop",
           "Writable": true,
           "Starting Value": 0,
           "Type": "int"
       }
   ]

Example Fan Registry
***************************

The following example shows how to represent a ceiling fan with an on/off state and a percentage-based speed.

.. code-block:: json

   [
       {
           "Entity ID": "fan.ceiling_fan",
           "Entity Point": "state",
           "Volttron Point Name": "fan_state",
           "Units": "On / Off",
           "Writable": true,
           "Starting Value": 0,
           "Type": "int"
       },
       {
           "Entity ID": "fan.ceiling_fan",
           "Entity Point": "percentage",
           "Volttron Point Name": "fan_percentage",
           "Units": "0-100",
           "Writable": true,
           "Starting Value": 0,
           "Type": "int"
       }
   ]

Example Lock Registry
***************************

The following example shows how to represent a front door lock device. The state is encoded as
``"0: unlocked, 1: locked"``.

.. code-block:: json

   [
       {
           "Entity ID": "lock.front_door",
           "Entity Point": "state",
           "Volttron Point Name": "lock_state",
           "Units": "0:unlocked,1:locked",
           "Writable": true,
           "Starting Value": 0,
           "Type": "int"
       }
   ]

Example Switch Registry
***************************

The following example shows how to represent a simple on/off switch, for example decorative lights.

.. code-block:: json

   [
       {
           "Entity ID": "switch.decorative_lights",
           "Entity Point": "state",
           "Volttron Point Name": "switch_state",
           "Units": "On / Off",
           "Writable": true,
           "Starting Value": 0,
           "Type": "int"
       }
   ]

Sending Write Commands to Home Assistant Devices
************************************************

From the perspective of another VOLTTRON agent (for example, a controller agent), write commands are
issued to Home Assistant devices by calling the platform driver’s ``set_point`` RPC method.

The general signature is:

.. code-block:: python

   # RPC call from any agent
   result = agent.vip.rpc.call(
       "platform.driver",      # target VIP identity
       "set_point",            # RPC method
       device_path,            # e.g. "home_assistant", "home_assistant_switch"
       point_name,             # e.g. "fan_state", "fan_percentage"
       value                   # the value to write
   ).get(timeout=20)

Where:

- ``device_path`` matches the device configuration stored in the platform driver
  (for example: ``"home_assistant"``, ``"home_assistant_switch"``).
- ``point_name`` corresponds to the ``"Volttron Point Name"`` in the registry file
  (for example: ``"fan_state"``, ``"fan_percentage"``, ``"cover_state"``,
  ``"lock_state"``, or ``"switch_state"``).
- ``value`` is the value to write. For the Home Assistant driver, the tests use
  integer encodings such as:

  - ``fan_state``: ``0`` = off, ``1`` = on
  - ``fan_percentage``: ``0–100`` (fan speed percentage)
  - ``cover_state``: ``0`` = close, ``1`` = open, ``2`` = stop
  - ``lock_state``: ``0`` = unlocked, ``1`` = locked
  - ``switch_state``: ``0`` = off, ``1`` = on

Example calls used in the integration tests:

.. code-block:: python

   # Toggle a boolean point on the generic Home Assistant device
   agent.vip.rpc.call(
       "platform.driver",
       "set_point",
       "home_assistant",
       "bool_state",
       1
   ).get(timeout=20)

   # Turn on a decorative light switch
   agent.vip.rpc.call(
       "platform.driver",
       "set_point",
       "home_assistant_switch",
       "switch_state",
       1
   ).get(timeout=20)

   # Turn on a ceiling fan and set its speed
   agent.vip.rpc.call(
       "platform.driver",
       "set_point",
       "home_assistant",
       "fan_state",
       1
   ).get(timeout=20)

   agent.vip.rpc.call(
       "platform.driver",
       "set_point",
       "home_assistant",
       "fan_percentage",
       65
   ).get(timeout=20)

   # Open a cover (living room window shade)
   agent.vip.rpc.call(
       "platform.driver",
       "set_point",
       "home_assistant",
       "cover_state",
       1
   ).get(timeout=20)

   # Lock and unlock a front door
   agent.vip.rpc.call(
       "platform.driver",
       "set_point",
       "home_assistant",
       "lock_state",
       1
   ).get(timeout=20)

   agent.vip.rpc.call(
       "platform.driver",
       "set_point",
       "home_assistant",
       "lock_state",
       0
   ).get(timeout=20)

Transfer the registry files and the config files into the VOLTTRON config store using the commands below:

.. code-block:: bash

   vctl config store platform.driver light.example.json HomeAssistant_Driver/light.example.json
   vctl config store platform.driver devices/BUILDING/ROOM/light.example HomeAssistant_Driver/light.example.config

Upon completion, initiate the platform driver. Utilize the listener agent to verify the driver output:

.. code-block:: bash

   2023-09-12 11:37:00,226 (listeneragent-3.3 211531) __main__ INFO: Peer: pubsub, Sender: platform.driver:, Bus: , Topic: devices/BUILDING/ROOM/light.example/all, Headers: {'Date': '2023-09-12T18:37:00.224648+00:00', 'TimeStamp': '2023-09-12T18:37:00.224648+00:00', 'SynchronizedTimeStamp': '2023-09-12T18:37:00.000000+00:00', 'min_compatible_version': '3.0', 'max_compatible_version': ''}, Message:
   [{'light_brightness': 254, 'state': 'on'},
    {'light_brightness': {'type': 'integer', 'tz': 'UTC', 'units': 'int'},
     'state': {'type': 'integer', 'tz': 'UTC', 'units': 'On / Off'}}]

Running Tests
+++++++++++++++++++++++

To run tests on the VOLTTRON Home Assistant driver you need to create a helper in your Home Assistant instance.
This can be done by going to **Settings > Devices & services > Helpers > Create Helper > Toggle**.
Name this new toggle **volttrontest**. After that run pytest from the root of your VOLTTRON directory:

.. code-block:: bash

   pytest volttron/services/core/PlatformDriverAgent/tests/test_home_assistant.py

If everything works, you will see all tests for lights, thermostats, fans, covers, locks, and switches passing.
