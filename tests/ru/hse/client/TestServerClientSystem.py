import os
import time
import requests
import pytest
from shutil import which
from subprocess import Popen, PIPE, TimeoutExpired  # nosec B404
from pathlib import Path
from uuid import uuid4

from ru.hse.client.Client import Client


def _wait_server(timeout_s: float = 12.0) -> None:
    deadline = time.monotonic() + timeout_s
    while time.monotonic() < deadline:
        time.sleep(0.1)
        try:
            response = requests.get("http://127.0.0.1:7000/", timeout=1)
        except (requests.ConnectionError, requests.Timeout):
            continue
        if response.status_code == 200 and "/register" in response.text:
            return
    raise RuntimeError("Server did not start on port 7000")


class TestServerClientSystem:
    @pytest.fixture(scope="module", autouse=True)
    def server_for_tests(self):
        server_url = os.getenv("SERVER_URL")
        if server_url:
            yield "external-server"
            return

        project_root = Path(__file__).resolve().parents[4]
        server_dir = project_root / "server"
        jar_path = server_dir / "HomeTask04Java.jar"

        java = which("java")
        if java is None:
            raise RuntimeError("Java is required for the system tests")
        process = Popen(  # nosec B603
            [java, "-jar", jar_path.name],
            cwd=server_dir,
            stdin=PIPE,
            text=True,
        )
        try:
            _wait_server()
            yield "local-server"
        finally:
            try:
                process.communicate("stop\n", timeout=5)
            except TimeoutExpired:
                process.kill()
                process.wait()

    def setup_method(self):
        self.client = Client(os.getenv("SERVER_URL", "http://localhost:7000"), None)

    def test_client_register_success(self):
        # arrange
        rand_value = uuid4().hex[:16]
        login = f"loginRegisterCorrect_{rand_value}"

        # act
        account = self.client.register(login, "somePassword")

        # assert
        assert account is not None
        assert isinstance(account.active_session, int)

        logged_out = self.client.logout(account)
        assert logged_out is True

    def test_client_login_success(self):
        # arrange
        rand_value = uuid4().hex[:16]
        login = f"loginCorrectForRelogin_{rand_value}"
        account = self.client.register(login, "somePassword")
        self.client.logout(account)

        # act
        account = self.client.login(login, "somePassword")

        # assert
        assert account is not None
        assert isinstance(account.active_session, int)

        logged_out = self.client.logout(account)
        assert logged_out is True
