from ru.hse.IAccountDataSource import IAccountDataSource
from ru.hse.OperationResponse import OperationResponse as R


class Account:
    def __init__(self, login):
        self.storage: IAccountDataSource | None = None
        self.login = login
        self.active_session: int | None = None

    def get_login(self) -> str:
        return self.login

    def get_active_session(self):
        return self.active_session

    @staticmethod
    def _checked(response: R, *balance_codes: int) -> R:
        if response.code == R.CONNECTION_ERROR:
            return R.CONNECTION_ERROR_RESPONSE
        if response.code == R.NOT_LOGGED:
            return R.NOT_LOGGED_RESPONSE
        if response.code == R.INCORRECT_SESSION:
            return R.INCORRECT_SESSION_RESPONSE
        if response.code == R.UNDEFINED_ERROR:
            return response
        if response.code in balance_codes and isinstance(response.body, float):
            return response
        return R(R.INCORRECT_RESPONSE, response)

    def withdraw(self, amount):
        if self.storage is None:
            return R.CONNECTION_ERROR_RESPONSE
        if self.active_session is None:
            return R.NOT_LOGGED_RESPONSE
        response = self.storage.withdraw(self.login, self.active_session, amount)
        return self._checked(response, R.SUCCEED, R.NO_MONEY)

    def deposit(self, amount):
        if self.storage is None:
            return R.CONNECTION_ERROR_RESPONSE
        if self.active_session is None:
            return R.NOT_LOGGED_RESPONSE
        response = self.storage.deposit(self.login, self.active_session, amount)
        return self._checked(response, R.SUCCEED)

    def get_balance(self):
        if self.storage is None:
            return R.CONNECTION_ERROR_RESPONSE
        if self.active_session is None:
            return R.NOT_LOGGED_RESPONSE
        response = self.storage.get_balance(self.login, self.active_session)
        return self._checked(response, R.SUCCEED)

    def init_data_storage(self, accounts_data: IAccountDataSource):
        self.storage = accounts_data
