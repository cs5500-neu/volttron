# -*- coding: utf-8 -*- {{{
# ===----------------------------------------------------------------------===
#
#                 Component of Eclipse VOLTTRON
#
# ===----------------------------------------------------------------------===
#
# Copyright 2023 Battelle Memorial Institute
#
# Licensed under the Apache License, Version 2.0 (the "License"); you may not
# use this file except in compliance with the License. You may obtain a copy
# of the License at
#
#     http://www.apache.org/licenses/LICENSE-2.0
#
# Unless required by applicable law or agreed to in writing, software
# distributed under the License is distributed on an "AS IS" BASIS, WITHOUT
# WARRANTIES OR CONDITIONS OF ANY KIND, either express or implied. See the
# License for the specific language governing permissions and limitations
# under the License.
#
# ===----------------------------------------------------------------------===
# }}}

import json
import logging
import pytest
import gevent

from volttron.platform.agent.known_identities import (
    PLATFORM_DRIVER,
    CONFIGURATION_STORE,
)
from volttron.platform import get_services_core
from volttron.platform.agent import utils
from volttron.platform.keystore import KeyStore
from volttrontesting.utils.platformwrapper import PlatformWrapper
import os

utils.setup_logging()
logger = logging.getLogger(__name__)

# To run these tests, create a helper toggle named volttrontest in your Home Assistant instance.
# This can be done by going to Settings > Devices & services > Helpers > Create Helper > Toggle
HOMEASSISTANT_TEST_IP = ""
ACCESS_TOKEN = ""
PORT = ""

skip_msg = "Some configuration variables are not set. Check HOMEASSISTANT_TEST_IP, ACCESS_TOKEN, and PORT"

# Skip tests if variables are not set
pytestmark = pytest.mark.skipif(
    not (HOMEASSISTANT_TEST_IP and ACCESS_TOKEN and PORT),
    reason=skip_msg
)
HOMEASSISTANT_DEVICE_TOPIC = "devices/home_assistant"

# Registry files live under tests/data; mapping here defines registry filename and
# the config store topic used per demo device to avoid collisions between fixtures.
DATA_DIR = os.path.join(os.path.dirname(__file__), "data")
DEVICE_CONFIGS = {
    "home_assistant_switch": {
        "registry": "homeassistant_switch.json",
        "topic": "devices/home_assistant_switch"
    },
    "home_assistant_fan": {
        "registry": "homeassistant_fan.json",
        "topic": "devices/home_assistant_fan"
    },
    "home_assistant_cover": {
        "registry": "homeassistant_cover.json",
        "topic": "devices/home_assistant_cover"
    },
    "home_assistant_lock": {
        "registry": "homeassistant_lock.json",
        "topic": "devices/home_assistant_lock"
    },
}

def _store_device_config(volttron_instance, device_name):
    # Push registry JSON and device config into config store for this device name.
    # Registry lives in tests/data and should point at real HA entities (e.g., demo entities).
    info = DEVICE_CONFIGS[device_name]
    registry_path = os.path.join(DATA_DIR, info["registry"])

    with open(registry_path) as fp:
        registry_obj = json.load(fp)

    volttron_instance.dynamic_agent.vip.rpc.call(
        CONFIGURATION_STORE,
        "manage_store",
        PLATFORM_DRIVER,
        info["registry"],
        json.dumps(registry_obj),
        config_type="json",
    ).get(timeout=10)

    driver_config = {
        "driver_config": {
            "ip_address": HOMEASSISTANT_TEST_IP,
            "access_token": ACCESS_TOKEN,
            "port": PORT,
        },
        "driver_type": "home_assistant",
        "registry_config": f"config://{info['registry']}",
        "timezone": "UTC",
        "interval": 30,
    }

    volttron_instance.dynamic_agent.vip.rpc.call(
        CONFIGURATION_STORE,
        "manage_store",
        PLATFORM_DRIVER,
        info["topic"],
        json.dumps(driver_config),
        config_type="json",
    ).get(timeout=10)


# Get the point which will should be off
def test_get_point(volttron_instance, config_store):
    expected_values = 0
    agent = volttron_instance.dynamic_agent
    result = agent.vip.rpc.call(PLATFORM_DRIVER, 'get_point', 'home_assistant', 'bool_state').get(timeout=20)
    assert result == expected_values, "The result does not match the expected result."


# The default value for this fake light is 3. If the test cannot reach out to home assistant,
# the value will default to 3 making the test fail.
def test_data_poll(volttron_instance: PlatformWrapper, config_store):
    expected_values = [{'bool_state': 0}, {'bool_state': 1}]
    agent = volttron_instance.dynamic_agent
    result = agent.vip.rpc.call(PLATFORM_DRIVER, 'scrape_all', 'home_assistant').get(timeout=20)
    assert result in expected_values, "The result does not match the expected result."


