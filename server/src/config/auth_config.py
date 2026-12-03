from python_framework.config_utils import load_environment_variable
from python_framework.logger import ContextLogger, LogLevel


USER_SESSION_MAX_AGE_SECONDS_DEFAULT = "300"  # 5 minutes


class AuthConfig:

    __instance: "AuthConfig" = None

    password_salt: str
    user_session_max_age_seconds: int

    def __init__(
        self,
        password_salt: str,
        user_session_max_age_seconds: int,
    ) -> None:
        self.password_salt = password_salt
        self.user_session_max_age_seconds = user_session_max_age_seconds

    @staticmethod
    def instance() -> "AuthConfig":
        if AuthConfig.__instance is None:
            AuthConfig.initialize()

        return AuthConfig.__instance

    @staticmethod
    def initialize() -> "AuthConfig":
        if AuthConfig.__instance is not None:
            return AuthConfig.__instance

        ContextLogger.sys_log(LogLevel.INFO, "[AuthConfig] initializing...")

        AuthConfig.__instance = AuthConfig(
            load_environment_variable("PASSWORD_SALT", error_on_none=True),
            int(
                load_environment_variable(
                    "USER_SESSION_MAX_AGE_SECONDS",
                    default=USER_SESSION_MAX_AGE_SECONDS_DEFAULT,
                )
            ),
        )

        ContextLogger.sys_log(LogLevel.INFO, "[AuthConfig] initialized.")
