import os
import socket
import sys
import threading
import unittest
from http.server import HTTPServer
from unittest.mock import Mock

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
import server


class HeadTest(unittest.TestCase):
    def test_root_headers_without_body(self):
        class Handler(server.Handler):
            app = Mock()

        with HTTPServer(("localhost", 0), Handler) as httpd:
            for role, status in [(None, b"302"), ("admin", b"200")]:
                with self.subTest(role=role):
                    Handler.app.session_role.return_value = role
                    # HTTP clients discard HEAD bodies, so inspect the raw response.
                    with socket.create_connection(httpd.server_address, timeout=5) as sock:
                        sock.sendall(b"HEAD / HTTP/1.0\r\n\r\n")
                        worker = threading.Thread(target=httpd.handle_request)
                        worker.start()
                        with sock.makefile("rb") as response:
                            headers, body = response.read().split(b"\r\n\r\n", 1)
                        worker.join()
                    self.assertEqual(headers.split()[1], status)
                    self.assertEqual(body, b"")
                    if role:
                        self.assertRegex(headers, rb"Content-Length: [1-9]")
                    else:
                        self.assertIn(b"Location: /login.html", headers)