# Turn on the light. Light is automatically turned off every 30 seconds to allow test to turn
# it on and receive the correct value.
def test_set_point(volttron_instance, config_store):
    expected_values = {'bool_state': 1}
    agent = volttron_instance.dynamic_agent
    agent.vip.rpc.call(PLATFORM_DRIVER, 'set_point', 'home_assistant', 'bool_state', 1)
    gevent.sleep(10)
    result = agent.vip.rpc.call(PLATFORM_DRIVER, 'scrape_all', 'home_assistant').get(timeout=20)
    assert result == expected_values, "The result does not match the expected result."


@pytest.fixture(scope="module")
def config_store(volttron_instance, platform_driver):

    capabilities = [{"edit_config_store": {"identity": PLATFORM_DRIVER}}]
    volttron_instance.add_capabilities(volttron_instance.dynamic_agent.core.publickey, capabilities)

    registry_config = "homeassistant_test.json"
    registry_obj = [{
        "Entity ID": "input_boolean.volttrontest",
        "Entity Point": "state",
        "Volttron Point Name": "bool_state",
        "Units": "On / Off",
        "Units Details": "off: 0, on: 1",
        "Writable": True,
        "Starting Value": 3,
        "Type": "int",
        "Notes": "lights hallway"
    }]

    volttron_instance.dynamic_agent.vip.rpc.call(CONFIGURATION_STORE,
                                                 "manage_store",
                                                 PLATFORM_DRIVER,
                                                 registry_config,
                                                 json.dumps(registry_obj),
                                                 config_type="json")
    gevent.sleep(2)
    # driver config
    driver_config = {
        "driver_config": {"ip_address": HOMEASSISTANT_TEST_IP, "access_token": ACCESS_TOKEN, "port": PORT},
        "driver_type": "home_assistant",
        "registry_config": f"config://{registry_config}",
        "timezone": "US/Pacific",
        "interval": 30,
    }

    volttron_instance.dynamic_agent.vip.rpc.call(CONFIGURATION_STORE,
                                                 "manage_store",
                                                 PLATFORM_DRIVER,
                                                 HOMEASSISTANT_DEVICE_TOPIC,
                                                 json.dumps(driver_config),
                                                 config_type="json"
                                                 )
    gevent.sleep(2)

    yield platform_driver

    print("Wiping out store.")
    volttron_instance.dynamic_agent.vip.rpc.call(CONFIGURATION_STORE, "manage_delete_store", PLATFORM_DRIVER)
    gevent.sleep(0.1)


@pytest.fixture(scope="module")
def platform_driver(volttron_instance):
    # Start the platform driver agent which would in turn start the bacnet driver
    platform_uuid = volttron_instance.install_agent(
        agent_dir=get_services_core("PlatformDriverAgent"),
        config_file={
            "publish_breadth_first_all": False,
            "publish_depth_first": False,
            "publish_breadth_first": False,
        },
        start=True,
    )
    gevent.sleep(2)  # wait for the agent to start and start the devices
    assert volttron_instance.is_agent_running(platform_uuid)
    yield platform_uuid

    volttron_instance.stop_agent(platform_uuid)
    if not volttron_instance.debug_mode:
        volttron_instance.remove_agent(platform_uuid)


@pytest.fixture(scope="module", params=list(DEVICE_CONFIGS.keys()))
def home_assistant_device(request, volttron_instance, platform_driver):
    # Parametrized fixture to provision each demo device config on demand.
    _store_device_config(volttron_instance, request.param)
    yield request.param

@pytest.fixture(scope="module")
def config_store_switch(volttron_instance, platform_driver):
    capabilities = [{"edit_config_store": {"identity": PLATFORM_DRIVER}}]
    volttron_instance.add_capabilities(
        volttron_instance.dynamic_agent.core.publickey, capabilities
    )

    # Provision switch registry/config for this module.
    _store_device_config(volttron_instance, "home_assistant_switch")
    gevent.sleep(2)

    yield platform_driver

    volttron_instance.dynamic_agent.vip.rpc.call(
        CONFIGURATION_STORE, "manage_delete_store", PLATFORM_DRIVER
    )
    gevent.sleep(0.1)

