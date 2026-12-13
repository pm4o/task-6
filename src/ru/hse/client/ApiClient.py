import os
import shutil
import subprocess  # nosec B404

import requests

from ru.hse.IAccountDataSource import IAccountDataSource
from ru.hse.IAuthorizationSource import IAuthorizationSource
from ru.hse.OperationResponse import OperationResponse


class ApiClient(IAccountDataSource, IAuthorizationSource):
    def __init__(self, url):
        self.connection_uri = url

    def _post(self, path: str, **data) -> OperationResponse:
        try:
            response = requests.post(self.connection_uri + path, json=data, timeout=10)
            response.raise_for_status()
            return OperationResponse.from_string(response.text)
        except requests.ConnectionError as exc:
            return OperationResponse(OperationResponse.CONNECTION_ERROR, str(exc))
        except requests.RequestException as exc:
            return OperationResponse(OperationResponse.UNDEFINED_ERROR, str(exc))

    def withdraw(self, login: str, session: int, balance: float) -> OperationResponse:
        return self._post(
            "/account/withdraw", login=login, session=session, amount=balance
        )

    def deposit(self, login: str, session: int, balance: float) -> OperationResponse:
        return self._post(
            "/account/deposit", login=login, session=session, amount=balance
        )

    def get_balance(self, login, session):
        return self._post("/account/balance", login=login, session=session)

    def register(self, login: str, password: str) -> OperationResponse:
        return self._post("/register", login=login, password=password)

    def login(self, login: str, password: str) -> OperationResponse:
        return self._post("/login", login=login, password=password)

    def logout(self, login, active_session):
        return self._post("/account/logout", login=login, session=active_session)

    def ping(self, host: str, retry_count: int) -> bool:
        executable = shutil.which("ping")
        if not executable or not host or host.startswith(("-", "/")):
            return False
        flag = "-n" if os.name == "nt" else "-c"
        for _ in range(retry_count + 1):
            result = subprocess.run([executable, flag, "1", host])  # nosec B603
            if result.returncode == 0:
                return True
        return False
