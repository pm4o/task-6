from collections import deque
from threading import Lock
from typing import Optional

from ru.hse.Account import Account
from ru.hse.IAccountDataSource import IAccountDataSource
from ru.hse.IAuthorizationSource import IAuthorizationSource
from ru.hse.OperationException import OperationException
from ru.hse.OperationResponse import OperationResponse as R


class AccountManager:
    def __init__(
        self, serv: IAuthorizationSource, server_accounts_data: IAccountDataSource
    ):
        self.server_auth_data: Optional[IAuthorizationSource] = None
        self.server_accounts_data: Optional[IAccountDataSource] = None
        self.exceptions_list: deque[OperationException] = deque()
        self.accounts_lock = Lock()
        self.exceptions_lock = Lock()
        self.active_accounts = {}
        self.init(serv, server_accounts_data)

    @staticmethod
    def get_encoded_password(password: str | None = None) -> Optional[str]:
        return f"encoded_{password}" if password else None

    def init(self, auth_source: IAuthorizationSource, data_source: IAccountDataSource):
        if self.server_auth_data or self.server_accounts_data:
            raise OperationException(R(code=R.ALREADY_INITIATED))
        if not auth_source or not data_source:
            raise OperationException(R(code=R.NULL_ARGUMENT))
        self.server_auth_data = auth_source
        self.server_accounts_data = data_source

    def register(self, login: str, password: str) -> Optional[Account]:
        hashed = self.get_encoded_password(password)
        if not login or hashed is None:
            self.register_exception(OperationException(R(code=R.NULL_ARGUMENT)))
            return None

        with self.accounts_lock:
            active_account = self.active_accounts.get(login)
            if active_account:
                self.register_exception(OperationException(R(code=R.ALREADY_INITIATED)))
                return None

            response = self.call_register(login, hashed)
            if response.code == R.SUCCEED:
                account = response.body
                self.active_accounts[login] = account
                return account
            self.register_exception(OperationException(response))
            return None

    def login(self, login: str, password: str) -> Optional[Account]:
        hashed = self.get_encoded_password(password)
        if not login or hashed is None:
            self.register_exception(OperationException(R(code=R.NULL_ARGUMENT)))
            return None

        with self.accounts_lock:
            active_account = self.active_accounts.get(login)
            if active_account:
                self.register_exception(
                    OperationException(
                        R(code=R.ALREADY_LOGGED, body=active_account.active_session)
                    )
                )
                return None

            response = self.call_login(login, hashed)
            if response.code == R.SUCCEED:
                account = response.body
                self.active_accounts[login] = account
                return account
            self.register_exception(OperationException(response))
            return None

    def call_register(self, login: str, password: str) -> R:
        if self.server_auth_data is None or self.server_accounts_data is None:
            return R(R.CONNECTION_ERROR)
        response = self.server_auth_data.register(login, password)
        if response.code == R.SUCCEED:
            answer = response.body
            if isinstance(answer, int):
                account = Account(login)
                account.active_session = answer
                account.init_data_storage(self.server_accounts_data)
                return R(code=R.SUCCEED, body=account)
        else:
            match response.code:
                case R.CONNECTION_ERROR | R.UNDEFINED_ERROR | R.ALREADY_INITIATED:
                    return response
                case _:
                    return R(code=R.INCORRECT_RESPONSE, body=response)
        return R(code=R.INCORRECT_RESPONSE, body=response)

    def call_login(self, login: str, password: str) -> R:
        if self.server_auth_data is None or self.server_accounts_data is None:
            return R(R.CONNECTION_ERROR)
        response = self.server_auth_data.login(login, password)
        if response.code == R.SUCCEED:
            answer = response.body
            if isinstance(answer, int):
                account = Account(login)
                account.active_session = answer
                account.init_data_storage(self.server_accounts_data)
                return R(code=R.SUCCEED, body=account)
        else:
            match response.code:
                case (
                    R.CONNECTION_ERROR
                    | R.UNDEFINED_ERROR
                    | R.NO_USER_INCORRECT_PASSWORD
                    | R.ALREADY_LOGGED
                ):
                    return response
                case _:
                    return R(code=R.INCORRECT_RESPONSE, body=response)
        return R(code=R.INCORRECT_RESPONSE, body=response)

    def call_logout(self, account: Account) -> R:
        if self.server_auth_data is None:
            return R(R.CONNECTION_ERROR)
        session = account.get_active_session()
        if session is None:
            return R(code=R.NOT_LOGGED)
        response = self.server_auth_data.logout(account.get_login(), session)
        match response.code:
            case (
                R.SUCCEED
                | R.CONNECTION_ERROR
                | R.UNDEFINED_ERROR
                | R.NOT_LOGGED
                | R.INCORRECT_SESSION
            ):
                return response
            case _:
                return R(code=R.INCORRECT_RESPONSE, body=response)

    def logout(self, account: Account) -> bool:
        if not account or not account.get_login():
            self.register_exception(OperationException(R(code=R.NULL_ARGUMENT)))
            return False
        active_account = self.active_accounts.get(account.get_login())
        if not active_account:
            self.register_exception(OperationException(R(code=R.NOT_LOGGED)))
            return False
        response = self.call_logout(active_account)
        if response.code == R.SUCCEED:
            del self.active_accounts[account.get_login()]
            return True
        self.register_exception(OperationException(response))
        return False

    def register_exception(self, exception: OperationException):
        with self.exceptions_lock:
            self.exceptions_list.append(exception)

    def get_exceptions(self) -> list[OperationException]:
        with self.exceptions_lock:
            return list(self.exceptions_list)  # Return a copy to avoid modification
