# -*- coding: utf-8 -*-
def classFactory(iface):
    from .lpgcc import LPGCCPlugin
    return LPGCCPlugin(iface)
