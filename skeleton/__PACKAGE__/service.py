from kontiki.messaging import Messenger

from __PACKAGE__ import SERVICE_NAME
from __PACKAGE__.delegate import Delegate


class Service:
    name = SERVICE_NAME
    delegate = Delegate()
    messenger = Messenger()
