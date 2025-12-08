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


import random
from math import pi
import json
import sys
from platform_driver.interfaces import BaseInterface, BaseRegister, BasicRevert
from volttron.platform.agent import utils
from volttron.platform.vip.agent import Agent
import logging
import requests
from requests import get

_log = logging.getLogger(__name__)
type_mapping = {"string": str,
                "int": int,
                "integer": int,
                "float": float,
                "bool": bool,
                "boolean": bool}


class HomeAssistantRegister(BaseRegister):
    def __init__(self, read_only, pointName, units, reg_type, attributes, entity_id, entity_point, default_value=None,
                 description=''):
        super(HomeAssistantRegister, self).__init__("byte", read_only, pointName, units, description='')
        self.reg_type = reg_type
        self.attributes = attributes
        self.entity_id = entity_id
        self.value = None
        self.entity_point = entity_point


def _post_method(url, headers, data, operation_description):
    err = None
    try:
        response = requests.post(url, headers=headers, json=data)
        if response.status_code == 200:
            _log.info(f"Success: {operation_description}")
        else:
            err = f"Failed to {operation_description}. Status code: {response.status_code}. " \
                  f"Response: {response.text}"

    except requests.RequestException as e:
        err = f"Error when attempting - {operation_description} : {e}"
    if err:
        _log.error(err)
        raise Exception(err)


