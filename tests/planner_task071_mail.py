"""TASK-071: two made-up mail servers on loopback.

`SilentServer` accepts a connection and never answers. `AnsweringServer`
speaks just enough SMTP to take a message, and keeps what it was sent. Both
count connections and the most that were open at one time. Nothing leaves
this machine.
"""
import socket
import threading

HOST = "127.0.0.1"


class _Server:
    def __init__(self):
        self.connections = 0
        self.open = 0
        self.most_open = 0
        self._lock = threading.Lock()
        self._sockets = []

    def __enter__(self):
        self._listener = socket.socket()
        self._listener.bind((HOST, 0))
        self._listener.listen(64)
        self.port = self._listener.getsockname()[1]
        self._thread = threading.Thread(target=self._accept, daemon=True)
        self._thread.start()
        return self

    def __exit__(self, *exc):
        for found in [self._listener, *self._sockets]:
            try:
                found.shutdown(socket.SHUT_RDWR)
            except OSError:
                pass
            found.close()
        self._thread.join(5)

    def _accept(self):
        while True:
            try:
                found, _ = self._listener.accept()
            except OSError:
                return
            with self._lock:
                self.connections += 1
                self.open += 1
                self.most_open = max(self.most_open, self.open)
                self._sockets.append(found)
            threading.Thread(target=self._serve, args=(found,), daemon=True).start()

    def _serve(self, found):
        try:
            self.talk(found)
        except OSError:
            pass
        finally:
            with self._lock:
                self.open -= 1
            found.close()


class SilentServer(_Server):
    def talk(self, found):
        while found.recv(1024):  # until the sender gives up and closes
            pass


class AnsweringServer(_Server):
    def __init__(self):
        super().__init__()
        self.messages = []

    def talk(self, found):
        with found.makefile("rb") as lines:
            found.sendall(b"220 made-up ready\r\n")
            for line in lines:
                word = line[:4].upper()
                if word == b"DATA":
                    found.sendall(b"354 go on\r\n")
                    body = []
                    for part in lines:
                        if part == b".\r\n":
                            break
                        body.append(part)
                    self.messages.append(b"".join(body).decode(errors="replace"))
                    found.sendall(b"250 taken\r\n")
                elif word == b"QUIT":
                    found.sendall(b"221 bye\r\n")
                    return
                else:
                    found.sendall(b"250 fine\r\n")


def point_at(settings, server, timeout=None):
    """This process's mail goes by SMTP to the made-up server."""
    settings.EMAIL_BACKEND = "django.core.mail.backends.smtp.EmailBackend"
    settings.EMAIL_HOST, settings.EMAIL_PORT = HOST, server.port
    settings.EMAIL_HOST_USER = settings.EMAIL_HOST_PASSWORD = ""
    settings.EMAIL_USE_TLS = settings.EMAIL_USE_SSL = False
    if timeout is not None:
        settings.EMAIL_TIMEOUT = timeout
