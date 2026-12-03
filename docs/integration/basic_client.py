from base64 import b64encode
from json import dumps
from time import sleep, time
from typing import Any, Dict
from requests import get, post
from os import environ
from sys import argv, exc_info

API_BASE_URL = "https://hub.ersilia.io"
REQUEST_TIMEOUT = 600  # 10 minutes, in seconds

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

    def auth_header(self):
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


def submit_work_request(session, model_id, smiles):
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


def wait_for_result(session, request_id):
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
            elif response_json["request_status"] != "COMPLETED":
                sleep(10)
                continue

            return response_json["result"]
        except:
            raise Exception(f"Failed to submit Job: [{repr(exc_info())}]")


def submit_job(model_id, smiles):
    session = HubSession()
    request_id = submit_work_request(session, model_id, smiles)

    return wait_for_result(session, request_id)


def get_models(session) -> Dict[str, Any]:
    print("Getting models from server...")

    try:
        response = get(
            f"{API_BASE_URL}/api/models",
            headers={"Authorization": session.auth_header()},
        )

        if response.status_code != 200:
            raise Exception(
                f"HTTP:{response.status_code} - {response.content.decode()}"
            )

        return response.json()
    except:
        raise Exception(f"Failed to submit job: [{repr(exc_info())}]")


def print_models(argv):
    models = get_models(HubSession())

    for model in models["items"]:
        print(f"{model['id']}  |  [{'x' if model['enabled'] else ' '}]")


def run_model(argv):
    smiles = None

    with open(argv[2], "r") as file:
        smiles = file.readlines()

    result = submit_job(argv[1], smiles)

    with open(argv[3], "w+") as file:
        for line in result:
            file.write(line + "\n")


if __name__ == "__main__":
    cmd: str = None

    if len(argv) == 4:
        cmd = "run_model"
    elif len(argv) == 2 and argv[1] == "print_models":
        cmd = "print_models"

    if cmd is None:
        print("Invalid arguments!")
        print(
            "Usage: python basic_client.py <model-id> <smiles-csv-filepath> <output-filepath>"
        )
        print(
            "e.g.:\n python basic_client.py eos2m0f ../examples/smiles_100.csv smiles_100_output.csv"
        )
        print("\nTo print server models:\npython basic_client.py print_models")

        raise Exception("Invalid script arguments")

    if cmd == "run_model":
        run_model(argv)
    elif cmd == "print_models":
        print_models(argv)