@pytest.fixture(scope="module")
def config_store_fan(volttron_instance, platform_driver):
    capabilities = [{"edit_config_store": {"identity": PLATFORM_DRIVER}}]
    volttron_instance.add_capabilities(
        volttron_instance.dynamic_agent.core.publickey, capabilities
    )
    # Provision fan registry/config for this module.
    _store_device_config(volttron_instance, "home_assistant_fan")
    gevent.sleep(2)
    yield platform_driver
    volttron_instance.dynamic_agent.vip.rpc.call(
        CONFIGURATION_STORE, "manage_delete_store", PLATFORM_DRIVER
    )
    gevent.sleep(0.1)


@pytest.fixture(scope="module")
def config_store_cover(volttron_instance, platform_driver):
    capabilities = [{"edit_config_store": {"identity": PLATFORM_DRIVER}}]
    volttron_instance.add_capabilities(
        volttron_instance.dynamic_agent.core.publickey, capabilities
    )
    # Provision cover registry/config for this module.
    _store_device_config(volttron_instance, "home_assistant_cover")
    gevent.sleep(2)
    yield platform_driver
    volttron_instance.dynamic_agent.vip.rpc.call(
        CONFIGURATION_STORE, "manage_delete_store", PLATFORM_DRIVER
    )
    gevent.sleep(0.1)


@pytest.fixture(scope="module")
def config_store_lock(volttron_instance, platform_driver):
    capabilities = [{"edit_config_store": {"identity": PLATFORM_DRIVER}}]
    volttron_instance.add_capabilities(
        volttron_instance.dynamic_agent.core.publickey, capabilities
    )
    # Provision lock registry/config for this module.
    _store_device_config(volttron_instance, "home_assistant_lock")
    gevent.sleep(2)
    yield platform_driver
    volttron_instance.dynamic_agent.vip.rpc.call(
        CONFIGURATION_STORE, "manage_delete_store", PLATFORM_DRIVER
    )
    gevent.sleep(0.1)

def _scrape(agent, device):
    # Convenience wrapper to call scrape_all and return the dict for a single device topic.
    return agent.vip.rpc.call(PLATFORM_DRIVER, "scrape_all", device).get(timeout=20)

def test_switch_set_point(volttron_instance, config_store_switch):
    agent = volttron_instance.dynamic_agent
    # Toggle demo switch on and verify scrape reflects new state.
    agent.vip.rpc.call(PLATFORM_DRIVER, "set_point", "home_assistant_switch", "switch_state", 1).get(timeout=20)
    gevent.sleep(5)
    assert _scrape(agent, "home_assistant_switch") == {"switch_state": 1}

def test_fan_state_and_percentage(volttron_instance, config_store_fan):
    agent = volttron_instance.dynamic_agent
    device = "home_assistant_fan"

    # Turn fan on then set speed percentage, verify both reflect in scrape_all.
    agent.vip.rpc.call(PLATFORM_DRIVER, "set_point", device, "fan_state", 1).get(timeout=20)
    gevent.sleep(5)
    result = agent.vip.rpc.call(PLATFORM_DRIVER, "scrape_all", device).get(timeout=20)
    assert result["fan_state"] == 1

    agent.vip.rpc.call(PLATFORM_DRIVER, "set_point", device, "fan_percentage", 65).get(timeout=20)
    gevent.sleep(5)
    result = agent.vip.rpc.call(PLATFORM_DRIVER, "scrape_all", device).get(timeout=20)
    assert result["fan_percentage"] == 65


def test_cover_state(volttron_instance, config_store_cover):
    agent = volttron_instance.dynamic_agent
    device = "home_assistant_cover"

    agent.vip.rpc.call(PLATFORM_DRIVER, "set_point", device, "cover_state", 1).get(timeout=20)
    gevent.sleep(5)
    result = agent.vip.rpc.call(PLATFORM_DRIVER, "scrape_all", device).get(timeout=20)
    assert result["cover_state"] == 1


def test_lock_state(volttron_instance, config_store_lock):
    agent = volttron_instance.dynamic_agent
    device = "home_assistant_lock"

    # Lock then unlock and ensure scrape_all reflects transitions.
    agent.vip.rpc.call(PLATFORM_DRIVER, "set_point", device, "lock_state", 1).get(timeout=20)
    gevent.sleep(5)
    result = agent.vip.rpc.call(PLATFORM_DRIVER, "scrape_all", device).get(timeout=20)
    assert result["lock_state"] == 1

    agent.vip.rpc.call(PLATFORM_DRIVER, "set_point", device, "lock_state", 0).get(timeout=20)
    gevent.sleep(5)
    result = agent.vip.rpc.call(PLATFORM_DRIVER, "scrape_all", device).get(timeout=20)
    assert result["lock_state"] == 0
