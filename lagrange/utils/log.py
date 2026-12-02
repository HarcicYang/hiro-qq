import inspect
import logging
import sys
from typing import Protocol, cast

__all__ = ["log", "install_loguru"]


def _level_number(level: str | int) -> int | None:
    if isinstance(level, int):
        return level
    value = getattr(logging, level.upper(), None)
    return value if isinstance(value, int) else None


class Logger(Protocol):
    def info(self, __message: str, *args, **kwargs): ...

    def debug(self, __message: str, *args, **kwargs): ...

    def success(self, __message: str, *args, **kwargs): ...

    def warning(self, __message: str, *args, **kwargs): ...

    def error(self, __message: str, *args, **kwargs): ...

    def critical(self, __message: str, *args, **kwargs): ...

    def exception(self, __message: str, *args, **kwargs): ...

    def set_level(self, level: str | int): ...

    @property
    def is_debug(self) -> bool: ...

    def is_enabled_for(self, level: str | int) -> bool: ...


class LoggingLoggerProxy:
    def __init__(self, logger: logging.Logger):
        self._logger = logger
        self.info = logger.info
        self.debug = logger.debug
        self.success = logger.info
        self.warning = logger.warning
        self.error = logger.error
        self.critical = logger.critical
        self.exception = logger.exception
        self.set_level = logger.setLevel

    @property
    def is_debug(self) -> bool:
        return self._logger.isEnabledFor(logging.DEBUG)

    def is_enabled_for(self, level: str | int) -> bool:
        level_number = _level_number(level)
        return self._logger.isEnabledFor(level_number) if level_number is not None else False


class _Logger:
    def __init__(self, root, context: str | None = None):
        self._root = root
        self.context = context or root.name
        self._logger: Logger = LoggingLoggerProxy(root)
        self._levelno = root.getEffectiveLevel()

    def info(self, msg: str, *args, **kwargs):
        self._logger.info(msg, *args, **kwargs)

    def debug(self, msg: str, *args, **kwargs):
        self._logger.debug(msg, *args, **kwargs)

    def success(self, msg: str, *args, **kwargs):
        self._logger.success(msg, *args, **kwargs)

    def warning(self, msg: str, *args, **kwargs):
        self._logger.warning(msg, *args, **kwargs)

    def error(self, msg: str, *args, **kwargs):
        self._logger.error(msg, *args, **kwargs)

    def critical(self, msg: str, *args, **kwargs):
        self._logger.critical(msg, *args, **kwargs)

    def exception(self, msg: str, *args, **kwargs):
        self._logger.exception(msg, *args, **kwargs)

    def set_level(self, level: str | int):
        self._logger.set_level(level)
        self._levelno = self._root.getEffectiveLevel()

    @property
    def is_debug(self) -> bool:
        return self._levelno <= logging.DEBUG

    def is_enabled_for(self, level: str | int) -> bool:
        level_number = _level_number(level)
        return self._levelno <= level_number if level_number is not None else False


class LoggerProvider:
    def __init__(self):
        logging.basicConfig(level="INFO", format="%(asctime)s | %(name)s[%(levelname)s]: %(message)s")
        self._root = logging.getLogger("lagrange")
        self.loggers: dict[str, _Logger] = {
            "lagrange": _Logger(self._root),
        }
        self.fork("login")
        self.fork("network")
        self.fork("utils")

    def set_level(self, level: str | int):
        logging.basicConfig(level=level, format="%(asctime)s | %(name)s[%(levelname)s]: %(message)s")
        for _, logger in self.loggers.items():
            logger.set_level(level)

    def fork(self, child_name: str):
        logger = _Logger(self._root.getChild(child_name))
        self.loggers[logger.context] = logger
        return logger

    @property
    def root(self) -> _Logger:
        return self.loggers["lagrange"]

    @property
    def network(self) -> _Logger:
        return self.loggers["lagrange.network"]

    @property
    def utils(self) -> _Logger:
        return self.loggers["lagrange.utils"]

    @property
    def login(self) -> _Logger:
        return self.loggers["lagrange.login"]


log = LoggerProvider()


def install_loguru():
    from loguru import logger

    class LoguruHandler(logging.Handler):  # pragma: no cover
        """logging 与 loguru 之间的桥梁，将 logging 的日志转发到 loguru。"""

        def emit(self, record: logging.LogRecord):
            try:
                level = logger.level(record.levelname).name
            except ValueError:
                level = record.levelno

            frame, depth = inspect.currentframe(), 0
            while frame and (depth == 0 or frame.f_code.co_filename == logging.__file__):
                frame = frame.f_back
                depth += 1

            logger.opt(depth=depth, exception=record.exc_info).log(level, record.getMessage())

    logging.basicConfig(
        handlers=[LoguruHandler()],
        level="INFO",
        format="%(asctime)s | %(name)s[%(levelname)s]: %(message)s",
    )

    def default_filter(record):
        log_level = record["extra"].get("lagrange_log_level", "INFO")
        levelno = logger.level(log_level).no if isinstance(log_level, str) else log_level
        return record["level"].no >= levelno

    logger.remove()
    logger.add(
        sys.stderr,
        level=0,
        diagnose=True,
        backtrace=True,
        colorize=True,
        filter=default_filter,
        format="<g>{time:MM-DD HH:mm:ss}</g> | <lvl>{level: <8}</lvl> | <c><u>{name}</u></c> | <lvl>{message}</lvl>",
    )

    def _config(level: str | int):
        logging.basicConfig(
            handlers=[LoguruHandler()],
            level=level,
            format="%(asctime)s | %(name)s[%(levelname)s]: %(message)s",
        )
        logger.configure(extra={"lagrange_log_level": level})
        levelno = _level_number(level) or logging.INFO
        for instance in log.loggers.values():
            instance._levelno = levelno

    log.set_level = _config

    for instance in log.loggers.values():
        context = instance.context
        instance._logger = cast(Logger, logger.patch(lambda record, name=context: record.update(name=name)))
        instance._levelno = logging.getLogger().level
