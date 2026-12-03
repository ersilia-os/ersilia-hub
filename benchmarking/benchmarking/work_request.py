from base64 import b64encode
from json import dumps
from os import environ
from os.path import exists
from sys import argv, exc_info
from time import sleep, time
from requests import get, post

#API_BASE_URL = "https://hub.ersilia.io"
API_BASE_URL = "http://localhost:8080"
REQUEST_TIMEOUT = 900  # 15 minutes, in seconds

USERNAME_ENV = "ERSILIA_HUB_USERNAME"
PASSWORD_ENV = "ERSILIA_HUB_PASSWORD"
SESSION_REFRESH_INTERVAL = 120  # user sessions expire after 5 minutes, refresh every 2


class HubSession:
    """Logs in with an Ersilia Hub account and keeps the session alive."""

    def __init__(self):
        self._auth_header = None
        self._refreshed_at = 0.0

    def _set_session(self, session):
        self._auth_header = (
            "ErsiliaUser " + b64encode(dumps(session).encode()).decode()
        )
        self._refreshed_at = time()

    def login(self):
        username = environ.get(USERNAME_ENV)
        password = environ.get(PASSWORD_ENV)

        if not username or not password:
            raise Exception(
                f"Set the {USERNAME_ENV} and {PASSWORD_ENV} environment variables "
                "to the credentials of an Ersilia Hub account"
            )

        print("Logging in...")

        try:
            response = post(
                f"{API_BASE_URL}/api/auth/login",
                json={
                    "encoding": b64encode(f"{username}:{password}".encode()).decode(),
                    "auth_type": "ErsiliaUser",
                },
            )

            if response.status_code != 200:
                raise Exception(
                    f"HTTP:{response.status_code} - {response.content.decode()}"
                )

            self._set_session(response.json()["session"])
        except:
            raise Exception(f"Failed to login: [{repr(exc_info())}]")

    def auth_header(self) -> str:
        if self._auth_header is None:
            self.login()
        elif time() - self._refreshed_at > SESSION_REFRESH_INTERVAL:
            try:
                response = post(
                    f"{API_BASE_URL}/api/auth/session/refresh",
                    headers={"Authorization": self._auth_header},
                )

                if response.status_code != 200:
                    raise Exception(
                        f"HTTP:{response.status_code} - {response.content.decode()}"
                    )

                self._set_session(response.json())
            except:
                raise Exception(f"Failed to refresh session: [{repr(exc_info())}]")

        return self._auth_header


def submit_work_request(session: HubSession, model_id: str, smiles: list[str]) -> str:
    print("Submitting job...")

    try:
        response = post(
            f"{API_BASE_URL}/api/work-requests",
            json={
                "model_id": model_id,
                "request_payload": {"entries": smiles},
            },
            headers={"Authorization": session.auth_header()},
        )

        if response.status_code != 200:
            raise Exception(
                f"HTTP:{response.status_code} - {response.content.decode()}"
            )

        return response.json()["id"]
    except:
        raise Exception(f"Failed to submit job: [{repr(exc_info())}]")


def wait_for_result(session: HubSession, request_id: str) -> None:
    print("Waiting for result...")

    start_time = time()

    while True:
        if start_time + REQUEST_TIMEOUT < time():
            raise Exception("Request Time Out reached")

        try:
            response = get(
                f"{API_BASE_URL}/api/work-requests/{request_id}",
                params={"include_result": True, "csv_result": True},
                headers={"Authorization": session.auth_header()},
            )

            if response.status_code != 200:
                raise Exception(
                    f"HTTP:{response.status_code} - {response.content.decode()}"
                )

            response_json = response.json()

            if response_json["request_status"] == "FAILED":
                raise Exception(f"Job failed: {response_json["request_status_reason"]}")
            elif response_json["request_status"] == "COMPLETED":
                break

            sleep(10)
        except:
            raise Exception(f"Failed to submit Job: [{repr(exc_info())}]")

def load_smiles_from_file(file_path: str) -> list[str] | None:
    if not exists(file_path):
        raise Exception(f"Filepath [{file_path}] not found")
    
    with open(file_path, "r") as file:
        return file.readlines()

def submit_job(model_id: str, input_file_path: str) -> tuple[bool, str | None, str | None]:
    _smiles: list[str] | None = None

    try:
        _smiles = load_smiles_from_file(input_file_path)
    except:
        return False, None, "Failed to load smiles file: %s" % repr(exc_info())

    if _smiles is None or len(_smiles) == 0:
        return False, None, "Smiles is empty"

    _request_id: str | None = None

    try:
        session = HubSession()
        _request_id = submit_work_request(session, model_id, _smiles)
        wait_for_result(session, _request_id)

        # TODO: add timings, eventually - we can use stats in backend for now
        return True, _request_id, "Completed"
    except:
        return False, _request_id, "Job failed: %s" % repr(exc_info())

if __name__ == '__main__':
    result = submit_job(argv[1], argv[2])

    print(f"{result[0]}##{'' if result[1] is None else result[1]}##{'' if result[2] is None else result[2]}")

