import logging

from django.conf import settings

log = logging.getLogger(__name__)


def _messaging():
    """firebase_admin.messaging, or None when push notifications are not configured."""
    if settings.FIREBASE_APP is None:
        return None
    from firebase_admin import messaging
    return messaging


class Notification:
    
    @staticmethod
    def send_push_notification(user, title, body):
        messaging = _messaging()
        fcm_token = user.fcm_token
        if messaging and fcm_token:
            message = messaging.Message(
                        notification=messaging.Notification(
                            title= title,
                            body= body
                        ),
                        token=fcm_token,
                        data=None,
                        android=messaging.AndroidConfig(
                            priority='high',
                            notification=messaging.AndroidNotification(
                                visibility='public',
                                default_vibrate_timings=True,  
                                default_sound=True,
                            )
                        ),
                    )
            try:
                messaging.send(message)
            except Exception as e:
                log.warning("push notification failed: %s", e)

    @staticmethod
    def send_multicast_push_notification(queryset, title, body):
        messaging = _messaging()
        if messaging is None:
            return
        fcm_tokens = list(queryset.filter(fcm_token__isnull=False).values_list('fcm_token', flat=True))
        if len(fcm_tokens)!=0:
            message = messaging.MulticastMessage(
                        notification=messaging.Notification(
                            title= title,
                            body= body
                        ),
                        tokens=fcm_tokens,
                        data=None,
                        android=messaging.AndroidConfig(
                            priority='high',
                            notification=messaging.AndroidNotification(
                                visibility='public',
                                default_vibrate_timings=True,  
                                default_sound=True,
                            )
                        ),
                    )
            try:
                messaging.send_each_for_multicast(message)
            except Exception as e:
                log.warning("push notification failed: %s", e)
