"""Provide collection aliases required by the installed DroneKit release."""

import collections
import collections.abc
import importlib

for _name in ("MutableMapping", "MutableSequence", "MutableSet"):
    if not hasattr(collections, _name):
        setattr(collections, _name, getattr(collections.abc, _name))

connect = importlib.import_module("dronekit").connect
