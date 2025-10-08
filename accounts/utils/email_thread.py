from django.core.mail import EmailMessage
import threading

class EmailThread(threading.Thread):
    def __init__(self, email):
        self.email = email
        threading.Thread.__init__(self)

    def run(self):
        self.email.send()

def send_async_email(subject, message, from_email, recipient_list):
    email = EmailMessage(subject, message, from_email, recipient_list)
    EmailThread(email).start()