class Interface(BasicRevert, BaseInterface):
    def __init__(self, **kwargs):
        super(Interface, self).__init__(**kwargs)
        self.point_name = None
        self.ip_address = None
        self.access_token = None
        self.port = None
        self.units = None

    def configure(self, config_dict, registry_config_str):
        self.ip_address = config_dict.get("ip_address", None)
        self.access_token = config_dict.get("access_token", None)
        self.port = config_dict.get("port", None)

        # Check for None values
        if self.ip_address is None:
            _log.error("IP address is not set.")
            raise ValueError("IP address is required.")
        if self.access_token is None:
            _log.error("Access token is not set.")
            raise ValueError("Access token is required.")
        if self.port is None:
            _log.error("Port is not set.")
            raise ValueError("Port is required.")

        self.parse_config(registry_config_str)

    def get_point(self, point_name):
        register = self.get_register_by_name(point_name)

        entity_data = self.get_entity_data(register.entity_id)
        if register.point_name == "state":
            result = entity_data.get("state", None)
            return result
        else:
            value = entity_data.get("attributes", {}).get(f"{register.point_name}", 0)
            return value

    def _set_point(self, point_name, value):
        register = self.get_register_by_name(point_name)
        if register.read_only:
            raise IOError(
                "Trying to write to a point configured read only: " + point_name)
        
        # Cast to target type early to reuse in handlers below.
        register.value = register.reg_type(value)
        entity_id = register.entity_id
        domain = entity_id.split('.')[0]
        entity_point = register.entity_point

        try:
            if domain == "light":
                self._handle_light(entity_id, entity_point, register.value)
            elif domain == "input_boolean":
                self._handle_input_boolean(entity_id, entity_point, register.value)
            elif domain == "climate":
                self._handle_climate(entity_id, entity_point, register.value)
            elif domain == "switch":
                self._handle_switch(entity_id, entity_point, register.value)
            elif domain == "lock":
                self._handle_lock(entity_id, entity_point, register.value)
            elif domain == "fan":
                self._handle_fan(entity_id, entity_point, register.value)
            elif domain == "cover":
                self._handle_cover(entity_id, entity_point, register.value)
            else:
                error_msg = f"Unsupported domain: {domain} for entity_id: {entity_id}"
                _log.error(error_msg)
                raise ValueError(error_msg)
        except ValueError as e:
            _log.error(e)
            raise

        return register.value

    def _call_service(self, domain, service, entity_id, data=None):
        # Thin wrapper to build HA service URL/payload and delegate HTTP POST.
        url = f"http://{self.ip_address}:{self.port}/api/services/{domain}/{service}"
        headers = {
            "Authorization": f"Bearer {self.access_token}",
            "Content-Type": "application/json",
        }
        payload = {"entity_id": entity_id}
        if data:
            payload.update(data)
        
        _post_method(url, headers, payload, f"call service {domain}.{service} on {entity_id}")

    def _handle_light(self, entity_id, entity_point, value):
        # Supports on/off (0/1) and brightness 0-255.
        if entity_point == "state":
            if value == 1:
                self._call_service("light", "turn_on", entity_id)
            elif value == 0:
                self._call_service("light", "turn_off", entity_id)
            else:
                raise ValueError(f"Light state must be 0 (off) or 1 (on), got {value}")
        elif entity_point == "brightness":
            if 0 <= value <= 255:
                self._call_service("light", "turn_on", entity_id, {"brightness": value})
            else:
                raise ValueError(f"Brightness must be between 0 and 255, got {value}")
        else:
            raise ValueError(f"Unexpected point {entity_point} for light")

    def _handle_input_boolean(self, entity_id, entity_point, value):
        # Simple on/off helper toggle; only state is writable.
        if entity_point == "state":
            if value == 1:
                self._call_service("input_boolean", "turn_on", entity_id)
            elif value == 0:
                self._call_service("input_boolean", "turn_off", entity_id)
            else:
                raise ValueError(f"Input boolean state must be 0 (off) or 1 (on), got {value}")
        else:
            raise ValueError("Input boolean only supports state")

    def _handle_climate(self, entity_id, entity_point, value):
        # Map numeric mode codes to HA hvac_mode strings; temperature honors registry units.
        if entity_point == "state":
            modes = {0: "off", 2: "heat", 3: "cool", 4: "auto"}
            if value in modes:
                self._call_service("climate", "set_hvac_mode", entity_id, {"hvac_mode": modes[value]})
            else:
                raise ValueError(f"Climate state must be one of {list(modes.keys())}, got {value}")
        elif entity_point == "temperature":
            # Respect registry units: store F, convert to C if needed.
            temp = value
            if self.units == "C":
                temp = round((value - 32) * 5/9, 1)
            self._call_service("climate", "set_temperature", entity_id, {"temperature": temp})
        else:
            raise ValueError(f"Unexpected point {entity_point} for climate")

    def _handle_switch(self, entity_id, entity_point, value):
        # Binary switch: 0 off, 1 on.
        if entity_point == "state":
            if value == 1:
                self._call_service("switch", "turn_on", entity_id)
            elif value == 0:
                self._call_service("switch", "turn_off", entity_id)
            else:
                raise ValueError(f"Switch state must be 0 (off) or 1 (on), got {value}")
        else:
            raise ValueError(f"Unexpected point {entity_point} for switch")

    def _handle_lock(self, entity_id, entity_point, value):
        # Lock state: 1=locked, 0=unlocked.
        if entity_point == "state":
            if value == 1: # Locked
                self._call_service("lock", "lock", entity_id)
            elif value == 0: # Unlocked
                self._call_service("lock", "unlock", entity_id)
            else:
                raise ValueError(f"Lock state must be 0 (unlocked) or 1 (locked), got {value}")
        else:
            raise ValueError(f"Unexpected point {entity_point} for lock")

    def _handle_fan(self, entity_id, entity_point, value):
        # Fan supports on/off plus percentage 0-100.
        if entity_point == "state":
            if value == 1:
                self._call_service("fan", "turn_on", entity_id)
            elif value == 0:
                self._call_service("fan", "turn_off", entity_id)
            else:
                raise ValueError(f"Fan state must be 0 (off) or 1 (on), got {value}")
        elif entity_point == "percentage":
            if 0 <= value <= 100:
                self._call_service("fan", "set_percentage", entity_id, {"percentage": value})
            else:
                raise ValueError(f"Fan percentage must be between 0 and 100, got {value}")
        else:
            raise ValueError(f"Unexpected point {entity_point} for fan")

    def _handle_cover(self, entity_id, entity_point, value):
        # Cover supports open/close/stop (1/0/2).
        if entity_point == "state":
            # 0: closed, 1: open, 2: stop (custom mapping)
            if value == 1:
                self._call_service("cover", "open_cover", entity_id)
            elif value == 0:
                self._call_service("cover", "close_cover", entity_id)
            elif value == 2:
                self._call_service("cover", "stop_cover", entity_id)
            else:
                raise ValueError(f"Cover state must be 0 (close), 1 (open), or 2 (stop), got {value}")
        elif entity_point == "position":
            if 0 <= value <= 100:
                self._call_service("cover", "set_cover_position", entity_id, {"position": value})
            else:
                raise ValueError(f"Cover position must be between 0 and 100, got {value}")
        else:
            raise ValueError(f"Unexpected point {entity_point} for cover")

    def get_entity_data(self, point_name):
        headers = {
            "Authorization": f"Bearer {self.access_token}",
            "Content-Type": "application/json",
        }
        # the /states grabs current state AND attributes of a specific entity
        url = f"http://{self.ip_address}:{self.port}/api/states/{point_name}"
        response = requests.get(url, headers=headers)
        if response.status_code == 200:
            return response.json()  # return the json attributes from entity
        else:
            error_msg = f"Request failed with status code {response.status_code}, Point name: {point_name}, " \
                        f"response: {response.text}"
            _log.error(error_msg)
            raise Exception(error_msg)

    def _scrape_all(self):
        result = {}
        read_registers = self.get_registers_by_type("byte", True)
        write_registers = self.get_registers_by_type("byte", False)

        for register in read_registers + write_registers:
            entity_id = register.entity_id
            entity_point = register.entity_point
            domain = entity_id.split('.')[0]
            
            try:
                entity_data = self.get_entity_data(entity_id)
                state = entity_data.get("state", None)
                attributes = entity_data.get("attributes", {})

                if entity_point == "state":
                    val = None
                    # Map HA textual states to numeric conventions used by driver.
                    if domain == "climate":
                        modes = {"off": 0, "heat": 2, "cool": 3, "auto": 4}
                        val = modes.get(state)
                    elif domain in ["light", "input_boolean", "switch", "fan"]:
                        if state == "on": val = 1
                        elif state == "off": val = 0
                    elif domain == "lock":
                        if state == "locked": val = 1
                        elif state == "unlocked": val = 0
                    elif domain == "cover":
                        if state == "open": val = 1
                        elif state == "closed": val = 0
                        # 'opening'/'closing' could be mapped if needed
                    
                    # Fallback for other domains or unmapped states
                    if val is None:
                        # Try to cast to int/float if possible, otherwise keep as string
                        try:
                            val = float(state) if '.' in str(state) else int(state)
                        except (ValueError, TypeError):
                            val = state
                    
                    register.value = val
                    result[register.point_name] = val
                
                else:
                    # Handle attributes (brightness, temperature, etc.) by direct lookup.
                    val = attributes.get(entity_point, 0)
                    register.value = val
                    result[register.point_name] = val

            except Exception as e:
                _log.error(f"An unexpected error occurred for entity_id: {entity_id}: {e}")

        return result

    def parse_config(self, config_dict):

        if config_dict is None:
            return
        for regDef in config_dict:

            if not regDef['Entity ID']:
                continue

            read_only = str(regDef.get('Writable', '')).lower() != 'true'
            entity_id = regDef['Entity ID']
            entity_point = regDef['Entity Point']
            self.point_name = regDef['Volttron Point Name']
            self.units = regDef['Units']
            description = regDef.get('Notes', '')
            default_value = ("Starting Value")
            type_name = regDef.get("Type", 'string')
            reg_type = type_mapping.get(type_name, str)
            attributes = regDef.get('Attributes', {})
            register_type = HomeAssistantRegister

            register = register_type(
                read_only,
                self.point_name,
                self.units,
                reg_type,
                attributes,
                entity_id,
                entity_point,
                default_value=default_value,
                description=description)

            if default_value is not None:
                self.set_default(self.point_name, register.value)

            self.insert_register(register)
