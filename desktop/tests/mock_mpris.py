#!/usr/bin/python3
"""A deterministic MPRIS fixture, used only inside the isolated test bus.
SPDX-License-Identifier: GPL-3.0-or-later
"""
import json
import os
import signal

import dbus
import dbus.service
from dbus.mainloop.glib import DBusGMainLoop
from gi.repository import GLib

ROOT = 'org.mpris.MediaPlayer2'
PLAYER = ROOT + '.Player'
PROPERTIES = 'org.freedesktop.DBus.Properties'
DBusGMainLoop(set_as_default=True)
bus = dbus.SessionBus()
name = dbus.service.BusName(ROOT + '.aether_test', bus)


class TestPlayer(dbus.service.Object):
    def __init__(self):
        super().__init__(name, '/org/mpris/MediaPlayer2')
        self.status = 'Playing'
        self.index = 1

    def metadata(self):
        return dbus.Dictionary({
            'mpris:trackid': dbus.ObjectPath('/aether/test/track' + str(self.index)),
            'mpris:length': dbus.Int64(180000000),
            'mpris:artUrl': os.environ.get('AETHER_MPRIS_ART_URL', 'file:///usr/share/icons/hicolor/scalable/apps/aether.svg'),
            'xesam:title': 'Aether test track' if self.index == 1 else 'Aether next track',
            'xesam:artist': dbus.Array(['Aether QA'], signature='s'),
            'xesam:album': 'Isolated MPRIS smoke test',
        }, signature='sv')

    def player_properties(self):
        return {'PlaybackStatus': self.status, 'LoopStatus': 'None',
                'Rate': dbus.Double(1), 'Shuffle': False, 'Metadata': self.metadata(),
                'Volume': dbus.Double(.6), 'Position': dbus.Int64(0),
                'MinimumRate': dbus.Double(1), 'MaximumRate': dbus.Double(1),
                'CanGoNext': True, 'CanGoPrevious': True, 'CanPlay': True,
                'CanPause': True, 'CanSeek': False, 'CanControl': True}

    @dbus.service.method(PROPERTIES, in_signature='s', out_signature='a{sv}')
    def GetAll(self, interface):
        if interface == PLAYER:
            return self.player_properties()
        if interface == ROOT:
            return {'CanQuit': False, 'CanRaise': True, 'HasTrackList': False,
                    'Identity': 'Aether QA player', 'DesktopEntry': 'org.aetheros.TestPlayer',
                    'SupportedUriSchemes': dbus.Array(['file'], signature='s'),
                    'SupportedMimeTypes': dbus.Array(['audio/ogg'], signature='s')}
        return {}

    @dbus.service.method(PROPERTIES, in_signature='ss', out_signature='v')
    def Get(self, interface, prop):
        return self.GetAll(interface)[prop]

    @dbus.service.method(PROPERTIES, in_signature='ssv', out_signature='')
    def Set(self, interface, prop, value):
        raise dbus.exceptions.DBusException('Test properties are read-only')

    @dbus.service.signal(PROPERTIES, signature='sa{sv}as')
    def PropertiesChanged(self, interface, changed, invalidated):
        pass

    def record(self, action):
        print(json.dumps({'method': action, 'status': self.status, 'track': self.index}), flush=True)

    @dbus.service.method(PLAYER)
    def Pause(self):
        self.status = 'Paused'
        self.record('Pause')
        self.PropertiesChanged(PLAYER, {'PlaybackStatus': self.status}, [])

    @dbus.service.method(PLAYER)
    def Play(self):
        self.status = 'Playing'
        self.record('Play')
        self.PropertiesChanged(PLAYER, {'PlaybackStatus': self.status}, [])

    @dbus.service.method(PLAYER)
    def Next(self):
        self.index = 2
        self.record('Next')
        self.PropertiesChanged(PLAYER, {'Metadata': self.metadata()}, [])

    @dbus.service.method(PLAYER)
    def Previous(self):
        self.index = 1
        self.record('Previous')
        self.PropertiesChanged(PLAYER, {'Metadata': self.metadata()}, [])

    @dbus.service.method(ROOT)
    def Raise(self):
        self.record('Raise')


player = TestPlayer()
loop = GLib.MainLoop()
signal.signal(signal.SIGTERM, lambda *_: loop.quit())
GLib.timeout_add_seconds(40, lambda: loop.quit())
loop.run()
