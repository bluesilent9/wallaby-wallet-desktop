"""Private test bus only. In-memory KWallet interface, never the user's wallet."""
import os
import dbus,dbus.service
from dbus.mainloop.glib import DBusGMainLoop
from gi.repository import GLib
DBusGMainLoop(set_as_default=True)
bus=dbus.SessionBus(private=True)
name=dbus.service.BusName('org.kde.kwalletd6',bus)
class Wallet(dbus.service.Object):
 def __init__(self):super().__init__(bus,'/modules/kwalletd6');self.entries={};self.folders=set()
 @dbus.service.method('org.kde.KWallet',in_signature='',out_signature='s')
 def localWallet(self):return 'testwallet'
 @dbus.service.method('org.kde.KWallet',in_signature='sss',out_signature='b')
 def keyDoesNotExist(self,wallet,folder,key):return (folder,key) not in self.entries
 @dbus.service.method('org.kde.KWallet',in_signature='sxs',out_signature='i')
 def open(self,wallet,window,app):return 1
 @dbus.service.method('org.kde.KWallet',in_signature='ibs',out_signature='i')
 def close(self,handle,force,app):return 0
 @dbus.service.method('org.kde.KWallet',in_signature='isss',out_signature='s')
 def readPassword(self,handle,folder,key,app):return self.entries.get((folder,key),'')
 @dbus.service.method('org.kde.KWallet',in_signature='iss',out_signature='b')
 def hasFolder(self,handle,folder,app):return folder in self.folders
 @dbus.service.method('org.kde.KWallet',in_signature='iss',out_signature='b')
 def createFolder(self,handle,folder,app):self.folders.add(folder);return True
 @dbus.service.method('org.kde.KWallet',in_signature='issss',out_signature='i')
 def writePassword(self,handle,folder,key,value,app):self.entries[(folder,key)]=str(value);return 0
 @dbus.service.method('org.kde.KWallet',in_signature='isss',out_signature='b')
 def hasEntry(self,handle,folder,key,app):return (folder,key) in self.entries
 @dbus.service.method('org.kde.KWallet',in_signature='isss',out_signature='i')
 def removeEntry(self,handle,folder,key,app):self.entries.pop((folder,key),None);return 0
wallet=Wallet();print('READY',flush=True);GLib.MainLoop().run()
